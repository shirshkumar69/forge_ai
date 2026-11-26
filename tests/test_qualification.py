import copy
import json
from pathlib import Path
import pytest
from forge import qualification as q

ID='a'*16
COMMIT='b'*40
SNAP={'base_commit':COMMIT,'target':1,'model':'test-model','tasks':[{'id':ID,'files':{'instruction.md':'c'*64}}]}

def review():
    return {'snapshot':copy.deepcopy(SNAP),'reviewer':'Example reviewer (synthetic)','reviewed_upstream_commit':COMMIT,'reviewed_upstream_url':'https://github.com/pallets/click/tree/'+COMMIT,'tasks':[{'id':ID,'novel_feature_confirmed':True,'requirements_and_tests_aligned':True,'safe_for_disposable_harbor':True,'notes':'Synthetic review evidence for unit test only.'}]}

def test_approved(): assert q.approved(SNAP,review())

@pytest.mark.parametrize('change',[lambda x:x.update(reviewer=''),lambda x:x.update(reviewed_upstream_commit='main'),lambda x:x.update(reviewed_upstream_url='https://example.com'),lambda x:x['tasks'][0].update(notes=''),lambda x:x['tasks'][0].update(novel_feature_confirmed=1),lambda x:x['tasks'][0].update(safe_for_disposable_harbor=False),lambda x:x['tasks'].append(x['tasks'][0]),lambda x:x['snapshot']['tasks'][0]['files'].update({'instruction.md':'changed'})])
def test_review_rejects(change):
    r=review();change(r)
    with pytest.raises(ValueError):q.approved(SNAP,r)

def test_review_blank_default(tmp_path,monkeypatch):
    monkeypatch.setattr(q,'receipt',lambda *a:SNAP)
    f=tmp_path/'review.json'; r=q.review_template(tmp_path/'work',tmp_path/'run',1,f)
    assert not r['tasks'][0]['novel_feature_confirmed']
    with pytest.raises(ValueError):q.approved(SNAP,r)
    with pytest.raises(ValueError):q.review_template(tmp_path/'work',tmp_path/'run',1,f)

def test_disposable_ack_required(tmp_path,monkeypatch):
    monkeypatch.setattr(q,'receipt',lambda *a:pytest.fail('should not proceed'))
    with pytest.raises(ValueError):q.execute(tmp_path,tmp_path,1,tmp_path/'r.json',tmp_path/'harbor')

def test_preparation_block(tmp_path):
    (tmp_path/'readiness.json').write_text('{"status":"BLOCKED"}')
    with pytest.raises(ValueError):q.receipt(tmp_path,tmp_path,1)

def test_symlink_rejection(tmp_path):
    (tmp_path/'link').symlink_to(tmp_path/'missing')
    with pytest.raises(ValueError):q.safe_tree(tmp_path)

def test_execute_binding_and_credentials(tmp_path,monkeypatch):
    monkeypatch.setattr(q,'receipt',lambda *a:SNAP)
    monkeypatch.setenv('FORGE_API_KEY','synthetic-test-key')
    r=tmp_path/'review.json'; q.write_json(r,review()); h=tmp_path/'harbor'
    def fake_run(pkg,out):
        import os
        assert 'FORGE_API_KEY' not in os.environ
        out.mkdir(); result={'matrix_passed':0};q.write_json(out/'validation_report.json',result);return result
    monkeypatch.setattr(q.v,'run',fake_run)
    assert q.execute(tmp_path,tmp_path,1,r,h,True)['matrix_passed']==0
    import os
    assert os.environ['FORGE_API_KEY']=='synthetic-test-key'
    assert q.load(h/'qualification_binding.json')['review_sha256']==q.sha256(r)
    with pytest.raises(ValueError):q.audit(tmp_path,tmp_path,1,r,h)

def test_run_receipt_tamper(tmp_path,monkeypatch):
    monkeypatch.setattr(q.p,'verify_ready',lambda x:(tmp_path,COMMIT,'image'))
    q.write_json(tmp_path/'readiness.json',{})
    r={'target':1,'base_commit':COMMIT,'sandbox_image_id':'image','readiness_sha256':q.sha256(tmp_path/'readiness.json')}
    for name in ('provider_smoke','production_report','model_audit','model_factory_report'):
        q.write_json(tmp_path/(name+'.json'),{});r[name+'_sha256']=q.sha256(tmp_path/(name+'.json'))
    q.write_json(tmp_path/'workstation_launch.json',r); q.write_json(tmp_path/'production_report.json',{'tampered':True})
    with pytest.raises(ValueError,match='Run receipt mismatch'):q.receipt(tmp_path,tmp_path,1)

def test_audit_synthetic_matrix_and_tamper(tmp_path,monkeypatch):
    monkeypatch.setattr(q,'receipt',lambda *a:SNAP)
    work=tmp_path/'work'; (work/'baseline').mkdir(parents=True); run=tmp_path/'run';run.mkdir(); h=tmp_path/'harbor';h.mkdir()
    reg={'nodes':['test_a.py::test_a'],'outcomes':{'test_a.py::test_a':'passed'},'phases':{'test_a.py::test_a':{'setup':'passed','call':'passed','teardown':'passed'}},'exit_code':0,'collection_errors':[]}
    q.write_json(work/'baseline/result.json',{'regression':reg})
    r=tmp_path/'review.json';q.write_json(r,review()); item={'id':ID,'status':'MATRIX_PASS','package_unchanged':True,'package_sha256':SNAP['tasks'][0]['files'],'runs':{}}
    pkg=run/'packages/tasks'/ID; (pkg/'tests').mkdir(parents=True)
    for name in ('regression_nodes','pass_to_pass'):q.write_json(pkg/'tests'/f'{name}.json',reg['nodes'])
    fn='test_feature.py::test_new';q.write_json(pkg/'tests/fail_to_pass.json',[fn])
    for agent,rv,state in [('nop',0.0,'failed'),('oracle',1.0,'passed')]:
        root=h/ID/agent; trial=root/'trial'; verifier=trial/'verifier';verifier.mkdir(parents=True)
        q.write_json(trial/'result.json',{'trial_name':'synthetic','task_name':ID,'agent_info':{'name':agent},'finished_at':'synthetic','exception_info':None,'verifier_result':{'rewards':{'reward':rv}}})
        q.write_json(verifier/'verdict.json',{'reward':rv,'reason':'feature fraction'});q.write_json(verifier/'regression.json',reg)
        q.write_json(verifier/'feature.json',{'nodes':[fn],'outcomes':{fn:state},'phases':{fn:{'setup':'passed','call':state,'teardown':'passed'}},'exit_code':1 if agent=='nop' else 0,'collection_errors':[]})
        result=q.v.inspect_trial(root,pkg,agent);assert result['status']=='PASS';item['runs'][agent]={**result,'execution':{'exit_code':0}}
    q.write_json(h/'validation_report.json',{'preflight':{'ready':True},'official_runs':2,'matrix_passed':1,'tasks':[item]});q.write_json(h/'qualification_binding.json',{'snapshot':SNAP,'review_sha256':q.sha256(r),'validation_sha256':q.sha256(h/'validation_report.json')})
    result=q.audit(work,run,1,r,h);assert result['status']=='SMOKE_EVIDENCE_CHECKS_PASSED' and not result['submission_ready']
    path=h/ID/'oracle/trial/verifier/feature.json';data=q.load(path);data['phases'][fn]['teardown']='failed';q.write_json(path,data)
    with pytest.raises(ValueError):q.audit(work,run,1,r,h)
