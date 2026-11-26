"""Assemble a draft Harbor package from sandbox evidence without executing generated code."""
from pathlib import Path
import re
import shutil
from .harbor_verifier import protected_manifest
from .intake import write_json
from .packaging import check


def assemble(repo,draft,pkg,commit,nop):
    if not re.fullmatch('[0-9a-f]{40}',commit or ''): raise ValueError('A full base commit hash is required for packaging')
    pkg.mkdir(parents=True,exist_ok=False)
    for d in ('environment','solution','tests'): (pkg/d).mkdir()
    for src,dst in [('instruction.md','instruction.md'),('solution.patch','solution/solution.patch'),('test_feature.py','tests/test_feature.py')]: shutil.copyfile(draft/src,pkg/dst)
    shutil.copyfile(Path(__file__).with_name('harbor_verifier.py'),pkg/'tests/verifier.py')
    write_json(pkg/'tests/protected_files.json',protected_manifest(repo))
    write_json(pkg/'tests/fail_to_pass.json',sorted(nop['feature']['nodes']))
    write_json(pkg/'tests/pass_to_pass.json',sorted(n for n,s in nop['regression']['outcomes'].items() if s=='passed'))
    write_json(pkg/'tests/regression_nodes.json',sorted(nop['regression']['nodes']))
    (pkg/'task.toml').write_text(f'''version = "1.0"
[metadata]
repository = "https://github.com/pallets/click"
base_commit = "{commit}"
license = "BSD-3-Clause"
status = "draft_unvalidated"
category = "software-engineering"
tags = ["python", "click", "feature-development"]
[verifier]
timeout_sec = 1200.0
[agent]
timeout_sec = 1200.0
[environment]
build_timeout_sec = 900.0
cpus = 2
memory_mb = 4096
storage_mb = 10240
''',encoding='utf-8')
    (pkg/'environment/Dockerfile').write_text(f'''FROM python:3.13.5-slim
RUN apt-get update && apt-get install -y --no-install-recommends git less ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/pallets/click.git /app && git -C /app checkout --detach {commit}
WORKDIR /app
RUN python -m pip install --no-cache-dir pytest==9.0.2 flit_core==3.12.0 && python -m pip install --no-build-isolation --no-deps -e .
''',encoding='utf-8')
    for dest,body in [('solution/solve.sh','#!/bin/bash\nset -euo pipefail\ncd /app\ngit apply --check /solution/solution.patch\ngit apply /solution/solution.patch\n'),('tests/test.sh','#!/bin/bash\nset -euo pipefail\nexec python /tests/verifier.py --repo /app --tests /tests --out /logs/verifier\n')]:
        p=pkg/dest; p.write_text(body,encoding='utf-8',newline='\n'); p.chmod(0o755)
    return check(pkg)
