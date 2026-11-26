"""Bounded, contract-driven test repair for trusted local Click packages.

Only append reviewed public-API test templates. Never edit requirements,
reference solutions, regression tests or the verifier. No arbitrary LLM execution.
"""
import argparse
import copy
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from .discovery import digest
from .intake import extract_archive, git, manifest, sha256, write_json
from .mutation import analyze, classify, run
from .packaging import check

RULES = (
    ('uppercase the default token', 'discard_transform', 'yes[0].upper()', 'test_repair_affirmative_hint', '''def test_repair_affirmative_hint():
    result = run("\\n", default=True, yes_tokens=[" Okay "], no_tokens=["nope"])
    assert result.exit_code == 0
    assert "OKAY/nope" in result.output
    assert result.output.rstrip().endswith("True")
'''),
    ('Do not change groups without aliases', 'drop_boolean_operand', 'command_aliases or {}', 'test_repair_no_aliases', '''def test_repair_no_aliases():
    group = make(None)
    assert group.list_commands(click.Context(group)) == ["deploy"]
    assert group.get_command(click.Context(group), "unknown") is None
    result = CliRunner().invoke(group, ["deploy", "site"])
    assert result.exit_code == 0 and result.output == "deploy:site\\n"
'''),
)


def propose(instruction, mutant):
    if mutant.get('status') != 'survived':
        return None
    for phrase, op, original, name, code in RULES:
        if phrase in instruction and mutant.get('operator') == op and mutant.get('original') == original:
            return name, code, phrase
    return None


def all_fail(record, expected):
    return classify(record, expected) == 'killed' and all(record['phases'][n]['call'] == 'failed' for n in expected)


def apply(repo, patch):
    subprocess.run(['git', 'apply', '--check', str(patch)], cwd=repo, check=True, capture_output=True)
    subprocess.run(['git', 'apply', str(patch)], cwd=repo, check=True, capture_output=True)


def repair(repo, packages, previous, out, commit, jobs=4, timeout=30):
    if out.exists() or out.is_relative_to(repo) or out.is_relative_to(packages) or out.is_relative_to(previous):
        raise ValueError('output must be new and outside inputs')
    source = manifest(repo)
    prior = json.loads((previous/'mutation_report.json').read_text())
    report = json.loads((packages.parent/'package_report.json').read_text())
    fingerprints = {t['id']: t['files'] for t in report['tasks']}
    if (prior['source_manifest_sha256'] != digest(source) or report['base_commit_candidate'] != commit
        or set(fingerprints) != {p.name for p in packages.iterdir()}
        or set(fingerprints) != {t['task'] for t in prior['tasks']}):
        raise ValueError('input provenance mismatch')
    for ident, hashes in fingerprints.items():
        if check(packages/ident) != hashes: raise ValueError('package hash mismatch')
    out.mkdir(parents=True)
    dest = out/'packages'; shutil.copytree(packages, dest/'tasks')
    updated = copy.deepcopy(report); actions = []
    for task in prior['tasks']:
        ident = task['task']; pkg = dest/'tasks'/ident
        expected = json.loads((pkg/'tests/fail_to_pass.json').read_text())
        target = pkg/'tests/test_feature.py'; instruction = (pkg/'instruction.md').read_text()
        for mutant in task['mutants']:
            if mutant['status'] != 'survived': continue
            entry = {'task': ident, 'title': task['title'], 'mutant': mutant['id'], 'status': 'UNRESOLVED'}
            actions.append(entry)
            patch = previous/ident/mutant['id']/'mutation.patch'
            if sha256(patch) != mutant['patch_sha256']: raise ValueError('mutant evidence hash mismatch')
            proposal = propose(instruction, mutant)
            if proposal is None:
                entry['reason'] = 'No supported contract-derived repair rule; equivalence not established.'
                continue
            name, code, clause = proposal; entry['contract_clause'] = clause; entry['test'] = name
            if any(n.endswith('::'+name) for n in expected):
                entry['reason'] = 'test already present'; continue
            evidence = out/'attempts'/ident/mutant['id']; evidence.mkdir(parents=True)
            new_expected = sorted(expected + ['test_feature.py::'+name]); old = target.read_text()
            # Candidate is isolated and only published after all three controls pass.
            with tempfile.TemporaryDirectory(prefix='forge-repair-') as td:
                tmp = Path(td); candidate = tmp/'test_feature.py'; candidate.write_text(old+'\n\n'+code)
                oracle = tmp/'oracle'; shutil.copytree(repo,oracle,ignore=shutil.ignore_patterns('.git','__pycache__','.pytest_cache','.venv'))
                apply(oracle,pkg/'solution/solution.patch')
                base, _, _ = run(repo,candidate,evidence/'baseline',timeout)
                good, _, _ = run(oracle,candidate,evidence/'oracle',timeout)
                apply(oracle,patch)
                bad, _, _ = run(oracle,candidate,evidence/'mutant',timeout)
                node = 'test_feature.py::'+name
                gates = {'all_baseline_tests_fail':all_fail(base,new_expected),'all_oracle_tests_pass':classify(good,new_expected)=='survived','target_mutant_killed':classify(bad,new_expected)=='killed' and bad['phases'][node]['call']=='failed'}
                entry['gates'] = gates
                (evidence/'candidate_test.py').write_text(code)
                if all(gates.values()):
                    target.write_text(candidate.read_text()); expected = new_expected
                    write_json(pkg/'tests/fail_to_pass.json',expected)
                    entry['status'] = 'ACCEPTED_LOCAL'
                else: entry['status'] = 'REJECTED_ROLLED_BACK'
        item = next(t for t in updated['tasks'] if t['id']==ident)
        item['feature_tests'] = len(expected); item['files'] = check(pkg)
        changed = {k for k,v in item['files'].items() if v != fingerprints[ident][k]}
        if not changed <= {'tests/test_feature.py','tests/fail_to_pass.json'}: raise RuntimeError('unexpected package modification')
    updated.update(status='REPAIRED_DRAFTS_NOT_HARBOR_VALIDATED', harbor_validated=False)
    write_json(dest/'package_report.json',updated)
    after = analyze(repo,dest/'tasks',out/'revalidation',prior['max_mutants_per_task'],jobs,timeout,commit)
    # Compare the exact same mutant patch hashes rather than just aggregate scores.
    def mutants(r): return {(t['task'],m['patch_sha256']):m['status'] for t in r['tasks'] for m in t['mutants']}
    old_m,new_m=mutants(prior),mutants(after)
    same = old_m.keys()==new_m.keys()
    no_loss = same and all(new_m[k]=='killed' for k,v in old_m.items() if v=='killed')
    accepted = sum(a['status']=='ACCEPTED_LOCAL' for a in actions)
    if manifest(repo)!=source or any(check(packages/i)!=v for i,v in fingerprints.items()): raise RuntimeError('inputs changed')
    result = {'status':'LOCAL_REPAIR_EVIDENCE_ONLY' if same and no_loss and not after['invalid'] and all(t['control']=='survived' for t in after['tasks']) else 'REJECTED_REVALIDATION',
        'official_harbor':False,'inputs_unchanged':True,'same_mutant_set':same,'no_previous_kills_lost':no_loss,'accepted_repairs':accepted,'actions':actions,
        'feature_tests_before':sum(t['feature_tests'] for t in report['tasks']),'feature_tests_after':sum(t['feature_tests'] for t in updated['tasks']),
        'before':{k:prior[k] for k in ('killed','survived','invalid','generated','mutation_score')},'after':{k:after[k] for k in ('killed','survived','invalid','generated','mutation_score')},
        'limitations':['Authored repair rules for two known contract gaps, not general autonomous reasoning.','Unresolved mutants are retained in the denominator.','No official Harbor or regression rerun in repair stage.']}
    write_json(out/'repair_report.json',result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--archive',type=Path); g.add_argument('--repo',type=Path)
    p.add_argument('--packages',type=Path,required=True); p.add_argument('--previous',type=Path,required=True); p.add_argument('--out',type=Path,required=True); p.add_argument('--jobs',type=int,default=4); p.add_argument('--timeout',type=float,default=30); a=p.parse_args()
    def go(repo,commit): return repair(repo,a.packages.resolve(),a.previous.resolve(),a.out.resolve(),commit,a.jobs,a.timeout)
    if a.repo:
        if git(a.repo,'status','--porcelain','--untracked-files=all'): raise ValueError('dirty repository')
        result=go(a.repo.resolve(),git(a.repo,'rev-parse','HEAD'))
    else:
        with tempfile.TemporaryDirectory() as td:
            repo,commit=extract_archive(a.archive,Path(td)); result=go(repo,commit)
    print(json.dumps(result,indent=2)); return 0 if result['status']=='LOCAL_REPAIR_EVIDENCE_ONLY' else 2

if __name__=='__main__': raise SystemExit(main())
