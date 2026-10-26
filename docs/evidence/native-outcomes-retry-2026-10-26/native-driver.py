import frida, json, subprocess, sys, time
from pathlib import Path
from drive import ROOT, command, sim
folder=Path(__file__).parent;repo=folder.resolve().parents[1]
pid=json.loads((ROOT/'run.json').read_text(encoding='utf-8-sig'))['pid']
client=frida.attach(pid);script=client.create_script((folder/'input-filter.js').read_text().replace('20788',str(pid)))
script.on('message',lambda message,data:print('FRIDA',json.dumps(message),flush=True));script.load()
summary=[]
def record(value):
    with (folder/'persistent-filter.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(value)+'\n')
try:
    until=time.monotonic()+30
    while time.monotonic()<until:
        if script.exports_sync.install()['ready']:break
        time.sleep(.25)
    else:raise RuntimeError('Input receiver did not initialize')
    record({'begin':script.exports_sync.stats(),'frida':frida.__version__});print('FILTER_ACTIVE',flush=True)
    (ROOT/'xrsim/command.txt').write_text('',encoding='ascii')
    command('input.force 0')
    command('vr.enable')
    until=time.monotonic()+25
    while time.monotonic()<until:
        p,reply=command('vr.status')
        if 'vr=active' in reply:break
        time.sleep(.3)
    else:raise RuntimeError('VR did not become active')
    sim('input clear','head pose 0 1.65 0 0 0 0','hand l grip pose -0.2 1.35 -0.35 0 0 0','hand l aim pose -0.2 1.35 -0.35 0 0 0','hand r grip pose 0.2 1.35 -0.35 0 0 0','hand r aim pose 0.2 1.35 -0.35 0 0 0')
    command('regression.observe 1')
    p,_=command('')
    if p['menu']['mask']==1:sim('btn menu press 150')
    until=time.monotonic()+(110 if '--boot' in sys.argv else 8)
    next_accept=0;accepts=0;next_close=0
    while time.monotonic()<until:
        p,_=command('')
        if p['menu']['known'] and p['menu']['gameplay'] and p['pose']['valid']:break
        if p['menu']['known'] and p['menu']['mask']==1 and p['pose']['valid'] and time.monotonic()>=next_close:
            sim('btn menu press 150');next_close=time.monotonic()+2
        if '--boot' in sys.argv and p['menu']['known'] and p['menu']['mask']==2 and not p['pose']['valid'] and time.monotonic()>=next_accept and accepts<4:
            sim('btn a press 150');accepts+=1;next_accept=time.monotonic()+3
            print('LAUNCHER_ACCEPT',accepts,flush=True)
        time.sleep(.2)
    else:raise RuntimeError('No gameplay')
    for case in ['menu','inventory','two_hand']:
        command('aim.twohand');dest=folder/('verified-'+case)
        args=['C:/Users/meise/AppData/Local/Programs/Python/Python312/python.exe','-E','-B',str(repo/'tools/regression/runner.py'),'--execute','--run-dir',str(ROOT/'log'),'--state-dir',str(ROOT/'xrsim'),'--dll',str(repo/'build/regression-runner-20261026/Release/PreyVR.dll'),'--fixture',str(repo/'tools/regression/default-fixture.json'),'--out',str(dest),'--sim-root','D:/Dev Debug/xr-sim','--powershell','C:/Program Files/PowerShell/7/pwsh.exe','--scenarios',case,'--budget-seconds','65']
        print('START',case,flush=True)
        with (folder/('verified-'+case+'.log')).open('w',encoding='utf8') as log:result=subprocess.run(args,cwd=repo,stdout=log,stderr=subprocess.STDOUT)
        r=json.loads((dest/'report.json').read_text());row={'case':case,'exit':result.returncode,'verdict':r['verdict'],'error':r.get('error'),'cleanup':r['cleanup'],'seconds':r['executionSeconds'],'twoHandStatus':command('aim.twohand')[1].splitlines()[0],'filter':script.exports_sync.stats()}
        summary.append(row);record(row);print(json.dumps(row),flush=True)
        (folder/'verified-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
finally:
    try:command('regression.observe 0');command('vr.disable')
    finally:
        record({'cleanup':script.exports_sync.dispose()});script.unload();client.detach()
        print('FILTER_REMOVED',flush=True)
