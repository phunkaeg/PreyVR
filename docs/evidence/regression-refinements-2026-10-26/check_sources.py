"""Read-only fleet snapshot and offline controls. Never launches/attaches games.

Run with verified Python 3.12 from PreyVR; --out must be a new JSON file.
Only Git identity commands and saved-file decoding run here.
"""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('prey_regression',ROOT/'tools/regression/runner.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)

PROJECTS={
    'PreyVR':(ROOT,['tools/regression/runner.py','tools/regression/bridge.ps1','tests/RegressionRunnerTests.py','tests/RegressionBridge.Tests.ps1']),
    'Swat4VR':(Path('D:/Dev Debug/Swat4-VR'),['tools/scenario_runner.py','src/diag/scenario.cpp','src/diag/frame_capture.cpp','scenarios/README.md']),
    'Sims4VR':(Path('D:/Dev Debug/Sims4VR'),['tools/freecam/playtest.py','harness/s4vr/playtest.py','harness/PLAYTEST.md','experiments/playtest_workflow_20261026/REPORT.md']),
    'SSR-VR':(Path('D:/Dev Debug/SSR-VR'),['SSRVRHarness/Playtests/run_playtest.py','SSRVRHarness/Playtests/pistol_reload_fire.json',
         'SSRVRHarness/Playtests/inventory_pointer.json','SSRVRHarness/Source/SSRVRHarness/SSRRoomPlaytestObserver.cpp','evidence/scripted-playtest-delivery.json']),
    'FarCry2-in-house':(Path('D:/Dev Debug/FarCry2-vr'),['scripts/Run-Sequence.ps1','scripts/Invoke-WeaponObservation.ps1']),
    'FarCry2-contribution':(Path('D:/Dev Debug/Other VR Mods/FarCry2VR'),['mod/src/common/scenario.h','mod/src/scenario_runner.cpp',
         'mod/src/common/scenario_capture.h','mod/tests/verify_scenario_run.py','receipts/20261026-scenario-runner-1.json'])}

def git(root,*arguments):
    return subprocess.run(['git','-C',str(root),*arguments],check=True,capture_output=True,text=True,timeout=15).stdout.strip()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True);args=parser.parse_args()
    if args.out.exists():raise FileExistsError('Keep the previous snapshot; select a new output file')
    result=dict(schema=1,environment='source_and_saved_files',createdUtc=datetime.now(timezone.utc).isoformat(),
                gameRuns=0,xrSessions=0,siblingsModified=False,projects={},controls={},retainedImages=[])
    for name,(root,files) in PROJECTS.items():
        result['projects'][name]=dict(root=str(root),head=git(root,'rev-parse','HEAD'),branch=git(root,'branch','--show-current'),
            selectedStatus=git(root,'status','--short','--',*files),
            files=[dict(path=f,sha256=runner.digest(root/f)) for f in files])
    # Execute only the old pure validator function, not the old runner/adapter.
    source=git(ROOT,'show','a4363a451149b1ef15f27c78a4a99ce3af42031a:tools/regression/runner.py')
    function=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='png_size')
    namespace=dict(Path=Path,struct=struct,zlib=zlib,require=runner.require)
    exec(compile(ast.Module(body=[function],type_ignores=[]),'<old pure png_size>','exec'),namespace)
    def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    with tempfile.TemporaryDirectory(prefix='preyvr-png-control-') as temporary:
        shell=Path(temporary)/'no-pixels.png'
        shell.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',4,4,8,6,0,0,0))+chunk(b'IEND',b''))
        result['controls']['formerValidatorAcceptedHeaderOnly']=namespace['png_size'](shell)==(4,4)
        try:runner.png_info(shell)
        except runner.Failure:result['controls']['newValidatorRejectsHeaderOnly']=True
        else:raise AssertionError('Image without pixels passed')
    try:
        from PIL import Image
    except ImportError:Image=None
    result['independentDecoder']='Pillow' if Image else 'unavailable; independently encoded row-filter fixtures covered by unit suite'
    for suffix in ('left','right','sbs'):
        path=ROOT/f'docs/evidence/inventory-stereo-live-2026-09-13/inventory_reopened_stable_{suffix}.png'
        info=runner.png_info(path);entry=dict(path=str(path.relative_to(ROOT)),sha256=runner.digest(path),**info)
        if Image:
            with Image.open(path) as image:
                image.load();assert image.mode in ('RGB','RGBA')
                assert hashlib.sha256(image.tobytes()).hexdigest()==info['pixelSha256']
                entry['independentPixelHashMatched']=True
        result['retainedImages'].append(entry)
    # Re-read the saved mock receipts/images without replaying the UE application.
    ssr=PROJECTS['SSR-VR'][0];delivery=json.loads((ssr/'evidence/scripted-playtest-delivery.json').read_text())
    rows=[]
    for flow in delivery['flows']:
        path=ssr/flow['receipt'];assert runner.digest(path)==flow['sha256']
        report=json.loads(path.read_text(encoding='utf-8'))
        images=[]
        for cap in report['captures']:
            for image in cap['files'].values():
                file=path.parent/image['path'];assert runner.digest(file)==image['sha256']
                images.append(dict(file=str(file.relative_to(ssr)),sha256=image['sha256']))
        rows.append(dict(id=flow['id'],checkpointCount=len(report['captures']),images=images))
    result['ssrRetainedReceiptHashReadback']=dict(environment=delivery['environment'],flows=rows,
                                               note='Saved-file hash verification only; no new runtime/headset acceptance.')
    for field in ('formerValidatorAcceptedHeaderOnly','newValidatorRejectsHeaderOnly'):assert result['controls'][field]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf-8') as out:json.dump(result,out,indent=2);out.write('\n')
    print(json.dumps(dict(out=str(args.out),projects=len(result['projects']),controls=result['controls'],
                         retainedImages=len(result['retainedImages']),ssrCheckpoints=sum(r['checkpointCount'] for r in rows),
                         ssrHashedPngs=sum(len(r['images']) for r in rows))))

if __name__=='__main__':main()
