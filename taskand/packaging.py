"""Generate a transparent single-file Docker bootstrap from the shipped source."""
from __future__ import annotations
import io, json, zipfile
from pathlib import Path
from .common import ROOT, VERSION

HEADER = '''# syntax=docker/dockerfile:1
# taskand.com 0.5.0 — self-contained, auditable seed (no remote installer script)
# Build: docker build -t taskand:0.5.0 -f Dockerfile .
# First start: see README or the command printed below by `docker run --rm taskand:0.5.0 help`.
# IMPORTANT: mounting docker.sock grants administrative Docker authority. Docker != complete sandbox.
# Release preparation: pin both upstream images by verified digest; tags here are NOT immutable.
FROM docker:29-cli AS docker-cli
FROM python:3.12-slim AS runtime
COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker-cli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \\
    && rm -rf /var/lib/apt/lists/* \\
    && useradd --uid 10001 --create-home taskand
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/taskand DOCKER_CONFIG=/tmp/docker
WORKDIR /opt/taskand
'''
TAIL='''
RUN pip install --no-cache-dir -r /opt/taskand/requirements.txt
EXPOSE 8787
ENTRYPOINT ["python", "-m", "taskand"]
CMD ["bootstrap"]
'''

def source_files():
    selected={}
    for folder in ['taskand','web','tests','examples','docs','.github']:
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in {'.py','.md','.txt','.html','.css','.js','.json','.yaml','.yml'}:
                selected[p.relative_to(ROOT).as_posix()]=p.read_text('utf-8')
    for name in ['README.md','SECURITY.md','requirements.txt','.env.example','.gitignore','.dockerignore','docker-compose.yaml']:
        if (ROOT/name).exists():selected[name]=(ROOT/name).read_text('utf-8')
    return selected

def build_dockerfile():
    chunks=[HEADER]
    for i,(name,content) in enumerate(sorted(source_files().items())):
        marker='TASKAND_EMBED_'+str(i)
        while marker in content:marker+='X'
        chunks.append(f"COPY <<'{marker}' /opt/taskand/{name}\n{content.rstrip()}\n{marker}\n")
    return '\n'.join(chunks)+TAIL

def release_zip():
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in source_files().items():z.writestr('taskand/'+name,content)
        z.writestr('taskand/Dockerfile',build_dockerfile())
    return out.getvalue()
