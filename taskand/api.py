"""Loopback console, token-authenticated gateway, and private supervisor HTTP API."""
from __future__ import annotations
import base64, hashlib, hmac, io, json, mimetypes, os, threading, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qs
from .common import *
from .contracts import validate_plan


def client_token():return (CLIENT/'token').read_text('utf-8').strip()

def broker(path,body=None):
    from urllib.request import Request, build_opener
    from urllib.error import HTTPError
    target=os.getenv('TASKAND_SUPERVISOR','http://supervisor:8091')+path
    req=Request(target,data=canonical(body) if body is not None else None,
                headers={'Authorization':'Bearer '+client_token(),'Content-Type':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=240) as r:return json.loads(r.read(8_000_000))
    except HTTPError as e:
        try:problem=json.loads(e.read(10000))
        except ValueError:raise TaskError('Błąd lokalnego nadzorcy.','SUPERVISOR_ERROR') from None
        raise TaskError(problem.get('error','Błąd nadzorcy.'),problem.get('code','SUPERVISOR_ERROR')) from None

def release():return read_json(ROOT/'release.json',{'version':VERSION,'welcome':'Od zdania do działającego projektu.'})

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=True

class Handler(BaseHTTPRequestHandler):
    role='controller';engine=None
    protocol_version='HTTP/1.1'
    def log_message(self,format,*args):pass  # no tokens, query strings or user content in access logs
    def send(self,status,data,ctype='application/json',download=None):
        raw=canonical(data) if ctype=='application/json' else data.encode() if isinstance(data,str) else data
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(raw)))
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        from .workers import DASHBOARD_SCRIPT, TASKLIST_SCRIPT
        trusted_scripts=' '.join("'sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()+"'" for script in (DASHBOARD_SCRIPT,TASKLIST_SCRIPT))
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' "+trusted_scripts+"; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-src blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if download:self.send_header('Content-Disposition','attachment; filename="'+download+'"')
        self.end_headers();self.wfile.write(raw)
    def error(self,e):self.send(400,{'ok':False,'error':str(e) if isinstance(e,TaskError) else 'Błąd wewnętrzny. Nie potwierdzono wykonania.','code':getattr(e,'code','INTERNAL_ERROR')})
    def auth(self):
        require(hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+client_token()),'Brak poprawnego tokenu dostępu.','UNAUTHORIZED')
        origin=self.headers.get('Origin')
        if origin:
            require(origin in {'http://127.0.0.1:8787','http://localhost:8787'},'Żądanie z obcej strony zablokowane.','ORIGIN_BLOCKED')
    def do_GET(self):
        try:
            path=urlsplit(self.path).path
            if path=='/health':return self.send(200,{'ok':True,'role':self.role,'release':release(),'protocol':1})
            if path.startswith('/api/'):
                self.auth()
                if self.role=='controller':
                    result=broker(self.path)
                elif path=='/api/status':result=self.engine.status()
                elif path=='/api/context':result=self.engine.context()
                elif path=='/api/examples':
                    from .planner import examples
                    org=(self.engine.config.get('github_orgs') or ['moja-org'])[0]
                    result=[{k:v.replace('{org}',org) if isinstance(v,str) else v for k,v in e.items() if k!='plan'} for e in examples()]
                elif path=='/api/artifact':
                    q=parse_qs(urlsplit(self.path).query);name=slug(q.get('name',[''])[0]);ver=int(q.get('version',[str(self.engine.state['artifacts'].get(name,{}).get('revision',0))])[0])
                    require(ver>0,'Nie ma takiego artefaktu.')
                    p=self.engine.work/'artifacts'/name/f'v{ver:04d}';man=read_json(p/'manifest.json');require(man,'Nie ma takiej wersji.')
                    result={'manifest':man,'files':{n:{'encoding':v['encoding'],'data':(p/'files'/safe_file(n)).read_text('utf-8') if v['encoding']=='utf8' else base64.b64encode((p/'files'/n).read_bytes()).decode()} for n,v in man['files'].items()}}
                else:raise TaskError('Nieznany endpoint.')
                return self.send(200,result)
            require(self.role!='supervisor','Nieznana ścieżka.')
            if path=='/download/Dockerfile':
                from .packaging import build_dockerfile
                return self.send(200,build_dockerfile(),'text/plain; charset=utf-8','Dockerfile')
            if path=='/download/taskand.zip':
                from .packaging import release_zip
                return self.send(200,release_zip(),'application/zip','taskand-0.5.0.zip')
            route={'/':'index.html','/app':'app.html','/demo':'app.html','/presentation':'presentation.html','/README.md':'../README.md'}.get(path,path.lstrip('/'))
            require(route in {'index.html','app.html','presentation.html','style.css','app.js','landing.js','examples-data.js','presentation.js','../README.md'},'Nieznany plik.')
            file=ROOT/'web'/route;require(file.exists(),'Plik nie jest dostępny.')
            return self.send(200,file.read_bytes(),mimetypes.guess_type(str(file))[0] or 'text/plain')
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.error(e)
    def do_POST(self):
        try:
            self.auth();size=int(self.headers.get('Content-Length','0'));require(0<size<=MAX_BODY,'Nieprawidłowy rozmiar żądania.')
            require(self.headers.get_content_type()=='application/json','Wymagany Content-Type: application/json.')
            body=json.loads(self.rfile.read(size));require(isinstance(body,dict),'Nieprawidłowy JSON.')
            path=urlsplit(self.path).path
            if self.role=='controller':
                require(path in {'/api/plan','/api/execute','/api/event','/api/stop','/api/scopes'},'Niedozwolony endpoint.')
                if path=='/api/plan':
                    # Replaceable controller owns compilation. Kernel validates a second time.
                    draft=broker('/internal/draft',body)
                    checked=validate_plan(draft['response']['plan'],draft['context'])
                    response=draft['response'];response['plan']={k:v for k,v in checked.items() if k in {'normalized','corrections','questions','summary','steps'}}
                    result=broker('/internal/register',{'text':body['text'],'response':response})
                else:result=broker(path,body)
            elif path=='/internal/draft':
                result,context=self.engine.draft(text(body.get('text','')),body.get('mode'));result={'response':result,'context':context}
            elif path=='/internal/register':result=self.engine.register_plan(body['text'],body['response'])
            elif path=='/api/plan':result=self.engine.plan(body['text'],body.get('mode'))
            elif path=='/api/execute':result=self.engine.execute(body)
            elif path=='/api/event':result=self.engine.event(body['mission_id'],body['event_id'])
            elif path=='/api/stop':result=self.engine.stop(body['mission_id'])
            elif path=='/api/scopes':
                require(body.get('approval')=='ZMIENIAM ZAKRES','Zmiana zakresu wymaga osobnej zgody administratora.')
                kind=body['kind'];require(kind in {'github_orgs','gitlab_namespaces','gitlab_projects'},'Nieznany zakres.')
                value=slug(body['value']) if kind=='github_orgs' else int(body['value']);require(value,'Nieprawidłowa wartość.')
                if value not in self.engine.config.setdefault(kind,[]):self.engine.config[kind].append(value)
                self.engine.save_config();result={'scope':kind,'values':self.engine.config[kind]}
            else:raise TaskError('Nieznany endpoint.')
            self.send(200,result)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.error(e)

def serve(role,engine=None):
    cls=type('BoundHandler',(Handler,),{'role':role,'engine':engine})
    port=8091 if role=='supervisor' else 8787
    if role=='supervisor':threading.Thread(target=engine.loop,daemon=True).start()
    server=Server(('0.0.0.0',port),cls)
    print(f'taskand {role}: port {port}',flush=True)
    try:server.serve_forever()
    finally:
        if engine:engine.shutdown.set()
        server.server_close()

def static(directory,port):
    class StaticHandler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):super().__init__(*args,directory=directory,**kwargs)
        def do_GET(self):
            if self.path=='/health':
                data=b'{"ok":true}';self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
            else:super().do_GET()
        def log_message(self,*a):pass
    Server(('0.0.0.0',port),StaticHandler).serve_forever()
