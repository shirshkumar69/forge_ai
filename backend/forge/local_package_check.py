"""Run trusted offline package verifiers on clean archive copies (not Harbor)."""
from pathlib import Path
import argparse,json,subprocess,tempfile,sys
from concurrent.futures import ThreadPoolExecutor
from .intake import extract_archive

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive',type=Path,required=True); p.add_argument('--packages',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args(); pkgs=a.packages.resolve(); out=a.out.resolve(); out.mkdir(exist_ok=False,parents=True)
    def run(item):
        package,mode=item; output=out/package.name/mode
        with tempfile.TemporaryDirectory() as td:
            repo,_=extract_archive(a.archive,Path(td))
            if mode=='oracle': subprocess.run(['git','apply',str(package/'solution/solution.patch')],cwd=repo,check=True)
            proc=subprocess.run([sys.executable,str(package/'tests/verifier.py'),'--repo',str(repo),'--tests',str(package/'tests'),'--out',str(output)],check=False)
            verdict=json.loads((output/'verdict.json').read_text()); feature=json.loads((output/'feature.json').read_text()); reg=json.loads((output/'regression.json').read_text())
            return {'task':package.name,'mode':mode,'local_reward':verdict['reward'],'reason':verdict['reason'],'feature_passed':sum(v=='passed' for v in feature['outcomes'].values()),'feature_failed':sum(v=='failed' for v in feature['outcomes'].values()),'regression_failed':sum(v=='failed' for v in reg['outcomes'].values()),'exit_code':proc.returncode,'official_harbor':False}
    with ThreadPoolExecutor(max_workers=3) as pool: results=list(pool.map(run,[(p,m) for p in sorted(pkgs.iterdir()) for m in ('nop','oracle')]))
    (out/'report.json').write_text(json.dumps(results,indent=2)+'\n'); print(json.dumps(results,indent=2))
if __name__=='__main__': main()
