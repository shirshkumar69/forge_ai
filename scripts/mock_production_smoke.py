"""Exercise actual Click discovery with explicitly synthetic provider responses; no code execution."""
import argparse
import difflib
import json
from pathlib import Path
import tempfile
from forge.intake import extract_archive
from forge.model_pipeline import run
from forge.model_factory import catalog
from forge.discovery import index


def main():
    p=argparse.ArgumentParser(); p.add_argument('--archive',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    with tempfile.TemporaryDirectory() as td:
        repo,commit=extract_archive(a.archive,Path(td)); path='src/click/globals.py'; old=(repo/path).read_text(); new=old.replace('def resolve_color_default(color: bool | None = None) -> bool | None:', 'def resolve_color_default(color: bool | None = None, *, fallback_color: bool | None = None) -> bool | None:'); idx=new.rfind('    return None'); new=new[:idx]+new[idx:].replace('    return None','    return fallback_color',1)
        diff=f'diff --git a/{path} b/{path}\n'+''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+path,tofile='b/'+path))
        c={'anchor':path+':resolve_color_default','family':'configuration','identifier':'fallback_color','title':'Explicit fallback color policy','behavior':'Use optional fallback only without an active context and preserve existing default; explicit color overrides fallback.'}
        responses={'feature_discovery':{'candidates':[c]},'architect':{'instruction':'Synthetic fixture: add keyword-only fallback_color to resolve_color_default; preserve existing behavior by default. Explicit colors and active context override fallback.'},'test_engineer':{'tests':'from click.globals import resolve_color_default\n\ndef test_fallback():\n    assert resolve_color_default(fallback_color=True) is True\n\ndef test_override():\n    assert resolve_color_default(False, fallback_color=True) is False\n\ndef test_default():\n    assert resolve_color_default(fallback_color=None) is None\n'},'developer':{'patch':diff},'reviewer':{'findings':['Synthetic fixture, no live model or execution.']},'independent_acceptance_review':{'accept':True,'reason':'Synthetic acceptance for orchestration test only.'}}
        def mock(role,directive,data): return responses[role],{'model':'TEST_DOUBLE_NOT_LIVE','role':role}
        report=run(repo,a.out.resolve(),commit,call=mock,target=1,mode='MOCK_PROVIDER_NO_EXECUTION')
        cat=catalog(index(repo)); print(json.dumps({'catalog_modules':len(cat),'catalog_anchors':sum(map(len,cat.values())),'report':report},indent=2))
        if report['reviewed_count'] != 1: raise SystemExit(2)
if __name__=='__main__': main()
