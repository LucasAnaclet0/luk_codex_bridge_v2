python3 -B - <<'PY'
import ast,hashlib,json,pathlib,tempfile,subprocess,os
from unittest.mock import Mock
from types import SimpleNamespace as NS
R=pathlib.Path('/home/ubuntu/luk_autonomous_operational_v1');B=R/'research_cycle_dev'
P=B/'loop_scheduler_dev_6dgtmmg8'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(P/'supervisor.py')=='d43a394452798e55a1c3ed345ad48b8b4da6709ba94d22099e9dd81ef5656be2'
assert sha(R/'supervisor.py')=='2af7310919d0e41af5f4f5709e887376f5a26c47103d7d6c8c66fb7e1c5a57a2'
s=(P/'supervisor.py').read_text()
def funcs(s):return {n.name:ast.dump(n) for n in ast.parse(s).body if isinstance(n,ast.FunctionDef)}
a=funcs((R/'supervisor.py').read_text());b=funcs(s)
assert all(a[k]==b[k] for k in ('gate','check','save','install'))
results={}
for k in range(13):
 try:
  with tempfile.TemporaryDirectory() as t:
   r=pathlib.Path(t)
   for x in ('research_cycle_dev','active','inbox','done'):(r/x).mkdir()
   p=r/'research_cycle_dev/loop_progress.json'
   n={'__name__':'fixture'};exec(s,n)
   clock=Mock(return_value=1000);a=Mock(return_value={'status':'UNCHANGED'});b=Mock(return_value={'status':'NO_NEW_SUPPORTED_REPAIR'})
   rf=n['research_task'];bf=n['repair_task']
   n.update(R=r,gate=Mock(),research_task=a,repair_task=b,inputs=lambda _: 'a',time=NS(time=clock))
   f=n['local_dev_cycle']
   def data():return json.loads(p.read_text())['tasks']['research']
   if k==0:f();f();a.assert_called_once();b.assert_called_once()
   if k==1:f();clock.return_value=1120;f();assert data()['until']==1360
   if k==2:f();n['inputs']=lambda _: 'b';f();assert data()['runs']==1 and a.call_count==2
   if k==3:
    f();d=json.loads(p.read_text());d['tasks']['research']['status']='RUNNING';p.write_text(json.dumps(d));f();assert data()['status']=='INTERRUPTED';clock.return_value=1120;f();assert a.call_count==2
   if k==4:a.side_effect=RuntimeError();f();b.assert_called_once();assert data()['status']=='BLOCKED'
   if k==5:
    def stop():(r/'STOP').touch();return {'status':'DONE'}
    a.side_effect=stop;f();b.assert_not_called()
   if k==6:
    p.write_text('{}')
    try:f()
    except ValueError:pass
    else:raise AssertionError()
    a.assert_not_called()
   if k==7:
    (r/'active/pending').touch();n['tick']();a.assert_called_once();assert json.loads((r/'status.json').read_text())['status']=='RECOVERY_REQUIRED'
   if k==8:
    n['gate'].side_effect=ValueError()
    try:n['tick']()
    except ValueError:pass
    else:raise AssertionError()
    a.assert_not_called()
   if k in (9,10,11,12):
    good={'status':'REPAIRS_GENERATED','deployment_authorized':False,'real_trading_authorized':False}
    resp=[{'status':'DONE'},good,dict(good,deployment_authorized=True),{}][k-9]
    m=Mock(return_value=NS(returncode=0,stdout=json.dumps(resp)));n.update(check=Mock(),subprocess=NS(run=m,TimeoutExpired=subprocess.TimeoutExpired))
    out=(rf if k in (9,12) else bf)();assert out['status']==('BLOCKED' if k>=11 else resp['status'])
    m.assert_called_once();assert m.call_args.kwargs['env'].keys()=={'PATH','HOME','LANG'}
  results[str(k)]='PASS'
 except Exception as e:results[str(k)]=type(e).__name__
env=dict(os.environ,XDG_RUNTIME_DIR='/run/user/'+str(os.getuid()),DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/'+str(os.getuid())+'/bus')
q=subprocess.run(['systemctl','--user','show','luk-autonomous-engine-v1.timer','luk-autonomous-engine-v1.service','-p','Id','-p','ActiveState','-p','TimeoutStartUSec','-p','NoNewPrivileges'],env=env,capture_output=True,text=True,timeout=10)
report=dict(candidate=sha(P/'supervisor.py'),tests=results,unit=q.stdout,unit_rc=q.returncode,operational=sha(R/'supervisor.py'),deployment=False)
d=pathlib.Path(tempfile.mkdtemp(prefix='loop_homologation_',dir=B));(d/'report.json').write_text(json.dumps(report,sort_keys=True));print(d,report)
assert all(v=='PASS' for v in results.values()) and q.returncode==0
PY
