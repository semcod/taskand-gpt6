"""Durable single-host supervisor; a small capability kernel, not a general shell proxy."""
from __future__ import annotations
import base64, copy, hashlib, json, os, re, secrets, threading, time
from pathlib import Path
from .common import *
from .contracts import validate_plan, dsl, REMOTE, HIGH
from .workers import decode_file, utf, GITHUB_CI, GITLAB_CI

DEFAULT_CONFIG = {'version':VERSION,'goal':'Rozwijaj taskand przez jawne plany i wersje.',
    'github_orgs':[],'gitlab_namespaces':[],'gitlab_projects':[],
    'planner':'zai','adapters':{'zai':{'base_url':'https://api.z.ai/api/paas/v4','model':'glm-5.3','credential_ref':'zai'}},
    'seed_image':'taskand:0.5.0','seed_tag':'taskand:0.5.0','controller_image':'taskand:0.5.0',
    'default_minutes':20,'port':8787,'compose_revision':0}

class LocalTestRunner:
    """Explicit test harness. Never selected as a fallback when Docker fails."""
    def __init__(self,engine=None):self.engine=engine;self.calls=[]
    def worker(self,op,p):
        from .workers import perform
        self.calls.append(op); return perform(op,p)
    def apply(self,*a,**kw):raise TaskError('Docker is not part of LocalTestRunner.','NO_DOCKER_IN_TEST')

class DockerRunner:
    def __init__(self,engine):self.e=engine
    def worker(self,op,p):
        allowed={'install.doctor','install.answers','artifact.render','git.commit','llm.plan','llm.probe','github.probe'}|REMOTE|{'ci.status'}
        require(op in allowed,'Nieznany worker.')
        jid=uid('w');directory=self.e.control/'processes'/jid;directory.mkdir(parents=True)
        tag='taskand-job:'+jid
        base=self.e.config['seed_tag']
        dockerfile=f'FROM {base}\nLABEL com.taskand.managed="true" com.taskand.operation="{op}"\nENTRYPOINT ["python", "-m", "taskand", "worker", "{op}"]\n'
        atomic(directory/'Dockerfile',dockerfile)
        record={'id':jid,'operation':op,'state':'BUILDING','created_at':time.time(),'request_sha256':digest({k:v for k,v in p.items() if k!='credential'})}
        save_json(directory/'receipt.json',record)
        try:
            run(['docker','build','--pull=false','-q','-t',tag,str(directory)],timeout=600)
            job={'image':tag,'profiles':['jobs'],'stdin_open':True,'read_only':True,
                 'user':'10001:10001','environment':{'HOME':'/tmp'},'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],
                 'tmpfs':['/tmp:rw,nosuid,nodev,size=256m,mode=1777'],'mem_limit':'512m','pids_limit':128,
                 'network_mode':'bridge' if op.startswith(('llm.','github.','gitlab.','ci.')) else 'none',
                 'restart':'no','labels':{'com.taskand.managed':'true','com.taskand.operation':op}}
            self.e.state.setdefault('processes',{})[jid]=job; self.e.save();self.e.write_compose()
            record['state']='RUNNING';save_json(directory/'receipt.json',record)
            raw=run(self.command()+['run','--rm','-T','--no-deps','--name','taskand-'+jid,jid],data=json.dumps(p,ensure_ascii=False),timeout=240)
            result=json.loads(raw)
            if not result.get('ok'):raise TaskError(result.get('error','Błąd workera.'),result.get('code','WORKER_FAILED'))
            record.update(state='SUCCEEDED',finished_at=time.time(),result_sha256=digest(result['result']))
            save_json(directory/'receipt.json',record);return result['result']
        except Exception as e:
            if getattr(e,'code','')=='PROCESS_TIMEOUT':
                try: run(['docker','rm','-f','taskand-'+jid],timeout=20)
                except TaskError: pass
            record.update(state='FAILED',code=getattr(e,'code','INTERNAL_ERROR'),finished_at=time.time());save_json(directory/'receipt.json',record)
            raise
    def command(self):return ['docker','compose','-p','taskand','-f',str(self.e.control/'docker-compose.yaml')]
    def apply(self,*services):
        self.e.write_compose()
        run(self.command()+['config','--quiet'],timeout=30)
        run(self.command()+['up','-d','--no-deps',*services],timeout=180)
    def wait_healthy(self,name,seconds=60):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                data=json.loads(run(['docker','inspect',name],timeout=10))[0]
                if data.get('State',{}).get('Health',{}).get('Status')=='healthy':return
                if data.get('State',{}).get('Status') in {'exited','dead'}:break
            except TaskError:pass
            time.sleep(2)
        raise TaskError('Nowa usługa nie osiągnęła stanu healthy.','HEALTH_FAILED')

class Engine:
    def __init__(self,control=CONTROL,work=WORK,runner=None):
        self.control=Path(control);self.work=Path(work);self.control.mkdir(parents=True,exist_ok=True);self.work.mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock();self.busy=False;self.shutdown=threading.Event()
        self.config=read_json(self.control/'config.json',copy.deepcopy(DEFAULT_CONFIG))
        self.state=read_json(self.control/'state.json',{'artifacts':{},'missions':{},'services':{},'processes':{},'candidates':{},'events':[]})
        self.runner=runner or DockerRunner(self)
        if hasattr(self.runner,'engine'):self.runner.engine=self
        for m in self.state['missions'].values():
            if m['state']=='RUNNING':m.update(state='NEEDS_RECONCILIATION',error='Restart podczas wykonania. Nie ponowiono efektu automatycznie.')
        self.save()
    def save(self):save_json(self.control/'state.json',self.state)
    def save_config(self):save_json(self.control/'config.json',self.config)
    def context(self):
        arts={name:{'kind':a['kind'],'title':a['title'],'revision':a['revision'],'deleted':a.get('deleted',False),
                    'spec':read_json(self.work/'artifacts'/name/f"v{a['revision']:04d}"/'manifest.json',{}).get('spec',{})} for name,a in self.state['artifacts'].items()}
        return {'artifacts':arts,'github_orgs':self.config['github_orgs'],'gitlab_namespaces':self.config['gitlab_namespaces'],
                'gitlab_projects':self.config.get('gitlab_projects',[]),'goal':self.config['goal'],'adapters':list(self.config['adapters'])}
    def draft(self,sentence,mode=None):
        text(sentence,20000); context=self.context();selected=mode or self.config['planner']
        if selected=='fixture':
            from .planner import fixture_plan
            return fixture_plan(sentence,context),context
        require(selected in self.config['adapters'],'Brak dostawcy LLM.','NEEDS_ADAPTER')
        adapter=self.config['adapters'][selected]
        # Secret is only in request memory + child's stdin, never in Dockerfile/plan.
        response=self.runner.worker('llm.plan',{'adapter':adapter,'credential':secret(adapter['credential_ref']),'text':sentence,'context':context})
        return response,context
    def plan(self,sentence,mode=None):
        response,context=self.draft(sentence,mode)
        return self.register_plan(sentence,response,context)
    def register_plan(self,sentence,response,context=None):
        raw=response['plan'];p=validate_plan(raw,self.context())
        p.update(id=uid('p'),original=sentence,created_at=time.time(),planner_mode=response['mode'],model=response.get('model'),usage=response.get('usage',{}),dsl=dsl(p))
        p['sha256']=digest(p);save_json(self.control/'plans'/(p['id']+'.json'),p)
        return p
    def execute(self,body):
        pid=slug(body.get('plan_id')); p=read_json(self.control/'plans'/(pid+'.json'))
        require(p is not None,'Plan nie istnieje.')
        require(p['sha256']==body.get('sha256'),'Zmieniła się wersja planu.','STALE_PLAN')
        require(time.time()-p['created_at']<1800,'Plan wygasł. Przeanalizuj zdanie ponownie.','STALE_PLAN')
        require(p['executable'],'Plan wymaga odpowiedzi, nie wykonania.')
        require(body.get('approval')=='ZATWIERDZAM','Brak jawnej zgody.')
        publics=[s['args']['org']+'/'+s['args']['repo'] for s in p['steps'] if s['op']=='github.create' and s['args'].get('visibility')=='public']
        if publics: require(body.get('public_confirmation')==','.join(publics), 'Publiczne repozytorium wymaga wpisania dokładnego celu: '+','.join(publics))
        # Exact approval is one-shot. A lost HTTP response cannot duplicate a mission.
        with self.lock:
            existing=next((m for m in self.state['missions'].values() if m['plan_id']==pid),None)
            if existing:return self.public_mission(existing)
            mode=body.get('mode','once');require(mode in {'once','cycle','event'},'Nieprawidłowy trigger.')
            count=body.get('max_runs',1);duration=body.get('minutes',self.config['default_minutes']);interval=body.get('interval',60)
            require(type(count) is int and 1<=count<=100,'Limit przebiegów: 1–100.')
            require(type(duration) is int and 1<=duration<=120,'Czas misji: 1–120 minut.')
            require(type(interval) is int and 10<=interval<=86400,'Interwał: 10–86400 sekund.')
            if mode!='once':require(all(s['op'] in {'taskand.inspect','ci.status'} for s in p['steps']),'W v0.5 cykle i zdarzenia powtarzają tylko operacje odczytu. Zmiany wymagają nowego zatwierdzonego planu.')
            if mode=='once':count=1
            mid=uid('m');m={'id':mid,'plan_id':pid,'state':'WAITING' if mode=='event' else 'QUEUED','mode':mode,
                'max_runs':count,'runs':0,'deadline':time.time()+duration*60,'interval':interval,'next_at':time.time(),
                'goal':p['original'],'results':[],'created_at':time.time(),'step':0}
            self.state['missions'][mid]=m;self.save();return self.public_mission(m)
    @staticmethod
    def public_mission(m):return {k:v for k,v in m.items() if k!='internal'}
    def event(self,mid,event_id):
        slug(mid);text(event_id,200)
        with self.lock:
            m=self.state['missions'].get(mid);require(m and m['mode']=='event','Brak misji zdarzeniowej.')
            key=mid+':'+event_id
            if key in self.state['events']:return {'duplicate':True}
            require(m['state']=='WAITING' and time.time()<m['deadline'],'Misja nie czeka na zdarzenie.')
            self.state['events'].append(key);m['state']='QUEUED';m['next_at']=time.time();self.save();return {'queued':True}
    def stop(self,mid):
        with self.lock:
            require(mid in self.state['missions'],'Nieznana misja.')
            m=self.state['missions'][mid];m['stop_requested']=True
            if m['state']!='RUNNING':m['state']='STOPPED'
            self.save();return {'state':m['state'],'note':'STOP jest sprawdzany między krokami. Nie cofa już wysłanego API i nie przerywa atomowo trwającego efektu.'}
    def tick(self,now=None):
        now=time.time() if now is None else now
        with self.lock:
            if self.busy:return
            for m in self.state['missions'].values():
                if m['state'] in {'QUEUED','WAITING'} and now>=m['deadline']:m['state']='EXPIRED'
            m=next((x for x in self.state['missions'].values() if x['state']=='QUEUED' and x['next_at']<=now),None)
            if not m:self.save();return
            m['state']='RUNNING';self.busy=True;self.save()
        try:
            p=read_json(self.control/'plans'/(m['plan_id']+'.json'))
            receipt=[]
            for i,s in enumerate(p['steps']):
                require(time.time()<m['deadline'],'Deadline misji osiągnięty.','EXPIRED')
                require(not m.get('stop_requested'),'Zatrzymano przed następnym krokiem.','STOPPED')
                m['step']=i;self.save()
                result=self.perform(s,job_id=m['id']+'-'+str(m['runs'])+'-'+str(i))
                receipt.append({'operation':s['op'],'result':result,'finished_at':time.time()})
                m['current_results']=receipt;self.save()
            m['results'].append(receipt);m['runs']+=1;m.pop('current_results',None)
            if m.get('stop_requested'):m['state']='STOPPED'
            elif m['runs']>=m['max_runs']:m['state']='SUCCEEDED'
            elif m['mode']=='event':m['state']='WAITING'
            else:m['state']='QUEUED';m['next_at']=time.time()+m['interval']
        except Exception as e:
            code=getattr(e,'code','INTERNAL_ERROR')
            m.update(state='NEEDS_RECONCILIATION' if code in {'REMOTE_UNCERTAIN','PROCESS_TIMEOUT'} else code if code in {'STOPPED','EXPIRED'} else 'FAILED',
                error=str(e) if isinstance(e,TaskError) else 'Błąd wykonania; sprawdź lokalny raport.',code=code)
        finally:
            with self.lock:self.busy=False;self.save()
    def loop(self):
        while not self.shutdown.is_set():self.tick();self.shutdown.wait(.5)
    def snapshot(self,args,include_deleted=False):
        name=ref_name(args['ref']);a=self.state['artifacts'].get(name)
        require(a is not None,'Nieznany artefakt.')
        require(include_deleted or not a.get('deleted'),'Artefakt został ukryty. Najpierw go przywróć.')
        require(a['revision']==args['base_revision'],'Artefakt zmienił się po zatwierdzeniu planu.','STALE_REFERENCE')
        p=self.work/'artifacts'/name/f"v{a['revision']:04d}"
        man=read_json(p/'manifest.json');files={}
        for filename,meta in man['files'].items():
            raw=(p/'files'/safe_file(filename)).read_bytes()
            require(hashlib.sha256(raw).hexdigest()==meta['sha256'],'Zmiana pliku poza systemem.','CONTENT_CHANGED')
            files[filename]={'encoding':meta['encoding'],'data':raw.decode() if meta['encoding']=='utf8' else base64.b64encode(raw).decode()}
        return name,a,man,files
    def store_artifact(self,name,kind,title,spec,files,deleted=False):
        revision=self.state['artifacts'].get(name,{}).get('revision',0)+1
        path=self.work/'artifacts'/name/f'v{revision:04d}'
        require(not path.exists(),'Wersja już istnieje.','VERSION_CONFLICT')
        meta={}
        for n,f in files.items():
            raw=decode_file(f);atomic(path/'files'/safe_file(n),raw,0o644)
            meta[n]={'sha256':hashlib.sha256(raw).hexdigest(),'encoding':f['encoding'],'bytes':len(raw)}
        manifest={'name':name,'kind':kind,'title':title,'revision':revision,'spec':spec,'files':meta,'deleted':deleted,'created_at':time.time()}
        save_json(path/'manifest.json',manifest)
        self.state['artifacts'][name]={k:manifest[k] for k in ['name','kind','title','revision','deleted','created_at']}
        self.save();return {'ref':f'artifact://{name}@{revision}','files':list(meta),'sha256':digest(manifest),'deleted':deleted}
    def perform(self,step,job_id):
        op=step['op'];a=copy.deepcopy(step['args'])
        if op=='taskand.inspect':return {'version':VERSION,'compose_revision':self.config.get('compose_revision',0),'artifacts':len(self.state['artifacts']),'services':list(self.state['services'])}
        if op=='artifact.create':
            require(a['name'] not in self.state['artifacts'],'Artefakt już istnieje.','ALREADY_EXISTS')
            result=self.runner.worker('artifact.render',{'kind':a['kind'],'title':a['title'],'spec':a.get('spec',{})})
            return self.store_artifact(a['name'],a['kind'],a['title'],result['spec'],result['files'])
        if op in {'artifact.update','artifact.delete','artifact.restore','ci.prepare','git.commit'}|REMOTE|{'service.deploy'}:
            if op!='ci.trigger':name,current,manifest,files=self.snapshot(a,op in {'artifact.restore','artifact.delete'})
        if op=='artifact.update':
            title=a.get('title',manifest['title']);spec=a.get('spec',manifest['spec'])
            if 'title' in a and manifest['kind']=='presentation' and 'slides' in spec:
                spec=copy.deepcopy(spec);spec['slides'][0]['title']=title
            result=self.runner.worker('artifact.render',{'kind':manifest['kind'],'title':title,'spec':spec})
            return self.store_artifact(name,manifest['kind'],title,result['spec'],result['files'])
        if op=='artifact.delete':return self.store_artifact(name,manifest['kind'],manifest['title'],manifest['spec'],files,True)
        if op=='artifact.restore':
            path=self.work/'artifacts'/name/f"v{a['version']:04d}";old=read_json(path/'manifest.json')
            require(old is not None,'Brak wersji do przywrócenia.')
            for filename,meta in old['files'].items():
                require(hashlib.sha256((path/'files'/safe_file(filename)).read_bytes()).hexdigest()==meta['sha256'],'Historyczna wersja została zmieniona poza systemem.','CONTENT_CHANGED')
            restored={n:{'encoding':v['encoding'],'data':(path/'files'/safe_file(n)).read_text('utf-8') if v['encoding']=='utf8' else base64.b64encode((path/'files'/n).read_bytes()).decode()} for n,v in old['files'].items()}
            return self.store_artifact(name,old['kind'],old['title'],old['spec'],restored)
        if op=='ci.prepare':
            require(manifest['kind']=='project','CI w v0.5 dotyczy artefaktów project.')
            files['.github/workflows/ci.yaml' if a['provider']=='github' else '.gitlab-ci.yml']=utf(GITHUB_CI if a['provider']=='github' else GITLAB_CI)
            spec=copy.deepcopy(manifest['spec']);spec.setdefault('files',{})['.github/workflows/ci.yaml' if a['provider']=='github' else '.gitlab-ci.yml']=GITHUB_CI if a['provider']=='github' else GITLAB_CI
            return self.store_artifact(name,manifest['kind'],manifest['title'],spec,files)
        if op=='git.commit':
            bundle_path=self.work/'repos'/(name+'.bundle')
            payload={'files':files,'message':a.get('message','taskand: snapshot')}
            if bundle_path.exists():payload['bundle']=base64.b64encode(bundle_path.read_bytes()).decode()
            result=self.runner.worker('git.commit',payload);atomic(bundle_path,base64.b64decode(result.pop('bundle')))
            return result
        if op in REMOTE|{'ci.status'}:
            provider='github' if op.startswith('github') else 'gitlab' if op.startswith('gitlab') else a['provider']
            if provider=='gitlab' and op!='gitlab.create':require(a.get('project_id') in self.config.get('gitlab_projects',[]),'Projekt GitLab poza zatwierdzonym zakresem.','SCOPE_BLOCKED')
            payload={'args':a,'job_id':job_id,'credential':secret(provider)}
            if op not in {'ci.trigger','ci.status'}:payload['files']=files
            result=self.runner.worker(op,payload)
            if op=='gitlab.create':
                self.config.setdefault('gitlab_projects',[]).append(result['project_id']);self.save_config()
            return result
        if op=='service.deploy':
            require(manifest['kind'] in {'app','service'} and manifest['spec'].get('template')=='task-list-v1','Automatyczne wdrożenie tylko z zaufanego szablonu aplikacji.','NEEDS_REVIEW')
            require(not any(v['port']==a['port'] and k!=name for k,v in self.state['services'].items()),'Port zajęty przez inną usługę taskand.')
            directory=self.control/'deployments'/job_id;directory.mkdir(parents=True)
            atomic(directory/'index.html',decode_file(files['index.html']),0o644)
            df=f'FROM {self.config["seed_tag"]}\nCOPY index.html /app-public/index.html\nUSER 10001:10001\nENTRYPOINT ["python", "-m", "taskand", "static", "/app-public", "8080"]\n'
            atomic(directory/'Dockerfile',df)
            tag='taskand-app:'+job_id;run(['docker','build','--pull=false','-q','-t',tag,str(directory)],timeout=600)
            old=copy.deepcopy(self.state['services'].get(name))
            self.state['services'][name]={'image':tag,'port':a['port'],'artifact':f'artifact://{name}@{manifest["revision"]}'};self.save()
            try:self.runner.apply('app-'+name);self.runner.wait_healthy('taskand-app-'+name)
            except Exception:
                if old:self.state['services'][name]=old;self.save();self.runner.apply('app-'+name)
                else:
                    run(self.runner.command()+['stop','app-'+name],timeout=30)
                    self.state['services'].pop(name,None);self.save();self.write_compose()
                raise
            return {'url':f'http://127.0.0.1:{a["port"]}','healthy':True,'compose_revision':self.config['compose_revision']}
        if op=='service.stop':
            name=a['name'];require(name in self.state['services'],'Nie ma takiej zarządzanej usługi.')
            run(self.runner.command()+['stop','app-'+name],timeout=60)
            self.state['services'][name]['stopped']=True;self.save();self.write_compose()
            return {'stopped':name,'data_removed':False}
        if op=='adapter.add':
            require(a['name'] not in self.config['adapters'],'Adapter istnieje. Nie nadpiszę jego tożsamości.')
            self.config['adapters'][a['name']]={k:a[k] for k in ['base_url','model','credential_ref']};self.save_config()
            return {'registered':a['name'],'selected':False,'credential_import_required':not (SECRETS/a['credential_ref']).exists()}
        if op=='adapter.select':
            require(a['name'] in self.config['adapters'],'Nieznany adapter.');self.config['planner']=a['name'];self.save_config();return {'selected':a['name']}
        if op=='orchestrator.propose':
            version=a['version'];require(version not in self.state['candidates'],'Taka wersja kandydata istnieje.')
            directory=self.control/'candidates'/version;directory.mkdir(parents=True)
            atomic(directory/'release.json',json.dumps({'version':version,'welcome':a.get('welcome','taskand.com')},ensure_ascii=False))
            df=f'FROM {self.config["seed_tag"]}\nCOPY release.json /opt/taskand/release.json\nLABEL com.taskand.release="{version}" com.taskand.protocol="1"\n'
            atomic(directory/'Dockerfile',df)
            self.state['candidates'][version]={'state':'PROPOSED','sha256':digest({'dockerfile':df,'release':read_json(directory/'release.json')})};self.save()
            return {'candidate':version,'dockerfile':df,'scope':'Nowe wydanie kontrolera: metadane/powitanie. Bez zmiany kodu jądra i polityk.'}
        if op=='orchestrator.promote':return self.promote(a['version'])
        raise TaskError('Nieobsługiwana operacja.')
    def promote(self,version):
        require(version in self.state['candidates'],'Brak kandydata.')
        cand=self.state['candidates'][version];directory=self.control/'candidates'/version
        require(cand['sha256']==digest({'dockerfile':(directory/'Dockerfile').read_text(),'release':read_json(directory/'release.json')}),'Kandydat zmienił się po zgłoszeniu.')
        tag='taskand-controller:'+version
        run(['docker','build','--pull=false','-q','-t',tag,str(directory)],timeout=600)
        run(['docker','run','--rm','--network','none','--read-only','--tmpfs','/tmp:rw,nosuid,size=256m',tag,'selftest'],timeout=180)
        image=run(['docker','image','inspect',tag,'--format','{{.Id}}'],timeout=20).strip()
        previous=self.config['controller_image'];self.config['previous_controller']=previous;self.config['controller_image']=image;self.save_config()
        try:
            self.runner.apply('controller');self.runner.wait_healthy('taskand-controller')
            cand['state']='ACTIVE';cand['image_id']=image;self.save();return {'active':version,'image_id':image,'previous':previous,'health':'healthy'}
        except Exception:
            self.config['controller_image']=previous;self.save_config();self.runner.apply('controller')
            cand['state']='ROLLED_BACK';self.save();raise
    def compose(self):
        config=self.config;seed=config['seed_image']
        health=lambda port:{'test':['CMD','python','-c',f"import urllib.request;urllib.request.urlopen('http://127.0.0.1:{port}/health',timeout=3)"],'interval':'5s','timeout':'4s','retries':8,'start_period':'10s'}
        services={
            'supervisor':{'image':seed,'container_name':'taskand-supervisor','command':['supervisor'],
                'volumes':['/var/run/docker.sock:/var/run/docker.sock','taskand-control:/control','taskand-work:/work','taskand-secrets:/secrets:ro','taskand-client:/client:ro'],
                'environment':{'DOCKER_CONFIG':'/tmp/docker'},'networks':['control','egress'],'restart':'unless-stopped','read_only':True,'tmpfs':['/tmp:rw,nosuid,size=256m'],
                'healthcheck':health(8091),'pids_limit':256,'mem_limit':'768m','labels':{'com.taskand.role':'trusted-supervisor'}},
            'controller':{'image':config['controller_image'],'container_name':'taskand-controller','command':['controller'],
                'user':'10001:10001','volumes':['taskand-client:/client:ro'],'networks':['control'],
                'ports':[f'127.0.0.1:{config["port"]}:8787'],'environment':{'TASKAND_SUPERVISOR':'http://supervisor:8091'},
                'depends_on':{'supervisor':{'condition':'service_healthy'}},'restart':'unless-stopped','read_only':True,
                'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],'tmpfs':['/tmp:rw,nosuid,size=64m'],
                'healthcheck':health(8787),'pids_limit':128,'mem_limit':'256m','labels':{'com.taskand.role':'replaceable-controller'}}}
        for name,s in self.state['services'].items():
            services['app-'+name]={'image':s['image'],'container_name':'taskand-app-'+name,'user':'10001:10001','read_only':True,
                'ports':[f'127.0.0.1:{s["port"]}:8080'],'networks':['apps'],'cap_drop':['ALL'],'security_opt':['no-new-privileges:true'],
                'tmpfs':['/tmp:rw,nosuid,size=32m'],'pids_limit':64,'mem_limit':'128m','restart':'unless-stopped','healthcheck':health(8080),
                'labels':{'com.taskand.managed':'true','com.taskand.artifact':s['artifact']},**({'profiles':['stopped']} if s.get('stopped') else {})}
        for name,j in list(self.state['processes'].items())[-200:]:services[name]=j
        return {'name':'taskand','services':services,'volumes':{n:{'external':True,'name':n} for n in ['taskand-control','taskand-work','taskand-secrets','taskand-client']},
                'networks':{'control':{'name':'taskand-control-net'},'egress':{'name':'taskand-egress-net'},'apps':{'name':'taskand-apps-net'}}}
    def write_compose(self):
        # JSON is YAML 1.2, so this is a valid docker-compose.yaml with zero template interpolation.
        with file_lock(self.control/'compose.lock'):
            manifest=self.compose();last=read_json(self.control/'docker-compose.yaml')
            if manifest==last:return
            self.config['compose_revision']=self.config.get('compose_revision',0)+1;self.save_config()
            path=self.control/'compose-history'/f"{self.config['compose_revision']:04d}.yaml"
            save_json(path,manifest);save_json(self.control/'docker-compose.yaml',manifest)
    def status(self):
        return {'version':VERSION,'artifacts':list(self.state['artifacts'].values()),'missions':[self.public_mission(m) for m in self.state['missions'].values()],
                'services':self.state['services'],'candidates':self.state['candidates'],'compose':self.compose(),
                'planner':self.config['planner'],'adapters':self.config['adapters'],'github_orgs':self.config['github_orgs'],
                'gitlab_namespaces':self.config['gitlab_namespaces'],'compose_revision':self.config.get('compose_revision',0)}
