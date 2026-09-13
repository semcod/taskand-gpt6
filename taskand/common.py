"""Small, explicit primitives shared by the bootstrap and trusted workers."""
from __future__ import annotations
import contextlib, hashlib, json, os, re, secrets, subprocess, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

VERSION = '0.5.0'
ROOT = Path(__file__).resolve().parents[1]
CONTROL = Path(os.getenv('TASKAND_CONTROL', '/control'))
WORK = Path(os.getenv('TASKAND_WORK', '/work'))
SECRETS = Path(os.getenv('TASKAND_SECRETS', '/secrets'))
CLIENT = Path(os.getenv('TASKAND_CLIENT', '/client'))
MAX_BODY = 2_000_000
class TaskError(Exception):
    def __init__(self, message: str, code: str = 'BLOCKED'):
        super().__init__(message); self.code = code

def require(ok, message, code='BLOCKED'):
    if not ok: raise TaskError(message, code)

def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()

def digest(value) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()

def read_json(path: Path, default=None):
    try: return json.loads(path.read_text('utf-8'))
    except FileNotFoundError: return default

def atomic(path: Path, data: bytes | str, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = data.encode('utf-8') if isinstance(data, str) else data
    fd, name = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)

def save_json(path: Path, value, mode=0o600):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n', mode)

def slug(value, label='nazwa'):
    require(isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}', value), f'Nieprawidłowa {label}.')
    require(value not in {'.', '..'} and '..' not in value, f'Nieprawidłowa {label}.')
    return value

def safe_file(name: str):
    require(isinstance(name, str) and len(name) < 240, 'Nieprawidłowa ścieżka pliku.')
    require('\\' not in name and not name.startswith('/') and all(p not in {'', '.', '..', '.git'} for p in name.split('/')), 'Ścieżka wychodzi poza artefakt.')
    require(not any(x in name.lower().split('/') for x in ('.env', '.secrets', 'credentials.json')), 'Sekrety nie są artefaktami.')
    require(not any(ord(c) < 32 for c in name), 'Znaki sterujące w ścieżce.')
    return name

def ref_name(ref: str):
    require(isinstance(ref, str), 'Brak odwołania do artefaktu.')
    require(re.fullmatch(r'(?:artifact://)?[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}(?:@[1-9][0-9]*)?',ref), 'Nieprawidłowe odwołanie do artefaktu.')
    val = ref.removeprefix('artifact://').split('@')[0]
    return slug(val, 'nazwa artefaktu')

def text(value, limit=20000):
    require(isinstance(value, str) and len(value) <= limit, 'Za długa lub nieprawidłowa treść.')
    return value

def uid(prefix='p'): return prefix + secrets.token_hex(6)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TaskError('Przekierowanie HTTP zablokowane; sekret nie zostanie przekazany dalej.', 'REDIRECT_BLOCKED')

def http_json(url, method='GET', data=None, headers=None, timeout=40):
    """Never forward Authorization to a redirected origin or expose response bodies on error."""
    payload = None if data is None else canonical(data)
    req = Request(url, data=payload, method=method, headers={'Content-Type': 'application/json', **(headers or {})})
    try:
        with build_opener(NoRedirect()).open(req, timeout=timeout) as r:
            raw = r.read(8_000_001)
            require(len(raw) <= 8_000_000, 'Odpowiedź zewnętrzna jest za duża.')
            return json.loads(raw) if raw else {}
    except HTTPError as e:
        raise TaskError(f'Usługa zwróciła HTTP {e.code}. Sprawdź konto, uprawnienia, model i endpoint.', f'HTTP_{e.code}') from None
    except (URLError, TimeoutError, OSError) as e:
        raise TaskError('Brak potwierdzonej odpowiedzi usługi; przed ponowieniem zapisu sprawdź stan zewnętrzny.', 'REMOTE_UNCERTAIN') from None
    except (ValueError, UnicodeError):
        raise TaskError('Usługa nie zwróciła poprawnego JSON.', 'INVALID_RESPONSE') from None

def run(argv: list[str], *, data=None, cwd=None, timeout=120, env=None):
    """No shell=True, no user-controlled shell program."""
    try:
        p = subprocess.run(argv, input=data, text=True, capture_output=True, cwd=cwd,
                           timeout=timeout, env=env, check=False)
    except subprocess.TimeoutExpired:
        raise TaskError('Przekroczono limit procesu. Sprawdź, czy efekt zdążył powstać.', 'PROCESS_TIMEOUT') from None
    except FileNotFoundError:
        raise TaskError(f'Brak wymaganego programu: {argv[0]}', 'MISSING_EXECUTABLE') from None
    if p.returncode:
        # stderr may contain secrets/URLs; do not persist arbitrary child diagnostics.
        raise TaskError(f'Proces {Path(argv[0]).name} zakończył się kodem {p.returncode}.', 'PROCESS_FAILED')
    return p.stdout

def secret(name):
    p = SECRETS / slug(name)
    try:
        raw = p.read_text('utf-8').strip()
    except FileNotFoundError:
        raise TaskError(f'Brak poświadczenia {name}. Użyj credentials import.', 'NEEDS_CREDENTIAL') from None
    require(bool(raw), 'Puste poświadczenie.', 'NEEDS_CREDENTIAL')
    return raw

def import_secret(name, value):
    slug(name); value = value.strip()
    require(8 <= len(value) <= 16384 and '\n' not in value and '\r' not in value, 'Nieprawidłowe poświadczenie.')
    SECRETS.mkdir(parents=True, exist_ok=True); os.chmod(SECRETS, 0o700)
    atomic(SECRETS / name, value)

@contextlib.contextmanager
def file_lock(path: Path):
    # Linux containers are the supported execution runtime, including Docker Desktop.
    import fcntl
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(f, fcntl.LOCK_UN)
