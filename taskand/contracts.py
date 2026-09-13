"""The model chooses typed operations, never Docker flags, mounts or executable code."""
from __future__ import annotations
import copy, re
from urllib.parse import urlsplit
from .common import require, slug, text, ref_name, digest, TaskError

OPERATIONS = {
 'artifact.create': ('name kind title spec', 'lokalny plik / nowy artefakt'),
 'artifact.update': ('ref base_revision title spec', 'nowa wersja lokalna'),
 'artifact.delete': ('ref base_revision', 'odwracalne ukrycie artefaktu'),
 'artifact.restore': ('ref base_revision version', 'nowa wersja z historii'),
 'git.commit': ('ref base_revision message', 'lokalny commit bez push'),
 'ci.prepare': ('ref base_revision provider', 'pliki pipeline; bez uruchomienia CI'),
 'github.create': ('ref base_revision org repo visibility', 'utworzenie repozytorium GitHub i commit'),
 'github.pr': ('ref base_revision org repo base title', 'branch + pull request, bez merge'),
 'gitlab.create': ('ref base_revision namespace_id project', 'utworzenie projektu GitLab i commit'),
 'gitlab.mr': ('ref base_revision project_id base title', 'branch + merge request, bez merge'),
 'ci.trigger': ('provider org repo workflow ref project_id', 'uruchomienie zdalnego pipeline'),
 'ci.status': ('provider org repo project_id', 'odczyt statusu pipeline'),
 'service.deploy': ('ref base_revision port', 'lokalna usługa Compose z zaufanego szablonu'),
 'service.stop': ('name', 'zatrzymanie zarządzanej usługi'),
 'adapter.add': ('name base_url model credential_ref', 'rejestracja dostawcy OpenAI Chat JSON'),
 'adapter.select': ('name', 'wybór zatwierdzonego dostawcy'),
 'orchestrator.propose': ('version welcome', 'kandydat następnej wersji kontrolera'),
 'orchestrator.promote': ('version', 'test i wymiana kontrolera, z rollback'),
 'taskand.inspect': ('', 'odczyt stanu'),
}
KINDS = {'presentation', 'dashboard', 'app', 'service', 'readme', 'project'}
REMOTE = {'github.create','github.pr','gitlab.create','gitlab.mr','ci.trigger'}
HIGH = REMOTE | {'service.deploy','service.stop','adapter.add','adapter.select','orchestrator.promote','artifact.delete'}

def validate_plan(raw: dict, context: dict | None = None):
    context = context or {}
    require(isinstance(raw, dict), 'Plan nie jest obiektem JSON.')
    require(set(raw) <= {'normalized','corrections','questions','steps','summary'}, 'Nieznane pola planu.')
    out = copy.deepcopy(raw)
    out.setdefault('normalized', ''); out.setdefault('corrections', []); out.setdefault('questions', [])
    out.setdefault('summary', ''); out.setdefault('steps', [])
    text(out['normalized']); text(out['summary'], 4000)
    require(isinstance(out['corrections'], list) and len(out['corrections']) <= 60, 'Nieprawidłowe korekty.')
    for c in out['corrections']:
        require(isinstance(c, dict) and set(c) == {'from','to'}, 'Nieprawidłowa korekta.')
        text(c['from'],200); text(c['to'],200)
    require(isinstance(out['questions'],list) and len(out['questions']) <= 12, 'Nieprawidłowe pytania.')
    for q in out['questions']: text(q,1000)
    require(isinstance(out['steps'],list) and len(out['steps']) <= 12, 'Za dużo kroków.')
    artifacts = copy.deepcopy(context.get('artifacts', {}))
    for i, step in enumerate(out['steps']):
        op = step.get('op'); require(op in OPERATIONS, f'Brak zatwierdzonej operacji: {op}', 'NEEDS_CAPABILITY')
        args = step.setdefault('args', {})
        if isinstance(args, list):
            fields = OPERATIONS[op][0].split()
            args = {k: v for k, v in zip(fields, args) if v is not None}
            step['args'] = args
        require(isinstance(args,dict), 'Parametry muszą być obiektem.')
        required = {
            'artifact.create':'name kind','artifact.update':'ref','artifact.delete':'ref','artifact.restore':'ref version',
            'git.commit':'ref','ci.prepare':'ref provider','github.create':'ref org repo','github.pr':'ref org repo',
            'gitlab.create':'ref namespace_id project','gitlab.mr':'ref project_id','ci.trigger':'provider ref',
            'ci.status':'provider','service.deploy':'ref port','service.stop':'name','adapter.add':'name base_url model credential_ref',
            'adapter.select':'name','orchestrator.propose':'version','orchestrator.promote':'version','taskand.inspect':''
        }[op].split()
        require(all(k in args for k in required), f'Brak wymaganych parametrów operacji {op}.', 'NEEDS_ARGUMENT')
        allowed = OPERATIONS[op][0].split()
        require(set(args) <= set(allowed), f'Niedozwolone parametry operacji {op}.')
        for k in ('name','org','repo','project','workflow'):
            if k in args: slug(args[k], k)
        if 'ref' in args and op != 'ci.trigger':
            name = ref_name(args['ref'])
            require(name in artifacts or any(s.get('op')=='artifact.create' and s.get('args',{}).get('name')==name for s in out['steps'][:i]), f'Nie ma artefaktu {name}.', 'NEEDS_REFERENCE')
            # Existing references are pinned by the supervisor, not trusted to the model.
            if name in artifacts:
                if '@' in args['ref']: require(int(args['ref'].rsplit('@',1)[1])==artifacts[name]['revision'], 'Jawna wersja nie jest bieżącą wersją. Użyj przywrócenia albo wskaż aktualną.', 'STALE_REFERENCE')
                args['base_revision'] = artifacts[name]['revision']
            else: args['base_revision'] = 1
        for k in ('title','message','welcome'):
            if k in args: text(args[k],6000)
        if 'base' in args: require(args['base'] in {'main','master','develop'}, 'Nieobsługiwana gałąź bazowa.')
        if op == 'artifact.create':
            require(args.get('kind') in KINDS, 'Nieznany rodzaj artefaktu.')
            slug(args.get('name')); args.setdefault('title', args['name']); args.setdefault('spec',{})
            require(isinstance(args['spec'],dict), 'Specyfikacja musi być obiektem.')
            require(args['name'] not in artifacts, 'Artefakt istnieje. Użyj artifact.update.', 'ALREADY_EXISTS')
        if op == 'artifact.update': require(isinstance(args.get('spec',{}),dict), 'Nieprawidłowa zmiana specyfikacji.')
        if op == 'artifact.restore': require(type(args.get('version')) is int and args['version']>=1, 'Brak wersji do przywrócenia.')
        if op in {'github.create','github.pr'}:
            slug(args.get('org')); slug(args.get('repo'))
            require(args['org'] in context.get('github_orgs', []), 'Organizacja nie jest zatwierdzona w konfiguracji. Zmień konfigurację w shellu.', 'SCOPE_BLOCKED')
        if op == 'github.create':
            args.setdefault('visibility','private'); require(args['visibility'] in {'private','public'}, 'Nieprawidłowa widoczność.')
        if op == 'gitlab.create':
            require(type(args.get('namespace_id')) is int and args['namespace_id'] in context.get('gitlab_namespaces',[]), 'Namespace GitLab nie jest zatwierdzony.', 'SCOPE_BLOCKED')
            slug(args.get('project'))
        if op in {'gitlab.mr'}: require(type(args.get('project_id')) is int and args['project_id']>0,'Brak project_id.')
        if op in {'ci.prepare','ci.status','ci.trigger'}:
            require(args.get('provider') in {'github','gitlab'}, 'Wybierz github lub gitlab.')
        if op in {'ci.status','ci.trigger'} and args['provider']=='github':
            require(args.get('org') in context.get('github_orgs',[]), 'Organizacja nie jest zatwierdzona.', 'SCOPE_BLOCKED')
            slug(args.get('repo'))
        if op == 'service.deploy': require(type(args.get('port')) is int and 8800 <= args['port'] <= 8899, 'Dostępne porty: 8800–8899.')
        if op in {'ci.status','ci.trigger'} and args['provider']=='gitlab': require(type(args.get('project_id')) is int and args['project_id'] in context.get('gitlab_projects',[]),'Projekt GitLab poza zatwierdzonym zakresem.','SCOPE_BLOCKED')
        if op=='ci.trigger': require(isinstance(args.get('ref'),str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_./-]{0,120}',args['ref']), 'Nieprawidłowa gałąź pipeline.')
        if op.startswith('orchestrator.'):
            require(isinstance(args.get('version'),str) and re.fullmatch(r'\d+\.\d+\.\d+',args['version']), 'Wersja musi mieć format X.Y.Z.')
        if op == 'adapter.add':
            u = urlsplit(args.get('base_url',''))
            require(u.scheme=='https' and bool(u.hostname) and not u.username and not u.password and not u.query and not u.fragment, 'Adapter wymaga jawnego adresu HTTPS bez credentials.')
            slug(args.get('credential_ref')); text(args.get('model'),200)
            require(args['credential_ref']=='llm-'+args['name'], 'Nowy adapter musi użyć osobnego sekretu llm-NAZWA; nie wolno przekazywać tokenu GitHub/GitLab do LLM.')
        if op=='artifact.create': artifacts[args['name']]={'revision':1}
        elif op in {'artifact.update','artifact.delete','artifact.restore','ci.prepare'}: artifacts[ref_name(args['ref'])]['revision'] += 1
    out['risk'] = 'high' if any(s['op'] in HIGH for s in out['steps']) else 'local'
    out['effects'] = [OPERATIONS[s['op']][1] for s in out['steps']]
    out['executable'] = bool(out['steps']) and not out['questions']
    return out

def dsl(plan):
    import json
    return '\n'.join(f"{i+1:02d} {s['op']}({', '.join(k+'='+json.dumps(v,ensure_ascii=False) for k,v in s['args'].items())})" for i,s in enumerate(plan['steps']))
