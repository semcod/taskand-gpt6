"""Trusted workers. Generated *data* is rendered by these templates, not executed."""
from __future__ import annotations
import base64, copy, html, io, json, os, shutil, tempfile, zipfile
from pathlib import Path
from urllib.parse import quote
from .common import ROOT, VERSION, TaskError, require, safe_file, slug, text, run, http_json

STYLE = '''*{box-sizing:border-box}body{margin:0;padding:clamp(20px,6vw,70px);background:#f4f0e7;color:#252722;font:17px/1.55 system-ui,sans-serif}main{max-width:1100px;margin:auto}h1{font:clamp(34px,6vw,68px)/1.05 Georgia,serif;letter-spacing:-2px}h2{font-size:24px}small,.eyebrow{font:12px/1.5 monospace;letter-spacing:2px;text-transform:uppercase;color:#a4462c}section{padding:30px 0;border-bottom:1px solid #cfcfc2}article{background:#fffdf5;padding:22px;border:1px solid #d6d5c7;border-radius:12px}button,input,select{font:inherit;padding:10px;border:1px solid #c6c8b8;border-radius:6px}button{cursor:pointer;background:#263b31;color:white}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:18px}.big{font:46px Georgia,serif}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:12px;border-bottom:1px solid #ddd}footer{margin-top:40px;font-size:12px;color:#616658}pre{white-space:pre-wrap} .bar{background:#ac553b;height:12px;border-radius:6px}'''

DASHBOARD_SCRIPT = "document.querySelector('#filter').oninput=e=>document.querySelectorAll('tbody tr').forEach(r=>r.hidden=!r.cells[0].textContent.toLowerCase().includes(e.target.value.toLowerCase()));"
TASKLIST_SCRIPT = "document.querySelector('#form').onsubmit=e=>{e.preventDefault();const input=document.querySelector('#item');if(!input.value.trim())return;const li=document.createElement('li'),check=document.createElement('input');check.type='checkbox';li.append(check,document.createTextNode(' '+input.value));document.querySelector('#list').append(li);input.value='';};"

def utf(s): return {'encoding':'utf8','data':s}
def binary(b): return {'encoding':'base64','data':base64.b64encode(b).decode()}
def decode_file(f):
    require(isinstance(f,dict) and set(f)=={'encoding','data'},'Nieprawidłowy plik.')
    require(f['encoding'] in {'utf8','base64'},'Nieznane kodowanie.')
    return f['data'].encode('utf-8') if f['encoding']=='utf8' else base64.b64decode(f['data'],validate=True)

def page(title, body, script=''):
    return '<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>'+STYLE+'</style><main><div class="eyebrow">taskand / artefakt</div>'+body+'<footer>Wersjonowany artefakt taskand. Dane demonstracyjne, chyba że wskazano inne źródło.</footer></main>' + ('<script>'+script+'</script>' if script else '')+'</html>'

def default_slides(title):
    return [{'title':title,'body':'Od zdania do wersjonowanego rezultatu.\nTekst, plan, artefakt i dowód wykonania.'},
            {'title':'Jedna przestrzeń pracy','body':'Przywołuj artefakty po nazwie i wersji.\nTwórz, zmieniaj, porównuj i przywracaj.'},
            {'title':'Kontrola zmian','body':'Najpierw plan i różnica.\nPotem zatwierdzenie konkretnych efektów.\nNigdy nie wykonuj samego wpisywania.'},
            {'title':'Procesy w kontenerach','body':'Kontrakt komendy → Dockerfile → obraz → zadanie.\nCompose opisuje usługi, a nadzorca stosuje zatwierdzony stan.'},
            {'title':'Następny krok','body':'Przygotuj pierwszą wersję.\nSprawdź rezultat.\nZaproponuj kolejną zmianę.'}]

def render_presentation(title, spec):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    slides = spec.get('slides', default_slides(title))
    require(isinstance(slides,list) and 1 <= len(slides)<=30,'Prezentacja: od 1 do 30 slajdów.')
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    sections=[]
    for i,s in enumerate(slides):
        st=text(s.get('title',''),140); body=text(s.get('body',''),1200)
        require(len(body.split('\n'))<=9,'Maksymalnie 9 wierszy treści na slajdzie.')
        slide=prs.slides.add_slide(prs.slide_layouts[6]); slide.background.fill.solid(); slide.background.fill.fore_color.rgb=RGBColor.from_string('F4F0E7')
        def box(x,y,w,h,content,size,color='252722',font='Arial',bold=False):
            shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); tf=shape.text_frame; tf.word_wrap=True
            tf.margin_left=0;tf.margin_right=0;tf.margin_top=0;tf.margin_bottom=0
            for k,line in enumerate(content.split('\n')):
                p=tf.paragraphs[0] if k==0 else tf.add_paragraph(); p.text=line;p.font.size=Pt(size);p.font.name=font;p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color);p.space_after=Pt(14)
            return shape
        box(.75,.45,11.8,.3,'TASKAND.COM   /   OD INTENCJI DO REZULTATU',11,'9B4C35')
        box(.75,1.25,11.8,1.55,st,40,'252722','Georgia')
        box(.82,3.15,11.5,3.5,body,22)
        box(.75,7.02,10,.22,'Wersjonowane artefakty · jawne efekty · kontrolowana ewolucja',10,'63705B')
        box(11.5,6.93,1,.4,f'{i+1:02d} / {len(slides):02d}',12,'9B4C35')
        sections.append('<section><small>'+f'{i+1:02d}'+'</small><h1>'+html.escape(st)+'</h1><p>'+html.escape(body).replace('\n','<br>')+'</p></section>')
    out=io.BytesIO();prs.save(out)
    return {'presentation.pptx':binary(out.getvalue()),'index.html':utf(page(title,''.join(sections)))}, {'slides':slides,**{k:v for k,v in spec.items() if k!='slides'}}

def render_artifact(kind,title,spec):
    require(kind in {'presentation','dashboard','app','service','readme','project'},'Nieobsługiwany typ artefaktu.')
    title=text(title,140); require(isinstance(spec,dict),'Brak specyfikacji.')
    spec=copy.deepcopy(spec); files={}
    if kind=='presentation': return render_presentation(title,spec)
    if kind=='readme':
        content=text(spec.get('content',f'# {title}\n\nArtefakt utworzony w taskand.\n'))
        spec['content']=content;files={'README.md':utf(content),'index.html':utf(page(title,'<h1>'+html.escape(title)+'</h1><pre>'+html.escape(content)+'</pre>'))}
    elif kind=='dashboard':
        rows=spec.get('rows',[{'label':'Styczeń','value':120},{'label':'Luty','value':180},{'label':'Marzec','value':150}])
        require(isinstance(rows,list) and 1<=len(rows)<=100,'Dashboard wymaga 1–100 rekordów.')
        for r in rows:
            text(r.get('label'),80);require(type(r.get('value')) in {int,float} and abs(r['value'])<1e12,'Wartość musi być skończoną liczbą.')
        spec['rows']=rows; unit=text(spec.get('unit','jednostek'),40);spec['unit']=unit
        total=sum(r['value'] for r in rows); peak=max(abs(r['value']) for r in rows) or 1
        table=''.join('<tr><td>'+html.escape(r['label'])+'</td><td>'+html.escape(str(r['value']))+'</td><td><div class="bar" style="width:'+str(round(abs(r['value'])/peak*100,2))+'%"></div></td></tr>' for r in rows)
        body='<h1>'+html.escape(title)+'</h1><p>Źródło: '+html.escape(spec.get('source','dane demonstracyjne'))+'</p><div class="cards"><article><small>Łącznie</small><div class="big">'+str(total)+'</div>'+html.escape(unit)+'</article><article><small>Rekordy</small><div class="big">'+str(len(rows))+'</div></article></div><section><label>Filtruj etykiety <input id="filter" placeholder="np. Luty"></label><table><thead><tr><th>Okres / kategoria</th><th>Wartość</th><th>Skala</th></tr></thead><tbody>'+table+'</tbody></table></section>'
        files={'index.html':utf(page(title,body,DASHBOARD_SCRIPT)),'data.json':utf(json.dumps(rows,ensure_ascii=False,indent=2))}
    elif kind in {'app','service'}:
        # This runnable app is deliberately a known template. Arbitrary source belongs in project candidates.
        items=spec.get('items',['Opisz cel','Sprawdź plan','Zatwierdź wersję']);require(isinstance(items,list) and len(items)<=50,'Za dużo elementów.')
        for item in items:text(item,240)
        spec['items']=items; spec['template']='task-list-v1'
        li=''.join('<li><label><input type="checkbox"> '+html.escape(x)+'</label></li>' for x in items)
        body='<h1>'+html.escape(title)+'</h1><p>Lokalna lista zadań. Stan pól pozostaje w bieżącej karcie.</p><article><form id="form"><input id="item" maxlength="200" placeholder="Nowe zadanie"><button>Dodaj</button></form><ul id="list">'+li+'</ul></article>'
        script=TASKLIST_SCRIPT
        files={'index.html':utf(page(title,body,script)),'app.spec.json':utf(json.dumps(spec,ensure_ascii=False,indent=2))}
    elif kind=='project':
        supplied=spec.get('files',{})
        require(isinstance(supplied,dict) and len(supplied)<=200,'Nieprawidłowe pliki projektu.')
        if spec.get('template','taskand')=='taskand':
            # Export this very application, not a README-only placeholder.
            for folder in ['taskand','web','tests','examples','docs']:
                for p in (ROOT/folder).rglob('*'):
                    if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.png','.pptx','.zip'}:
                        files[p.relative_to(ROOT).as_posix()]=utf(p.read_text('utf-8'))
            for n in ['README.md','SECURITY.md','requirements.txt','.gitignore','.dockerignore','.env.example','docker-compose.yaml']:
                if (ROOT/n).exists():files[n]=utf((ROOT/n).read_text('utf-8'))
            from .packaging import build_dockerfile
            files['Dockerfile']=utf(build_dockerfile())
        else:
            files={'app.py':utf('print("Hello from taskand")\n'),'tests/test_app.py':utf('import unittest\nclass Smoke(unittest.TestCase):\n    def test_ready(self): self.assertTrue(True)\n')}
        for name,content in supplied.items():files[safe_file(name)]=utf(text(content,100000))
        files.setdefault('README.md',utf('# '+title+'\n\nProjekt zarządzany przez taskand.\n'))
        if 'content' in spec:files['README.md']=utf(text(spec['content'],100000))
    # User source is inert unless explicitly committed/deployed under the appropriate policy.
    require(len(files)<=500 and sum(len(f['data']) for f in files.values())<6_000_000,'Artefakt przekracza limit rozmiaru.')
    return files,spec

GITHUB_CI='''name: Taskand CI
on:
  push:
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: ci-${{ github.ref }}
  cancel-in-progress: true
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - name: Build reviewed Dockerfile
        run: docker build -t taskand-ci .
      - name: Test without network and host mounts
        run: docker run --rm --network none --read-only --tmpfs /tmp:rw,nosuid,size=256m taskand-ci selftest
'''
GITLAB_CI='''stages: [verify]
verify:
  image: python:3.12-slim
  stage: verify
  before_script:
    - apt-get update && apt-get install -y --no-install-recommends git
    - pip install -r requirements.txt
  script:
    - python -m unittest discover -s tests -v
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
'''

def git_commit(payload):
    with tempfile.TemporaryDirectory() as temp:
        temp=Path(temp); repo=temp/'repo';repo.mkdir()
        bundle=payload.get('bundle')
        if bundle:
            (temp/'in.bundle').write_bytes(base64.b64decode(bundle))
            run(['git','-c','core.hooksPath=/dev/null','clone','-q',str(temp/'in.bundle'),str(repo)])
        else:run(['git','init','-q','-b','main'],cwd=repo)
        run(['git','config','core.hooksPath','/dev/null'],cwd=repo)
        run(['git','config','user.name','taskand'],cwd=repo);run(['git','config','user.email','taskand@localhost'],cwd=repo)
        for p in repo.iterdir():
            if p.name=='.git':continue
            if p.is_dir():shutil.rmtree(p)
            else:p.unlink()
        for name,value in payload['files'].items():
            p=repo/safe_file(name);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(decode_file(value))
        run(['git','add','--all'],cwd=repo)
        status=run(['git','status','--porcelain'],cwd=repo)
        if status:run(['git','commit','-q','-m',text(payload.get('message','taskand: snapshot'),1000)],cwd=repo)
        sha=run(['git','rev-parse','HEAD'],cwd=repo).strip()
        run(['git','bundle','create',str(temp/'out.bundle'),'--all'],cwd=repo)
        return {'commit':sha,'bundle':base64.b64encode((temp/'out.bundle').read_bytes()).decode(),'changed':bool(status)}

class GitHub:
    def __init__(self,token):self.headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'}
    def api(self,path,method='GET',data=None):return http_json('https://api.github.com'+path,method,data,self.headers)
    def commit_files(self,full,branch,files,message):
        prefix='/repos/'+full
        head=self.api(prefix+'/git/ref/heads/'+quote(branch,safe=''))['object']['sha']
        base=self.api(prefix+'/git/commits/'+head)['tree']['sha'];tree=[]
        for name,f in files.items():
            safe_file(name)
            blob=self.api(prefix+'/git/blobs','POST',{'content':f['data'],'encoding':'utf-8' if f['encoding']=='utf8' else 'base64'})
            tree.append({'path':name,'mode':'100644','type':'blob','sha':blob['sha']})
        created=self.api(prefix+'/git/trees','POST',{'base_tree':base,'tree':tree})
        commit=self.api(prefix+'/git/commits','POST',{'message':message,'tree':created['sha'],'parents':[head]})
        self.api(prefix+'/git/refs/heads/'+quote(branch,safe=''),'PATCH',{'sha':commit['sha'],'force':False})
        verified=self.api(prefix+'/git/ref/heads/'+quote(branch,safe=''))['object']['sha']
        require(verified==commit['sha'],'Nie potwierdzono commitu.','REMOTE_UNCERTAIN')
        return verified
    def perform(self,op,p):
        a=p['args']; full=a.get('org','')+'/'+a.get('repo','')
        if op=='github.probe':return {'login':self.api('/user')['login'],'verified':True}
        if op=='github.create':
            self.api('/orgs/'+a['org'])  # Explicit organization, not a personal account guessed from text.
            try:self.api('/repos/'+full)
            except TaskError as e:
                if e.code!='HTTP_404':raise
            else:raise TaskError('Repozytorium już istnieje; nie nadpiszę go. Użyj osobnego PR.','ALREADY_EXISTS')
            created=self.api('/orgs/'+a['org']+'/repos','POST',{'name':a['repo'],'private':a.get('visibility','private')=='private','auto_init':True,'description':'An intent-driven workspace with controlled container evolution.'})
            require(created['full_name'].lower()==full.lower(),'Niezgodny właściciel repozytorium.')
            sha=self.commit_files(full,created.get('default_branch','main'),p['files'],'taskand: initial reviewed project')
            return {'url':created['html_url'],'commit':sha,'private':created['private'],'verified':True}
        if op=='github.pr':
            base=a.get('base','main'); branch='taskand/'+p['job_id']
            sha=self.api('/repos/'+full+'/git/ref/heads/'+quote(base,safe=''))['object']['sha']
            self.api('/repos/'+full+'/git/refs','POST',{'ref':'refs/heads/'+branch,'sha':sha})
            sha=self.commit_files(full,branch,p['files'],'taskand: reviewed artifact snapshot')
            pr=self.api('/repos/'+full+'/pulls','POST',{'title':a.get('title','taskand: proposed update'),'head':branch,'base':base,'body':'Reviewed plan '+p['job_id']+'. No automatic merge.','draft':True})
            return {'url':pr['html_url'],'commit':sha,'draft':True,'verified':True}
        if op=='ci.trigger':
            self.api('/repos/'+full+'/actions/workflows/'+quote(a.get('workflow','ci.yaml'),safe='')+'/dispatches','POST',{'ref':a.get('ref','main')})
            return {'accepted':True,'verified':False,'note':'Zlecono workflow; powodzenie CI wymaga osobnego odczytu statusu.'}
        if op=='ci.status':
            runs=self.api('/repos/'+full+'/actions/runs?per_page=5').get('workflow_runs',[])
            return {'runs':[{'id':r['id'],'status':r['status'],'conclusion':r['conclusion'],'url':r['html_url']} for r in runs]}
        raise TaskError('Brak operacji GitHub.')

class GitLab:
    def __init__(self,token):self.headers={'PRIVATE-TOKEN':token}
    def api(self,path,method='GET',data=None):return http_json('https://gitlab.com/api/v4'+path,method,data,self.headers)
    def commit(self,project,branch,files,start=None):
        actions=[]
        for name,f in files.items():
            safe_file(name);exists=False
            try:self.api(f'/projects/{project}/repository/files/'+quote(name,safe='')+'?ref='+quote(start or branch,safe=''));exists=True
            except TaskError as e:
                if e.code!='HTTP_404':raise
            actions.append({'action':'update' if exists else 'create','file_path':name,'content':f['data'],'encoding':'text' if f['encoding']=='utf8' else 'base64'})
        data={'branch':branch,'commit_message':'taskand: reviewed snapshot','actions':actions}
        if start:data['start_branch']=start
        return self.api(f'/projects/{project}/repository/commits','POST',data)
    def perform(self,op,p):
        a=p['args']
        if op=='gitlab.create':
            project=self.api('/projects','POST',{'name':a['project'],'path':a['project'],'namespace_id':a['namespace_id'],'visibility':'private','initialize_with_readme':True,'default_branch':'main'})
            c=self.commit(project['id'],'main',p['files'])
            return {'project_id':project['id'],'url':project['web_url'],'commit':c['id'],'verified':True}
        if op=='gitlab.mr':
            branch='taskand/'+p['job_id'];pid=a['project_id'];base=a.get('base','main')
            c=self.commit(pid,branch,p['files'],base)
            mr=self.api(f'/projects/{pid}/merge_requests','POST',{'source_branch':branch,'target_branch':base,'title':'Draft: '+a.get('title','taskand update'),'remove_source_branch':True})
            return {'url':mr['web_url'],'commit':c['id'],'verified':True}
        if op=='ci.trigger':return self.api(f"/projects/{a['project_id']}/pipeline",'POST',{'ref':a.get('ref','main')})
        if op=='ci.status':return {'runs':self.api(f"/projects/{a['project_id']}/pipelines?per_page=5")}
        raise TaskError('Brak operacji GitLab.')

def perform(op,p):
    if op=='install.doctor':
        import pptx
        return {'python':True,'presentation_renderer':True,'version':VERSION,'ok':True}
    if op=='install.answers':
        from .common import CONTROL, save_json
        save_json(CONTROL/'config.json',p);return {'saved':'config.json','ok':True}
    if op=='artifact.render':
        files,spec=render_artifact(p['kind'],p['title'],p.get('spec',{}));return {'files':files,'spec':spec}
    if op=='git.commit':return git_commit(p)
    if op in {'llm.plan','llm.probe'}:
        from .planner import request_llm
        return request_llm(p)
    if op.startswith('github.') or (op.startswith('ci.') and p['args']['provider']=='github'):return GitHub(p['credential']).perform(op,p)
    if op.startswith('gitlab.') or op.startswith('ci.'):return GitLab(p['credential']).perform(op,p)
    raise TaskError('Nieznany worker: '+op)
