"""Read-only repository intake and fail-closed baseline gate for Click."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

HASH = re.compile(r"[a-f0-9]{40}")


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True, stderr=subprocess.STDOUT).strip()


def extract_archive(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            name = PurePosixPath(member.filename)
            if name.is_absolute() or '..' in name.parts or '\\' in member.filename or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f'Unsafe archive entry: {member.filename}')
        z.extractall(destination)
        declared = z.comment.decode('ascii', errors='replace').strip()
    roots = [p for p in destination.iterdir() if p.is_dir()]
    if len(roots) != 1:
        raise ValueError('Expected one repository directory in archive')
    return roots[0], declared if HASH.fullmatch(declared) else None


def inventory(repo):
    modules = []
    for path in sorted((repo / 'src/click').rglob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        symbols = []
        imports = []
        for node in tree.body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                methods = [n.name for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))] if isinstance(node, ast.ClassDef) else []
                symbols.append({'name': node.name, 'kind': type(node).__name__, 'line': node.lineno, 'methods': methods})
            elif isinstance(node, ast.Import):
                imports.extend(n.name for n in node.names)
            elif isinstance(node, ast.ImportFrom):
                imports.append('.' * node.level + (node.module or ''))
        modules.append({'path': path.relative_to(repo).as_posix(), 'symbols': symbols, 'imports': imports})
    return {'modules': modules, 'test_files': [p.relative_to(repo).as_posix() for p in sorted((repo / 'tests').rglob('test_*.py'))]}


def manifest(repo):
    paths = [p for folder in ('src', 'tests') for p in (repo / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc']
    paths += [repo / n for n in ('pyproject.toml', 'LICENSE.txt', 'uv.lock') if (repo / n).is_file()]
    return {p.relative_to(repo).as_posix(): sha256(p) for p in sorted(paths)}


def parse_junit(path):
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    return {'total': len(cases), 'passed': sum(not any(c.find(t) is not None for t in ('failure','error','skipped')) for c in cases), 'failed': sum(c.find('failure') is not None for c in cases), 'errors': sum(c.find('error') is not None for c in cases), 'skipped_or_xfailed': sum(c.find('skipped') is not None for c in cases), 'failure_cases': [{'class': c.get('classname'), 'name': c.get('name'), 'message': next((c.find(t).get('message') for t in ('failure','error') if c.find(t) is not None), None)} for c in cases if c.find('failure') is not None or c.find('error') is not None]}


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def run(repo, out, declared=None, archive_hash=None, timeout=600):
    if not (repo / 'src/click/__init__.py').is_file() or not (repo / 'tests').is_dir():
        raise ValueError('Not a Click repository layout')
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Evidence output directory must be empty')
    verified = None
    origin = None
    clean = None
    if (repo / '.git').exists():
        verified = git(repo, 'rev-parse', 'HEAD')
        origin = git(repo, 'remote', 'get-url', 'origin')
        if origin.rstrip('/') not in ('https://github.com/pallets/click.git', 'https://github.com/pallets/click', 'git@github.com:pallets/click.git'):
            raise ValueError('Expected official pallets/click Git remote')
        clean = not bool(git(repo, 'status', '--porcelain', '--untracked-files=all'))
        if not clean:
            raise ValueError('Git checkout is not clean')
    before = manifest(repo)
    write_json(out / 'source_manifest.json', before)
    write_json(out / 'repository_inventory.json', inventory(repo))
    env = os.environ.copy()
    env['PYTHONPATH'] = str(repo / 'src')
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
    env.pop('PYTEST_ADDOPTS', None)
    command = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '--junitxml', str(out / 'baseline.xml')]
    start = time.monotonic()
    timed_out = False
    with (out / 'baseline.log').open('w', encoding='utf-8') as log:
        try:
            code = subprocess.run(command, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout).returncode
        except subprocess.TimeoutExpired:
            code = None
            timed_out = True
    try:
        result = parse_junit(out / 'baseline.xml')
    except (OSError, ET.ParseError):
        result = None
    unchanged = before == manifest(repo)
    if verified:
        unchanged = unchanged and not bool(git(repo, 'status', '--porcelain', '--untracked-files=all')) and git(repo, 'rev-parse', 'HEAD') == verified
    blockers = []
    if not verified: blockers.append('Archive commit is declared only; verify using official Git checkout.')
    if not shutil.which('less'): blockers.append('Required terminal pager less is missing.')
    if code != 0 or not result or result['passed'] == 0 or result['failed'] or result['errors']: blockers.append('Existing default pytest suite is not green.')
    if not unchanged: blockers.append('Repository source/test integrity changed during run.')
    if timed_out: blockers.append('Baseline run timed out.')
    report = {'schema_version': 1, 'gate': 'PASS_LOCAL_BASELINE' if not blockers else 'BLOCKED', 'declared_archive_commit': declared, 'local_git_commit': verified, 'git_origin': origin, 'git_clean_at_start': clean, 'archive_sha256': archive_hash, 'python': sys.version, 'less_available': bool(shutil.which('less')), 'command': command, 'duration_seconds': round(time.monotonic()-start, 3), 'exit_code': code, 'default_suite_only': True, 'source_and_tests_unchanged': unchanged, 'results': result, 'blockers': blockers, 'harbor_validated': False}
    write_json(out / 'baseline_report.json', report)
    print(json.dumps({k: v for k,v in report.items() if k != 'results'}, indent=2))
    if result: print({k:v for k,v in result.items() if k != 'failure_cases'})
    return 0 if not blockers else 2


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument('--archive', type=Path)
    group.add_argument('--repo', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--timeout', type=int, default=600)
    a = p.parse_args()
    out = a.out.resolve()
    if a.repo:
        repo = a.repo.resolve()
        if out.is_relative_to(repo): p.error('--out must be outside the repository')
        return run(repo, out, timeout=a.timeout)
    with tempfile.TemporaryDirectory(prefix='forge-intake-') as tmp:
        repo, declared = extract_archive(a.archive, Path(tmp))
        return run(repo, out, declared, sha256(a.archive), a.timeout)


if __name__ == '__main__':
    raise SystemExit(main())
