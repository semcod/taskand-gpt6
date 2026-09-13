"""First launch asks questions, runs small Dockerfile jobs, then hands off to Compose."""
from __future__ import annotations
import copy, getpass, json, os, sys, time
from .common import *
from .engine import Engine, DEFAULT_CONFIG

def ask(question,default=''):
    value=input(f'{question} [{default}]: ').strip();return value or default

def install_job(name,config,payload):
    directory=CONTROL/'install'/name;directory.mkdir(parents=True,exist_ok=True)
    df=f'FROM {config["seed_tag"]}\nLABEL com.taskand.install="{name}"\nENTRYPOINT ["python", "-m", "taskand", "worker", "install.{name}"]\n'
    atomic(directory/'Dockerfile',df)
    tag='taskand-install:'+name
    run(['docker','build','--pull=false','-q','-t',tag,str(directory)],timeout=600)
    argv=['docker','run','--rm','-i','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges:true','--tmpfs','/tmp:rw,nosuid,size=64m']
    if name=='answers':argv+=['--mount','type=volume,src=taskand-control,dst=/control']
    else:argv+=['--user','10001:10001']
    result=json.loads(run(argv+[tag],data=json.dumps(payload),timeout=60))
    require(result.get('ok'),result.get('error','Instalacja nie powiodła się.'))
    save_json(directory/'receipt.json',{'operation':'install.'+name,'result':result,'finished_at':time.time()})
    print(f'  ✓ install.{name} — Dockerfile → build → run → wynik potwierdzony',flush=True)

def bootstrap():
    require(sys.stdin.isatty(),'Pierwszy start wymaga docker run -it (albo docker compose run --rm bootstrap).')
    print('\nTASKAND.COM / bootstrap 0.5.0\n')
    print('Dockerfile buduje obraz; uruchomiony kontener wykonuje instalację.\nNadzorca z docker.sock może kontrolować hosta Dockera. To uprawnienie administracyjne, nie zwykła piaskownica.\nZalecane osobne środowisko Docker/VM dla pracy rozwojowej.\n')
    require(ask('Czy świadomie nadajesz nadzorcy dostęp do tego silnika? Wpisz TAK','NIE')=='TAK','Nie przyznano dostępu. Niczego nie uruchomiono.')
    run(['docker','info','--format','{{.OSType}}'],timeout=20)
    run(['docker','compose','version'],timeout=20)
    if (CONTROL/'config.json').exists():
        try: running=run(['docker','inspect','taskand-supervisor','--format','{{.State.Running}}'],timeout=20).strip()=='true'
        except TaskError: running=False
        if running:
            print('Nadzorca już działa; nie zmieniam jego bieżącego stanu.');where();return
        print('Wznawiam istniejący stack bez nadpisywania odpowiedzi.')
        if not (CLIENT/'token').exists():
            CLIENT.mkdir(parents=True,exist_ok=True);atomic(CLIENT/'token',secrets.token_urlsafe(32),0o644);os.chown(CLIENT/'token',10001,10001)
        e=Engine();e.runner.apply('supervisor','controller');where(e.config);return
    conf=copy.deepcopy(DEFAULT_CONFIG)
    conf['goal']=ask('1/5 · Co chcesz osiągnąć?','Zbudować taskand i jego repozytorium')
    org=ask('2/5 · Organizacja GitHub, w której wolno działać (istniejąca nazwa, - pomija)','-')
    if org!='-':conf['github_orgs']=[slug(org)]
    mode=ask('3/5 · Planista: zai / coding / fixture','zai')
    require(mode in {'zai','coding','fixture'},'Nieznany tryb planisty.')
    conf['planner']='fixture' if mode=='fixture' else 'zai'
    endpoint=os.getenv('TASKAND_LLM_BASE_URL') or ('https://api.z.ai/api/coding/paas/v4' if mode=='coding' else 'https://api.z.ai/api/paas/v4')
    conf['adapters']['zai']['base_url']=endpoint.rstrip('/')
    conf['adapters']['zai']['model']=os.getenv('TASKAND_LLM_MODEL') or 'glm-5.3'
    if mode!='fixture':
        key=os.getenv('TASKAND_LLM_API_KEY','').strip()
        if not key:key=getpass.getpass('Klucz Z.ai (ukryty; Enter odracza konfigurację): ').strip()
        if key:import_secret('zai',key)
        else:print('Brak klucza: UI uruchomi się, a analiza LLM będzie zablokowana. Nie zastąpię jej udawanym modelem.')
    conf['default_minutes']=int(ask('4/5 · Domyślny limit misji w minutach (1–120)','20'))
    require(1<=conf['default_minutes']<=120,'Nieprawidłowy limit czasu.')
    require(ask('5/5 · Uruchomić edytor lokalny i nadzorcę? Wpisz START','START')=='START','Instalacja przerwana.')
    # Fixed volume names avoid host-path translation bugs on Docker Desktop.
    for name in ['taskand-control','taskand-work','taskand-secrets','taskand-client']:run(['docker','volume','create',name],timeout=20)
    seed=os.getenv('TASKAND_SEED_IMAGE','taskand:0.5.0')
    image=run(['docker','image','inspect',seed,'--format','{{.Id}}'],timeout=20).strip()
    require(image.startswith('sha256:'),'Nie odczytano tożsamości obrazu.')
    tag='taskand-seed:'+image.split(':')[1][:16];run(['docker','tag',image,tag],timeout=20)
    conf.update(seed_image=image,seed_tag=tag,controller_image=image)
    install_job('doctor',conf,{})
    install_job('answers',conf,conf)
    CLIENT.mkdir(parents=True,exist_ok=True)
    atomic(CLIENT/'token',secrets.token_urlsafe(32),0o644)
    os.chown(CLIENT/'token',10001,10001)
    e=Engine();e.write_compose()
    if mode!='fixture' and (SECRETS/'zai').exists():
        try:
            e.runner.worker('llm.probe',{'adapter':conf['adapters']['zai'],'credential':secret('zai'),'text':'Odpowiedz JSON: normalized=sprawdzenie, corrections=[], questions=[], summary=połączono, steps=[]','context':{}})
            print('  ✓ llm.probe — odpowiedź JSON dostawcy odebrana')
        except TaskError as error:
            print('  ! Połączenie LLM niepotwierdzone:',error.code,'— edytor uruchomi się bez udawanej analizy.')
    e.runner.apply('supervisor','controller');e.runner.wait_healthy('taskand-controller')
    print('\nBootstrap zakończony. Żadnego repozytorium jeszcze nie utworzono.')
    where(conf)
    print('\nPoświadczenie GitHub pobierz świadomie z lokalnego gh (polecenie NA HOŚCIE):')
    print('gh auth token --hostname github.com | docker run --rm -i --mount type=volume,src=taskand-secrets,dst=/secrets taskand:0.5.0 credentials import github')
    print('\nNastępnie wejdź do shellu:')
    print('docker exec -it taskand-controller python -m taskand shell')
    if conf['github_orgs']:
        print('\nPierwsze zdanie:')
        print(f'Stworz projeckt taskand w organizacji {conf["github_orgs"][0]} na github z redme.')

def where(config=None):
    token=(CLIENT/'token').read_text().strip()
    print('\nTUTAJ PISZ ZDANIA:')
    print('http://127.0.0.1:8787/app#token='+token)
    print('Token jest lokalnym kluczem administracyjnym. Nie udostępniaj tego adresu.')
    print('Shell: docker exec -it taskand-controller python -m taskand shell')
