import copy
import json
from pathlib import Path
import pytest
from forge import production as p


def baseline():
    return {'integrity':True,'regression':{'nodes':['a','b'],'outcomes':{'a':'passed','b':'skipped'},'phases':{'a':{'setup':'passed','call':'passed','teardown':'passed'},'b':{'setup':'skipped','teardown':'passed'}},'exit_code':0,'collection_errors':[]}}


def test_green(): assert p.baseline_green(baseline())

@pytest.mark.parametrize('change',[lambda r:r.update(integrity=False),lambda r:r['regression'].update(exit_code=1),lambda r:r['regression']['outcomes'].update(a='failed'),lambda r:r['regression']['phases']['a'].update(call='failed'),lambda r:r['regression']['nodes'].append('a'),lambda r:r['regression']['phases'].pop('a'),lambda r:r['regression'].update(collection_errors=['e'])])
def test_bad_baseline(change):
    r=baseline();change(r);assert not p.baseline_green(r)


def test_annotated_tag():
    assert p.remote_tag('8.5.1',lambda args:'a'*40+'\trefs/tags/8.5.1\n'+'b'*40+'\trefs/tags/8.5.1^{}')=='b'*40


def test_lightweight_tag():
    assert p.remote_tag('8.5.1',lambda args:'a'*40+'\trefs/tags/8.5.1')=='a'*40

@pytest.mark.parametrize('tag',['main','--help','8.5.1.dev','../x'])
def test_invalid_tag(tag):
    with pytest.raises(ValueError):p.remote_tag(tag,lambda args:pytest.fail('no git call'))


def test_missing_tag():
    with pytest.raises(ValueError):p.remote_tag('8.5.1',lambda args:'')


def test_prepare_fail_closed(tmp_path,monkeypatch):
    (tmp_path/'readiness.json').write_text('{"status":"READY_FOR_LIVE_SMOKE"}')
    monkeypatch.setattr(p,'diagnostics',lambda out:{'ready_for_prepare':False})
    monkeypatch.setattr(p,'checkout',lambda *a:pytest.fail('no checkout'))
    r=p.prepare(tmp_path,'8.5.1'); assert r['status']=='BLOCKED';assert json.loads((tmp_path/'readiness.json').read_text())==r


def test_smoke_schema():
    assert p.model_smoke(lambda *args:({'ok':True},{'model':'mock'}))['calls']==1
    with pytest.raises(ValueError):p.model_smoke(lambda *args:({'ok':1},{}))


def test_launch_requires_receipt(tmp_path,monkeypatch):
    (tmp_path/'readiness.json').write_text('{"status":"BLOCKED"}')
    monkeypatch.setattr(p,'model_smoke',lambda:pytest.fail('no API call'))
    with pytest.raises(ValueError):p.launch(tmp_path,tmp_path/'run',1,15,3)


def test_verify_rejects_modified_receipt_inputs(tmp_path,monkeypatch):
    repo=tmp_path/'click';repo.mkdir();d=tmp_path/'baseline';d.mkdir(); f=d/'result.json';f.write_text(json.dumps(baseline())); commit='a'*40; iid='sha256:'+'b'*64
    receipt={'status':'READY_FOR_LIVE_SMOKE','tag':'8.5.1','base_commit':commit,'source_manifest_sha256':p.digest({}),'sandbox_image_id':iid,'baseline_sha256':p.sha256(f)}
    (tmp_path/'readiness.json').write_text(json.dumps(receipt));monkeypatch.setattr(p,'remote_tag',lambda tag:commit);monkeypatch.setattr(p,'verify_checkout',lambda *a:None);monkeypatch.setattr(p,'image_id',lambda:iid);monkeypatch.setattr(p,'diagnostics',lambda out:{'ready_for_prepare':True})
    assert p.verify_ready(tmp_path)==(repo,commit,iid)
    f.write_text('{}')
    with pytest.raises(ValueError):p.verify_ready(tmp_path)
