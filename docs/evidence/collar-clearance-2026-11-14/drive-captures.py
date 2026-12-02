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

    until=time.monotonic()+(110 if '--boot' in sys.argv else 8)
    next_accept=0;accepts=0;next_close=0
    while time.monotonic()<until:
        p,_=command('')
        if p['menu']['known'] and p['menu']['gameplay'] and p['pose']['valid']:break
        if p['menu']['known'] and p['menu']['mask']==1 and p['pose']['valid'] and time.monotonic()>=next_close:
            print('PAUSE',p['outcomes']['pause'],flush=True); next_close=time.monotonic()+3
            if p['outcomes']['pause']['content'].lower() in ('resume','resume game','resumegame','continue','returntogame'):command('menu 4')
            elif not p['outcomes']['pause']['valid']:sim('btn a press 150')
            else:sim('btn menu press 150')
        if '--boot' in sys.argv and p['menu']['known'] and p['menu']['mask']==2 and not p['pose']['valid'] and time.monotonic()>=next_accept and accepts<4:
            sim('btn a press 150');accepts+=1;next_accept=time.monotonic()+3
            print('LAUNCHER_ACCEPT',accepts,flush=True)
        time.sleep(.2)
    else:raise RuntimeError('No gameplay')
    from drive import state
    def ready():
        until=time.monotonic()+35
        while time.monotonic()<until:
            p,reply=command('body.pose')
            if p['menu']['known'] and p['menu']['gameplay'] and p['pose']['valid'] and p['outcomes']['weapon']['valid'] and 'weight=1.000' in reply:
                return
            if p['menu']['known'] and p['menu']['mask']==1 and not p['outcomes']['pause']['valid']:
                sim('btn a press 150')
            time.sleep(.5)
        raise RuntimeError('No settled body solver and valid weapon draw in gameplay')
    def shot(tag):
        ready()
        before,report=command('body.report\nbody.pose\narm.report\nnear.fov')
        stamp=state()['frame']; sim('shot '+tag)
        until=time.monotonic()+12
        while time.monotonic()<until:
            marker=ROOT/'xrsim'/'capture'/(tag+'.json')
            if marker.exists():
                result=json.loads(marker.read_text(encoding='utf-8'))
                if result.get('frameIndex',0)>stamp:
                    break
            time.sleep(.1)
        else:
            raise RuntimeError('No new capture '+tag)
        after,_=command('')
        if not (after['menu']['gameplay'] and after['outcomes']['weapon']['valid'] and before['pose']['player']==after['pose']['player'] and before['pose']['weapon']==after['pose']['weapon'] and any(layer['type']=='projection' and layer['viewCount']==2 for layer in result['layers'])):
            raise RuntimeError('Capture lacked owned weapon or two projection views: '+str(result))
        (ROOT/(tag+'.json')).write_text(json.dumps({'before':before,'after':after,'report':report.splitlines()[:-1],'capture':result},indent=2),encoding='utf-8')
        print(tag,'camera',before['pose']['camera'],'head',before['tracking']['head'],'stance and body',report.splitlines()[0:2],flush=True)

    prior,_=command('')
    command('body.room 0\nbody.yaw 0\nbody.pose 1')
    try:
        ready()
        command('body.clearance 0')
        time.sleep(.7)
        shot('neutral-before')
        command('body.clearance 1')
        time.sleep(.7)
        shot('neutral-after')
        # Native manual crouch in this Lobby save, then standing at the same XY.
        if 'stance=1' in command('body.report')[1].splitlines()[0]:
            sim('btn b press 150')
            time.sleep(2)
        shot('neutral-standing')
        sim('hand r grip pose 0.23 1.40 -0.60 0 30 0','hand r aim pose 0.23 1.40 -0.60 0 30 0','hand l grip pose -0.23 1.40 -0.58 0 30 0','hand l aim pose -0.23 1.40 -0.58 0 30 0')
        time.sleep(1)
        command('body.clearance 0')
        time.sleep(.7)
        shot('hands-forward-before')
        command('body.clearance 1')
        time.sleep(.7)
        shot('hands-forward-after')
        sim('head pose 0 1.65 0 0 -45 0')
        time.sleep(1)
        shot('looking-down')
        sim('head pose 0 1.65 0 0 0 0')
        command('aim.twohand 1')
        until=time.monotonic()+12
        while time.monotonic()<until:
            p,_=command('')
            if p['twoHand']['target'] is not None:
                break
            time.sleep(.1)
        else:
            raise RuntimeError('No GLOO foregrip')
        target=' '.join(str(value) for value in p['twoHand']['target'])
        sim('hand l grip pos '+target,'hand l aim pos '+target)
        sim('grip l 1')
        time.sleep(1)
        p,_=command('')
        if not (p['twoHand']['held'] and p['twoHand']['blend']>=.95):
            raise RuntimeError('GLOO foregrip did not attach')
        shot('two-hand-attached')
        sim('grip l 0')
        if prior['settings']['toggle']:
            time.sleep(.2);sim('grip l 1');time.sleep(.2);sim('grip l 0')
        time.sleep(.7)
        p,_=command('')
        if p['twoHand']['held']:
            raise RuntimeError('GLOO foregrip did not release')
        shot('two-hand-released')
    finally:
        sim('input clear')
        command('aim.twohand '+str(prior['settings']['twoHand']))
        command('body.clearance 1')
        command('body.room '+str(prior['settings']['bodyRoom'])+'\nbody.yaw '+str(prior['settings']['bodyYaw']))
finally:
    try:command('regression.observe 0');command('vr.disable')
    finally:
        record({'cleanup':script.exports_sync.dispose()});script.unload();client.detach()
        print('FILTER_REMOVED',flush=True)
