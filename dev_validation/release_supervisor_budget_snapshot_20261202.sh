python3 -B - <<'PY'
import pathlib,hashlib,json,os,subprocess,fcntl,tempfile,time,stat
from types import SimpleNamespace as NS
R=pathlib.Path('/home/ubuntu/luk_autonomous_operational_v1');B=R/'research_cycle_dev';L=R/'supervisor.py';P=B/'loop_scheduler_dev_6dgtmmg8/supervisor.py'
old='2af7310919d0e41af5f4f5709e887376f5a26c47103d7d6c8c66fb7e1c5a57a2';new='d43a394452798e55a1c3ed345ad48b8b4da6709ba94d22099e9dd81ef5656be2'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(L)==old and sha(P)==new and not L.is_symlink() and not P.is_symlink()
h=json.loads((B/'loop_homologation_9826cad2/report.json').read_text());assert h['candidate']==new and h['operational']==old and list(h['tests'].values())==['PASS']*13
n={'__name__':'fixture'};exec(compile(P.read_bytes(),str(P),'exec'),n);save=n['save'];S=B/'loop_progress.json'
u=str(os.getuid());env=dict(os.environ,XDG_RUNTIME_DIR='/run/user/'+u,DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/'+u+'/bus')
svc='luk-autonomous-engine-v1.service';timer='luk-autonomous-engine-v1.timer'
def ctl(*a):
 return subprocess.check_output(['systemctl','--user',*a],env=env,text=True,timeout=5).strip()
def prop(k):return ctl('show',svc,'-p',k,'--value')
budget=sha(R/'budget.json')
def gate():
 n['gate']()
 assert ctl('is-active',timer)=='active' and prop('NoNewPrivileges')=='yes'
 assert 'argv[]=/usr/bin/python3 -B '+str(L)+' tick ;' in prop('ExecStart')
 assert not (R/'STOP').exists() and not any((R/'active').iterdir()) and not any((R/'inbox').iterdir())
 v=json.loads((R/'budget.json').read_text())['reserved'];assert type(v) is int and 0<=v<=12 and sha(R/'budget.json')==budget, 'BUDGET_CHANGED_OR_INVALID'
def atomic(p,data,mode):
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
  os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
 os.replace(f.name,p);fd=os.open(p.parent,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
def bounded(*a,**kw):
 kw['timeout']=min(22,kw.get('timeout',22));return subprocess.run(*a,**kw)
n['subprocess']=NS(run=bounded,TimeoutExpired=subprocess.TimeoutExpired)
D=pathlib.Path(tempfile.mkdtemp(prefix='loop_release_',dir=B));J=D/'journal.json'
def record(stage,**kw):save(J,dict(stage=stage,old=old,new=new,**kw));print(stage)
mode=stat.S_IMODE(L.stat().st_mode);orig=L.read_bytes();backup=D/'supervisor.backup.py'
def restore():
 assert sha(backup)==old and sha(L) in (old,new)
 atomic(L,backup.read_bytes(),mode);assert sha(L)==old
 if S.exists():S.unlink()
 record('ROLLED_BACK')
with (R/'lock').open('a') as lock:
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);gate()
 assert sha(L)==old and not S.exists() and not S.is_symlink()
 atomic(backup,orig,mode);atomic(D/'rollback_fixture',backup.read_bytes(),mode);assert sha(D/'rollback_fixture')==old
 record('PREPARED')
 try:
  res=n['local_dev_cycle']()
  save(D/'real_dev_results.json',res)
  assert res['research_cycle']['status'] in ('DONE','UNCHANGED') and res['repair_cycle']['status'] in ('REPAIRS_GENERATED','NO_NEW_SUPPORTED_REPAIR'),res
  gate();assert sha(L)==old
  atomic(L,P.read_bytes(),mode);assert sha(L)==new;gate()
  stamp=(R/'status.json').stat().st_mtime_ns
  record('INSTALLED_PENDING_TICK')
 except BaseException:
  restore();raise
try:
 ctl('start','--no-block',svc)
 end=time.monotonic()+18
 while time.monotonic()<end:
  time.sleep(1)
  p=R/'status.json'
  if p.stat().st_mtime_ns>stamp and prop('ActiveState')=='inactive' and prop('Result')=='success':
   d=json.loads(p.read_text())
   assert d['status']=='IDLE' and d['promotion_allowed'] is False
   assert all(d.get(k,{}).get('status') in ('DEFERRED','DONE','UNCHANGED','REPAIRS_GENERATED','NO_NEW_SUPPORTED_REPAIR') for k in ('research_cycle','repair_cycle'))
   gate();assert sha(L)==new
   record('VERIFIED',tick=d['status'],cycles={k:d[k]['status'] for k in ('research_cycle','repair_cycle')});break
 else:raise RuntimeError('TICK_NOT_VERIFIED')
except BaseException:
 with (R/'lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);assert not any((R/'active').iterdir());restore()
 raise
print(D)
PY
