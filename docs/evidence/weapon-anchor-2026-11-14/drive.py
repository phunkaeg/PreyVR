import json, os, sys, time, uuid
from pathlib import Path
ROOT=max(Path(__file__).parent.glob('run-*/run.json'),key=lambda p:p.stat().st_mtime).parent
def command(text, timeout=8):
    folder=ROOT/'log';cmd=folder/'commands.txt';res=folder/'results.txt';token=uuid.uuid4().hex
    if cmd.exists() and cmd.stat().st_size:raise RuntimeError('native channel busy')
    tmp=folder/(token+'.tmp');tmp.write_text(text+'\nregression.state '+token+'\n',encoding='ascii')
    replace_until=time.monotonic()+1.5
    while True:
        try:
            os.replace(tmp,cmd);break
        except PermissionError:
            if time.monotonic()>=replace_until:raise
            time.sleep(.025)
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        try:response=res.read_text(encoding='utf-8-sig')
        except (OSError,UnicodeError):time.sleep(.05);continue
        for row in response.splitlines():
            if not row.startswith('{'):continue
            try:p=json.loads(row)
            except ValueError:continue
            if p.get('request')==token:
                with (ROOT/'commands.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps({'command':text,'response':response,'probe':p})+'\n')
                return p,response
        time.sleep(.05)
    raise TimeoutError(text)
def state():
    for _ in range(25):
        try:return json.loads((ROOT/'xrsim/state.json').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):time.sleep(.01)
    raise RuntimeError('state file remained unavailable')
def sim(*lines):
    before=state();tmp=ROOT/'xrsim/batch.tmp';tmp.write_text('\n'.join(lines)+'\n',encoding='ascii');os.replace(tmp,ROOT/'xrsim/command.txt')
    until=time.monotonic()+6
    while time.monotonic()<until:
        s=state()
        if s['cmdSeq']>=before['cmdSeq']+len(lines):
            if s['lastCmdError'] or s['lastCmd']!=lines[-1]:raise RuntimeError('sim command refused or crossed writer')
            return s
        time.sleep(.05)
    raise TimeoutError('sim')
if __name__=='__main__':
    if sys.argv[1]=='prepare':
        print(command('vr.enable')[1].splitlines()[0],flush=True)
        until=time.monotonic()+60
        while time.monotonic()<until:
            if (ROOT/'xrsim/state.json').exists() and state().get('sessionState')=='FOCUSED':break
            time.sleep(.5)
        sim('pace free 72','input clear','head pose 0 1.65 0 0 0 0','hand l grip pose -0.2 1.35 -0.35 0 0 0','hand l aim pose -0.2 1.35 -0.35 0 0 0','hand r grip pose 0.2 1.35 -0.35 0 0 0','hand r aim pose 0.2 1.35 -0.35 0 0 0')
        print(command('regression.observe 1')[1].splitlines()[0],flush=True)
        p,_=command('vr.status');print(json.dumps(p),flush=True);sim('shot boot')
    elif sys.argv[1]=='sim':print(json.dumps(sim(*sys.argv[2:])))
    else:print(command(' '.join(sys.argv[1:]))[1],flush=True)
