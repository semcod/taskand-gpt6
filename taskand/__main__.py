from __future__ import annotations
import argparse, base64, copy, json, os, sys, time, unittest
from .common import *

def shell():
    from .api import broker
    print('\ntaskand / shell — examples, status, exit. Pozostały tekst jest zdaniem, NIE powłoką systemową.\n')
    pending=''
    while True:
        try:sentence=input('taskand ❯ ').strip()
        except (EOFError,KeyboardInterrupt):print();return
        if not sentence:continue
        if sentence in {'exit','quit'}:return
        try:
            if sentence=='status':print(json.dumps(broker('/api/status'),ensure_ascii=False,indent=2));continue
            if sentence=='examples':
                for e in broker('/api/examples'):print('  '+e['text'])
                continue
            if pending:sentence=pending+'\nOdpowiedź użytkownika: '+sentence
            p=broker('/api/plan',{'text':sentence})
            print('\nOdczytano:',p['normalized']);print('Tryb:',p['planner_mode'],p.get('model') or '')
            for c in p['corrections']:print('  korekta:',c['from'],'→',c['to'])
            print(p['dsl'] or '(brak planu)')
            if p['questions']:
                print('\n'.join('? '+q for q in p['questions']));pending=sentence;continue
            pending=''
            print('\nEfekty:', '; '.join(p['effects']))
            print('Wersja planu:',p['sha256'])
            if input('Wpisz ZATWIERDZAM, aby wykonać (Enter anuluje): ').strip()!='ZATWIERDZAM':continue
            publics=[s['args']['org']+'/'+s['args']['repo'] for s in p['steps'] if s['op']=='github.create' and s['args'].get('visibility')=='public']
            pc=input('Publiczne repo. Wpisz '+','.join(publics)+': ') if publics else ''
            m=broker('/api/execute',{'public_confirmation':pc,'plan_id':p['id'],'sha256':p['sha256'],'approval':'ZATWIERDZAM'})
            print('Misja:',m['id'])
            while m['state'] in {'QUEUED','RUNNING'}:
                time.sleep(1);s=broker('/api/status');m=next(x for x in s['missions'] if x['id']==m['id'])
            print(json.dumps(m,ensure_ascii=False,indent=2))
        except TaskError as e:print(e.code+': '+str(e))

def main():
    args=sys.argv[1:];cmd=args[0] if args else 'bootstrap'
    if cmd=='worker':
        try:
            from .workers import perform
            raw=sys.stdin.read(MAX_BODY+1);require(len(raw)<=MAX_BODY,'Żądanie workera jest za duże.')
            result=perform(args[1],json.loads(raw or '{}'))
            print(json.dumps({'ok':True,'result':result},ensure_ascii=False))
        except Exception as e:
            print(json.dumps({'ok':False,'error':str(e) if isinstance(e,TaskError) else 'Błąd workera.','code':getattr(e,'code','WORKER_ERROR')},ensure_ascii=False))
        return
    if cmd=='bootstrap':
        from .bootstrap import bootstrap
        return bootstrap()
    if cmd=='supervisor':
        import fcntl
        CONTROL.mkdir(parents=True,exist_ok=True)
        holder=(CONTROL/'supervisor.lock').open('a')
        try:fcntl.flock(holder,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise TaskError('Inny nadzorca już posiada blokadę stanu.','ALREADY_RUNNING')
        from .engine import Engine
        from .api import serve
        return serve('supervisor',Engine())
    if cmd in {'controller','preview'}:
        from .api import serve
        return serve(cmd)
    if cmd=='static':
        from .api import static
        return static(args[1],int(args[2]))
    if cmd=='shell':return shell()
    if cmd=='where':
        from .bootstrap import where
        return where()
    if cmd=='status':
        from .api import broker
        print(json.dumps(broker('/api/status'),ensure_ascii=False,indent=2));return
    if cmd=='credentials':
        require(len(args)>=3 and args[1] in {'import','delete'},'Użycie: credentials import|delete NAZWA')
        name=slug(args[2])
        if args[1]=='import':
            require(not sys.stdin.isatty(),'Podaj sekret przez stdin, nie argument w historii terminala.')
            import_secret(name,sys.stdin.read(16385));print(f'Poświadczenie {name} zapisano w wydzielonym wolumenie. Nie zweryfikowano jeszcze uprawnień u dostawcy.')
        else:
            (SECRETS/name).unlink(missing_ok=True);print('Usunięto lokalną kopię. To nie odwołuje tokenu u dostawcy.')
        return
    if cmd=='configure':
        from .api import broker
        require(len(args)==3,'Użycie: configure github-org|gitlab-namespace|gitlab-project WARTOŚĆ')
        kind={'github-org':'github_orgs','gitlab-namespace':'gitlab_namespaces','gitlab-project':'gitlab_projects'}.get(args[1]);require(kind,'Nieznany zakres.')
        require(input('Wpisz ZMIENIAM ZAKRES: ')=='ZMIENIAM ZAKRES','Anulowano.')
        print(broker('/api/scopes',{'kind':kind,'value':args[2],'approval':'ZMIENIAM ZAKRES'}));return
    if cmd=='compose':
        require(len(args)>1 and args[1]=='print','Użycie: compose print')
        print((CONTROL/'docker-compose.yaml').read_text());return
    if cmd=='export':
        from .packaging import release_zip
        sys.stdout.buffer.write(release_zip());return
    if cmd=='dockerfile':
        from .packaging import build_dockerfile
        print(build_dockerfile());return
    if cmd=='selftest':
        suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'),pattern='test_*.py',top_level_dir=str(ROOT/'tests'))
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        sys.exit(0 if result.wasSuccessful() else 1)
    print('''taskand.com 0.5.0
Modes: bootstrap | controller | supervisor | preview | shell | status | where
       credentials import NAME (stdin) | credentials delete NAME
       configure github-org|gitlab-namespace|gitlab-project VALUE
       compose print | export (ZIP stdout) | dockerfile | selftest

Build: docker build -t taskand:0.5.0 -f Dockerfile .
Preview without Docker socket: docker run --rm -p 127.0.0.1:8787:8787 taskand:0.5.0 preview
Full bootstrap (administrative Docker access):
docker run --rm -it --mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock --mount type=volume,src=taskand-control,dst=/control --mount type=volume,src=taskand-work,dst=/work --mount type=volume,src=taskand-secrets,dst=/secrets --mount type=volume,src=taskand-client,dst=/client taskand:0.5.0 bootstrap
''')

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('\nPrzerwano.',file=sys.stderr);sys.exit(130)
    except TaskError as e:print(e.code+': '+str(e),file=sys.stderr);sys.exit(2)
