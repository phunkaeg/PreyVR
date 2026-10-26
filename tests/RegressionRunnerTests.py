"""Offline runner tests. Fake native/runtime boundaries; no Prey/XR launch."""
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('regression_runner',ROOT/'tools/regression/runner.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)

def chunk(kind,data):return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)

def png(path,w,h,color):
    raw=b''.join(b'\0'+bytes(color)*w for _ in range(h))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b''))

class Clock:
    def __init__(self):self.now=0
    def time(self):return self.now
    def sleep(self,n):self.now+=n

class FakeBackend:
    environment='harness'
    def __init__(self,f,clock):
        self.f=f;self.clock=clock;self.calls=[];self.frame=1;self.seq=0;self.actions=0;self.mask=0;self.inventory=0
        self.head=f['head'][:];self.left=f['left'][:];self.right=f['right'][:];self.left_grip=self.right_grip=False
        self.near=False;self.held=False;self.target=[.1,1.35,-.55];self.camera=[0,0,0]
        self.settings=dict(twoHand=1,toggle=False,flight=0,grab=0,reach=10,strength=100,limit=150,inventory=False,observation=False,bodyYaw=1,bodyRoom=1)
        self.menu_index=0;self.page='INVENTORY'
        self.grab=dict(owns=False,fault=False,ownerError=0,captures=0,pushes=0,submitted=0,releaseSerial=0,cancelled=0,refused=0)
        self.state=dict(pid=123,runtime='xr-sim',graphics='D3D11',sessionRunning=True,sessionState='FOCUSED',frame=1,captureSeq=0,
                        ipdMm=63,fovDeg=dict(l=-54,r=44,u=55,d=-55),recommendedViews=[dict(width=4,height=4)])
        self.identity=dict(ownerPid=123,ownerStart='456',gameHash=r.TARGET,loadedDllHash='a'*64,module='fake.dll')
        self.fault='';self.last_command='';self.restore_fail=False
    def tick(self):
        self.clock.now+=.02
        if self.fault!='stalled':self.frame+=10
        self.state['frame']=self.frame
        if self.grab['owns']:self.grab['submitted']+=1
    def probe(self):
        if self.fault!='probe-stalled':self.seq+=1
        if self.mask==16 and self.settings['inventory']:self.inventory+=5
        return dict(schema=1,result=0,request='test',pid=999 if self.fault=='wrong-pid' else 123,sample=self.seq,reference=2,module='fake.dll',
            menu=dict(known=True,mask=self.mask,epoch=1,samples=self.seq,inventory=self.mask==16,gameplay=self.mask==0,options=False,navigationEnabled=True,actions=self.actions),
            tracking=dict(valid=True,sequence=self.seq,epoch=1,displayTimeNs=self.frame*1000000,head=self.head[:],rotation=[0,0,0,1],left=self.left[:],right=self.right[:],leftGrip=self.left_grip,rightGrip=self.right_grip),
            pose=dict(valid=True,player=10,weapon=20,camera=self.camera[:],yaw=0),
            twoHand=dict(held=self.held,near=self.near,blend=1 if self.held else 0,target=None if self.fault=='no-region' else self.target[:]),
            flight=dict(active=True,state=0 if self.fault=='ground' else 9,ownerError=0),grab=copy.deepcopy(self.grab),inventoryFrames=self.inventory,settings=copy.deepcopy(self.settings),
            outcomes=dict(pause=dict(valid=self.mask==1,serial=self.seq,index=self.menu_index,count=3,content=('resume','save','settings')[self.menu_index]),
                          pda=dict(valid=self.mask==16,serial=self.seq,index=0,content=self.page),
                          weapon=dict(valid=True,serial=1 if self.fault=='stale-draw' else self.seq,owner=999 if self.fault=='wrong-draw-owner' else 20,
                              reference=2,epoch=1,angleDegrees=15 if self.fault=='bad-draw' else 0,
                              direction=[.258819045,.965925826,0] if self.fault=='bad-draw' else [0,1,0],aimDirection=[0,1,0])))
    def line(self,line):
        p=line.split()
        if line.startswith('head pos '):self.head=list(map(float,p[2:]))
        if p[:2]==['hand','l'] and p[2:4] in (['grip','pos'],['aim','pos']):self.left=list(map(float,p[4:]));self.near=r.distance(self.left,self.target)<.01
        if p[:2]==['hand','r'] and p[2:4] in (['grip','pos'],['aim','pos']):self.right=list(map(float,p[4:]))
        if line=='input clear':self.left_grip=self.right_grip=False;self.grab['owns']=False;self.held=False
        if p[:2]==['grip','r']:
            old=self.right_grip;self.right_grip=float(p[2])>0
            if old and not self.right_grip and self.mask==16:
                self.actions+=1
                if self.fault!='no-tab-content':self.page='MAP'
        if p[:2]==['grip','l']:
            was=self.left_grip;self.left_grip=float(p[2])>0
            if self.fault=='aliased':self.right_grip=self.left_grip
            if self.left_grip and not was and self.near and self.settings['twoHand']:
                self.held=not self.held if self.settings['toggle'] else True
            elif not self.left_grip and not self.settings['toggle']:self.held=False
            if self.left_grip and not was and self.settings['grab'] and self.settings['flight'] and not self.mask and self.fault!='no-wall':
                self.grab['owns']=True;self.grab['captures']+=1
            if not self.left_grip:self.grab['owns']=False
        if p[:2]==['btn','menu']:
            self.mask=0 if self.mask==1 else 1;self.actions+=1
            if self.grab['owns']:self.grab['cancelled']+=1
            self.grab['owns']=False
        if p[:2]==['btn','b']:
            if self.mask!=1:self.mask=0
            self.actions+=1
        if p[:2]==['btn','x']:self.mask=16;self.actions+=1
        if p[:2]==['stick','r'] and p[2]!='center':
            self.actions+=1
            if self.fault!='no-menu-content':self.menu_index=(self.menu_index+(1 if float(p[3])<0 else -1))%3
    def call(self,action,**fields):
        self.tick();self.calls.append((action,fields))
        if action=='preflight':return dict(self.identity,state=copy.deepcopy(self.state))
        if action=='status':return dict(state=copy.deepcopy(self.state))
        if action in ('sample','mod'):
            reply='result=0'
            if action=='mod':
                line=fields['command'];self.last_command=line;command,value=line.split();value=int(value)
                key={'aim.twohand':'twoHand','flight.controls':'flight','flight.grab':'grab','flight.grab.reach':'reach',
                     'flight.push.strength':'strength','flight.push.limit':'limit','ui.inventory':'inventory','regression.observe':'observation','body.yaw':'bodyYaw','body.room':'bodyRoom'}[command]
                if self.restore_fail and key=='bodyYaw' and value==1:reply='result=5'
                else:self.settings[key]=value
            probe=self.probe()
            if self.fault=='wrong-nonce':probe['request']='stale'
            return dict(probe=probe,request='test',reply=reply)
        if action in ('sim','pulse'):
            for line in fields['lines']:self.line(line)
            if action=='pulse':
                for line in fields['releaseLines']:self.line(line)
            return dict(state=copy.deepcopy(self.state))
        if action=='motion':
            self.left=r.add(fields['start'],fields['delta'])
            if self.fault!='no-motion':self.camera=r.add(self.camera,[-fields['delta'][0],fields['delta'][2],-fields['delta'][1]])
            if fields['release']:
                self.left_grip=False;self.grab['owns']=False;self.grab['pushes']+=1;self.grab['submitted']+=1
                if self.fault!='no-release-delivery':self.grab['releaseSerial']+=1
            return dict(state=copy.deepcopy(self.state),steps=15,elapsedMs=200)
        if action=='capture':
            base=Path(fields['outBase']);self.state['captureSeq']+=1
            meta=dict(name=base.name,frameIndex=0 if self.fault=='stale-capture' else self.frame,displayTimeNs=self.frame*1000000,width=4,height=4,layerCount=2,
                      sessionState='FOCUSED',stats=dict(nonBlackPctL=100,nonBlackPctR=0 if self.fault=='black-eye' else 100))
            r.dump(base.with_suffix('.json'),meta)
            if self.fault=='capture-modal-transition':self.mask=16
            for suffix,w in (('left',4),('right',4),('sbs',8)):png(base.parent/(base.name+'_'+suffix+'.png'),w,4,[20,30,40,255])
            return dict(state=copy.deepcopy(self.state))
        raise AssertionError('Unexpected backend action '+action)

class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='preyvr-offline-regression-');self.root=Path(self.temp.name)
        self.f=r.fixture(ROOT/'tools/regression/default-fixture.json');self.clock=Clock();self.b=FakeBackend(self.f,self.clock)
    def tearDown(self):self.temp.cleanup()
    def run_case(self,selected=r.SCENARIOS,name='run',**options):
        runner=r.Runner(self.b,self.f,self.root/name,selected,expected_dll='a'*64,clock=self.clock.time,sleep=self.clock.sleep,**options)
        with mock.patch('sys.stdout',new=io.StringIO()):report=runner.run()
        return report
    def test_plan_has_no_backend_or_live_command(self):
        with mock.patch.object(r,'WindowsBackend',side_effect=AssertionError('plan touched backend')),mock.patch('sys.stdout',new=io.StringIO()) as out:
            self.assertEqual(r.main([]),0)
            p=json.loads(out.getvalue());self.assertFalse(p['writes_commands']);self.assertEqual(len(p['scenarios']),4)
    def test_whole_flow_captures_both_eyes_and_restores_settings(self):
        saved=self.b.settings.copy();report=self.run_case()
        self.assertEqual(report['verdict'],'CHECKS_PASSED_REVIEW_PENDING',report.get('error'))
        self.assertEqual(self.b.settings,saved);self.assertFalse(self.b.left_grip);self.assertFalse(self.b.right_grip)
        self.assertEqual(len(report['scenarios']),4);self.assertEqual(report['environment'],'harness')
        self.assertEqual(sum(len(x['captures']) for x in report['scenarios']),17)
        self.assertTrue((self.root/'run/report.html').is_file());self.assertEqual(report['visualReview'],'PENDING')
        self.assertEqual(self.b.grab['pushes'],1)
    def test_toggle_grip_detaches_with_second_squeeze(self):
        self.b.settings['toggle']=True
        self.assertEqual(self.run_case(['two_hand'])['verdict'],'CHECKS_PASSED_REVIEW_PENDING')
        self.assertFalse(self.b.held)
    def test_dead_session_or_wrong_identity_never_drives_input(self):
        for fault in ('stalled','wrong-pid','wrong-nonce'):
            with self.subTest(fault=fault):
                self.b=FakeBackend(self.f,self.clock);self.b.fault=fault
                self.assertNotEqual(self.run_case(['menu'],fault)['verdict'],'CHECKS_PASSED_REVIEW_PENDING')
                self.assertFalse(any(action in ('sim','pulse','motion') for action,_ in self.b.calls))
    def test_unprepared_initial_menu_is_blocked_without_closing_it(self):
        self.b.mask=16;report=self.run_case(['menu'])
        self.assertEqual(report['verdict'],'BLOCKED');self.assertEqual(self.b.mask,16)
        self.assertFalse(any(action in ('sim','pulse','motion','mod') for action,_ in self.b.calls))
    def test_empty_stale_or_black_capture_is_failure(self):
        for fault in ('stale-capture','black-eye','capture-modal-transition'):
            with self.subTest(fault=fault):
                self.b=FakeBackend(self.f,self.clock);self.b.fault=fault
                self.assertNotEqual(self.run_case(['menu'],fault)['verdict'],'CHECKS_PASSED_REVIEW_PENDING')
    def test_counts_alone_cannot_pass_zero_g_motion(self):
        self.b.fault='no-motion';report=self.run_case(['zero_g'])
        self.assertNotEqual(report['verdict'],'CHECKS_PASSED_REVIEW_PENDING');self.assertIn('camera movement',report['error'])
        self.assertEqual(self.b.settings['grab'],0)
    def test_navigation_dispatch_cannot_replace_changed_native_content(self):
        for fault,scenario in (('no-menu-content','menu'),('no-tab-content','inventory')):
            self.b=FakeBackend(self.f,self.clock);self.b.fault=fault
            report=self.run_case([scenario],fault)
            self.assertEqual(report['verdict'],'FAILED');self.assertGreater(self.b.actions,1)
            self.assertFalse(self.b.settings['observation'])
    def test_solver_grip_cannot_replace_rendered_weapon_alignment(self):
        for fault in ('bad-draw','wrong-draw-owner','stale-draw'):
            self.b=FakeBackend(self.f,self.clock);self.b.fault=fault
            report=self.run_case(['two_hand'],fault)
            self.assertEqual(report['verdict'],'FAILED',report.get('error'))
            self.assertFalse(self.b.settings['observation'])
    def test_capture_cannot_cross_native_page_content(self):
        call=self.b.call
        def transition(action,**fields):
            result=call(action,**fields)
            if action=='capture' and self.b.mask==16:self.b.page='MAP' if self.b.page=='INVENTORY' else 'INVENTORY'
            return result
        with mock.patch.object(self.b,'call',side_effect=transition):report=self.run_case(['inventory'])
        self.assertEqual(report['verdict'],'FAILED');self.assertIn('PDA content changed',report['error'])
    def test_held_submissions_cannot_stand_in_for_delivered_push(self):
        self.b.fault='no-release-delivery';report=self.run_case(['zero_g'])
        self.assertNotEqual(report['verdict'],'CHECKS_PASSED_REVIEW_PENDING')
        self.assertIn('release delivery',report['error']);self.assertEqual(self.b.grab['pushes'],1);self.assertEqual(self.b.grab['releaseSerial'],0)
    def test_no_region_wall_or_native_flight_cannot_pass(self):
        for fault,scenario in (('no-region','two_hand'),('aliased','two_hand'),('no-wall','zero_g'),('ground','zero_g')):
            with self.subTest(fault=fault):
                self.b=FakeBackend(self.f,self.clock);self.b.fault=fault
                self.assertNotEqual(self.run_case([scenario],fault)['verdict'],'CHECKS_PASSED_REVIEW_PENDING')
    def test_cleanup_failure_overrides_green_scenarios(self):
        self.b.restore_fail=True;report=self.run_case(['menu'])
        self.assertEqual(report['verdict'],'FAILED_CLEANUP');self.assertTrue(report['cleanup'])
    def test_cleanup_disarms_push_authority_before_releasing_input(self):
        self.b.fault='no-motion';self.run_case(['zero_g'])
        indices=[n for n,(action,fields) in enumerate(self.b.calls) if action=='mod' and fields.get('command')=='flight.grab 0']
        self.assertTrue(indices)
        self.assertTrue(any(action=='sim' and fields['lines']==['input clear'] for action,fields in self.b.calls[indices[0]+1:]))
    def test_baseline_preserves_artifact_hashes_and_checks_fixture(self):
        baseline=self.run_case(['menu'],'before');self.b=FakeBackend(self.f,self.clock)
        after=self.run_case(['menu'],'after');r.compare(after,self.root/'before/report.json',self.root/'after')
        self.assertTrue((self.root/'after/comparison.html').is_file())
        changed=copy.deepcopy(after);changed['fixtureHash']='bad'
        with self.assertRaises(r.Failure):r.compare(changed,self.root/'before/report.json',self.root/'after')
        changed=copy.deepcopy(after);changed['identity']['state']['ipdMm']=0
        with self.assertRaises(r.Failure):r.compare(changed,self.root/'before/report.json',self.root/'after')
        cap=baseline['scenarios'][0]['captures'][0];(self.root/'before'/cap['files']['left']['path']).write_bytes(b'corrupt')
        with self.assertRaises(r.Failure):r.compare(after,self.root/'before/report.json',self.root/'after')
    def test_lease_does_not_overwrite_another_owner(self):
        with r.lease(self.root):
            with self.assertRaises(r.Blocked):
                with r.lease(self.root):pass
        self.assertFalse((self.root/'.preyvr-regression.lock').exists())
    def test_failed_candidate_still_gets_partial_before_after_review(self):
        self.run_case(['menu'],'before');self.b=FakeBackend(self.f,self.clock)
        candidate=self.run_case(['menu'],'after');candidate['verdict']='FAILED';candidate['scenarios'][0]['captures'].pop()
        r.compare(candidate,self.root/'before/report.json',self.root/'after')
        review=json.loads((self.root/'after/comparison.json').read_text())
        self.assertEqual(review['candidateVerdict'],'FAILED');self.assertTrue(review['missingCaptures'])
    def test_png_validator_rejects_truncation_and_bad_crc(self):
        p=self.root/'valid.png';png(p,4,4,[1,2,3,255]);self.assertEqual(r.png_size(p),(4,4));data=p.read_bytes()
        for broken in (data[:-1],data[:40]+b'broken'+data[46:]):
            p.write_bytes(broken)
            with self.assertRaises(r.Failure):r.png_size(p)
    def test_png_shell_bad_inflation_and_bad_filters_cannot_pass(self):
        header=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',4,4,8,6,0,0,0))
        end=chunk(b'IEND',b'');p=self.root/'bad.png'
        for payload in (None,b'not zlib',zlib.compress(bytes(4*17-1)),zlib.compress(bytes(4*17+1)),
                        zlib.compress(b'\5'+bytes(16)+bytes(3*17)),zlib.compress(bytes(4*17))+b'trailer'):
            with self.subTest(payload=repr(payload)[:60]):
                p.write_bytes(header+(chunk(b'IDAT',payload) if payload is not None else b'')+end)
                with self.assertRaises(r.Failure):r.png_info(p)
        p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',200000,200000,8,6,0,0,0))+end)
        with self.assertRaises(r.Failure):r.png_info(p)
    def test_all_png_filters_reconstruct_known_rgb_and_rgba_pixels(self):
        # Independent encoder: each row uses a different PNG predictor. Compare
        # the full decoded byte hash, not just a nonempty flag or metadata.
        for channels,color in ((3,2),(4,6)):
            w=4;h=5;rows=[bytes((x*37+y*59+13)%256 for x in range(w*channels)) for y in range(h)]
            filtered=bytearray()
            for y,row in enumerate(rows):
                filtered.append(y)
                for x,value in enumerate(row):
                    a=row[x-channels] if x>=channels else 0;b=rows[y-1][x] if y else 0
                    c=rows[y-1][x-channels] if y and x>=channels else 0
                    paeth=min(((abs(b-c),0,a),(abs(a-c),1,b),(abs(a+b-2*c),2,c)))[2]
                    predictor=(0,a,b,(a+b)//2,paeth)[y];filtered.append((value-predictor)%256)
            p=self.root/f'filters-{channels}.png'
            p.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,color,0,0,0))+
                          chunk(b'IDAT',zlib.compress(filtered))+chunk(b'IEND',b''))
            value=r.png_info(p);self.assertEqual(value['pixelSha256'],hashlib.sha256(b''.join(rows)).hexdigest());self.assertTrue(value['nonBlack'])
    def test_decoded_black_eye_fails_even_when_metadata_claims_visible(self):
        call=self.b.call
        def black(action,**fields):
            result=call(action,**fields)
            if action=='capture':
                base=Path(fields['outBase']);png(base.parent/(base.name+'_right.png'),4,4,[0,0,0,255])
            return result
        with mock.patch.object(self.b,'call',side_effect=black):report=self.run_case(['menu'])
        self.assertEqual(report['verdict'],'FAILED');self.assertIn('Decoded eye PNG is black',report['error'])
    def test_optional_sequences_are_fresh_timestamped_and_complete(self):
        report=self.run_case(['menu'],capture_frames=3,frame_gap=100)
        self.assertEqual(report['verdict'],'CHECKS_PASSED_REVIEW_PENDING',report.get('error'))
        caps=report['scenarios'][0]['captures'];self.assertEqual(len(caps),12)
        for i in range(0,len(caps),3):
            self.assertEqual([cap['sequenceIndex'] for cap in caps[i:i+3]],[0,1,2])
            self.assertEqual(len({cap['checkpoint'] for cap in caps[i:i+3]}),1)
            self.assertGreaterEqual(caps[i+1]['frame']-caps[i]['frame'],100)
            self.assertGreater(caps[i+2]['displayTimeNs'],caps[i+1]['displayTimeNs'])
        r.complete_coverage(report)
    def test_sequence_cannot_cross_modal_owner_between_samples(self):
        call=self.b.call;changed=False
        def transition(action,**fields):
            nonlocal changed
            if action=='status' and self.b.state['captureSeq']==1 and not changed:
                # Wait until the first sample is fully bracketed, then the
                # next shot's frame-gap query sees a different native owner.
                prior=self.b.calls[-1][0]
                if prior=='sample':self.b.mask=16;changed=True
            return call(action,**fields)
        with mock.patch.object(self.b,'call',side_effect=transition):report=self.run_case(['menu'],capture_frames=3)
        self.assertTrue(changed);self.assertEqual(report['verdict'],'FAILED');self.assertIn('sequence crossed',report['error'])
    def test_total_budget_stops_execution_but_cleanup_still_runs(self):
        call=self.b.call;expired=False;saved=self.b.settings.copy()
        def delayed(action,**fields):
            nonlocal expired
            result=call(action,**fields)
            if action=='pulse' and not expired:self.clock.now+=31;expired=True
            return result
        with mock.patch.object(self.b,'call',side_effect=delayed):report=self.run_case(['menu'],budget=30)
        self.assertEqual(report['verdict'],'FAILED');self.assertIn('budget exhausted',report['error'])
        self.assertEqual(self.b.settings,saved);self.assertEqual(self.b.mask,0);self.assertFalse(report['cleanup'])
        self.assertEqual(sum(action=='pulse' for action,_ in self.b.calls),1)
    def test_bridge_subprocess_is_bounded_by_remaining_budget(self):
        backend=r.WindowsBackend.__new__(r.WindowsBackend);backend.out=self.root;backend.powershell='unused';backend.base={};backend.index=0
        with mock.patch.object(r.subprocess,'run',return_value=mock.Mock(stdout='{"ok":true,"data":{}}',stderr='',returncode=0)) as process:
            backend.call('status',_timeout=.25)
        self.assertEqual(process.call_args.kwargs['timeout'],.25)
        self.assertEqual(json.loads((self.root/'transport/0001.json').read_text())['timeout'],.25)
    def test_cleanup_budget_failure_is_recorded_without_more_transport_calls(self):
        call=self.b.call;expired=False
        def delayed(action,**fields):
            nonlocal expired
            result=call(action,**fields)
            if action=='mod' and fields['command']=='body.yaw 1':self.clock.now+=46;expired=True
            elif expired:self.fail('Cleanup used transport after its separate deadline expired')
            return result
        with mock.patch.object(self.b,'call',side_effect=delayed):report=self.run_case(['menu'])
        self.assertTrue(expired);self.assertEqual(report['verdict'],'FAILED_CLEANUP')
        self.assertGreaterEqual(report['cleanupSeconds'],45);self.assertTrue(report['cleanup'])
    def test_atomic_report_write_preserves_previous_complete_report_on_failure(self):
        path=self.root/'atomic.json';r.dump(path,dict(verdict='old'));before=path.read_bytes()
        with mock.patch.object(Path,'replace',side_effect=PermissionError('reader denied rename')):
            with self.assertRaises(PermissionError):r.dump(path,dict(verdict='new'))
        self.assertEqual(path.read_bytes(),before);self.assertFalse(list(self.root.glob('*.tmp')))
    def test_immutable_visual_review_binds_all_pixels_sidecars_and_report(self):
        report=self.run_case(['menu']);path=self.root/'run';before=r.digest(path/'report.json')
        names=[cap['name'] for cap in report['scenarios'][0]['captures']]
        receipt=r.record_review(path,'offline tester','PASS','Synthetic fixture reviewed, not headset evidence.',names)
        self.assertEqual(r.verify_review(path),receipt);self.assertEqual(r.digest(path/'report.json'),before)
        self.assertEqual(receipt['environment'],'harness');self.assertEqual(receipt['headset'],'NOT_MEASURED')
        self.assertEqual(len(receipt['artifacts']),16)
        with self.assertRaises(FileExistsError):r.record_review(path,'another reviewer','FAIL','Cannot overwrite an existing review.',names)
        report['label']='changed';r.dump(path/'report.json',report)
        with self.assertRaises(r.Failure):r.verify_review(path)
    def test_visual_review_rejects_missing_coverage_and_failed_mechanics(self):
        report=self.run_case(['menu']);path=self.root/'run';names=[cap['name'] for cap in report['scenarios'][0]['captures']]
        with self.assertRaises(r.Failure):r.record_review(path,'tester','PASS','Incomplete selection.',names[:-1])
        report['scenarios'][0]['captures'].pop();r.dump(path/'report.json',report)
        with self.assertRaises(r.Failure):r.record_review(path,'tester','PASS','Truncated mechanical evidence.',names[:-1])
        report['verdict']='FAILED';r.dump(path/'report.json',report)
        with self.assertRaises(r.Failure):r.record_review(path,'tester','PASS','Mechanics failed.',names[:-1])
        receipt=r.record_review(path,'tester','FAIL','Partial captured failure reviewed.',names[:1]);self.assertEqual(receipt['verdict'],'FAIL')
    def test_review_detects_altered_image_and_sidecar(self):
        for asset in ('left','json'):
            with self.subTest(asset=asset):
                self.b=FakeBackend(self.f,self.clock);report=self.run_case(['menu'],asset);folder=self.root/asset
                caps=report['scenarios'][0]['captures'];r.record_review(folder,'tester','PASS','Harness sample review only.',[cap['name'] for cap in caps])
                file=caps[0]['json'] if asset=='json' else caps[0]['files']['left']['path']
                (folder/file).write_bytes(b'altered')
                with self.assertRaises(r.Failure):r.verify_review(folder)
    def test_incomplete_baseline_and_altered_candidate_cannot_compare(self):
        self.run_case(['menu'],'before');self.b=FakeBackend(self.f,self.clock);after=self.run_case(['menu'],'after')
        baseline=self.root/'before/report.json';base=json.loads(baseline.read_text());base['scenarios'][0]['captures'].pop();r.dump(baseline,base)
        with self.assertRaises(r.Failure):r.compare(after,baseline,self.root/'after')
        # Regenerate a complete baseline in a fresh directory.
        self.b=FakeBackend(self.f,self.clock);self.run_case(['menu'],'complete')
        cap=after['scenarios'][0]['captures'][0];(self.root/'after'/cap['files']['left']['path']).write_bytes(b'changed')
        with self.assertRaises(r.Failure):r.compare(after,self.root/'complete/report.json',self.root/'after')
    def test_offline_review_cli_never_constructs_runtime_backend(self):
        report=self.run_case(['menu']);path=self.root/'run'
        with mock.patch.object(r,'WindowsBackend',side_effect=AssertionError('offline review touched backend')),mock.patch('sys.stdout',new=io.StringIO()):
            self.assertEqual(r.main(['--review-run',str(path),'--reviewer','tester','--review-verdict','PASS',
                                     '--review-notes','All synthetic menu samples reviewed.','--review-captures','all']),0)
            self.assertEqual(r.main(['--verify-review',str(path)]),0)
    def test_fixture_rejects_nonfinite_huge_motion_and_duplicate_scenarios(self):
        angles=copy.deepcopy(self.f);angles['headYpr']=[30,-15,10];valid=self.root/'angles.json';r.dump(valid,angles)
        self.assertEqual(r.fixture(valid)['headYpr'],[30,-15,10])
        for value in (float('nan'),2):
            f=copy.deepcopy(self.f);f['zeroG']['stroke']=[value,0,0];path=self.root/'bad.json';r.dump(path,f) if value==2 else path.write_text(json.dumps(f))
            with self.assertRaises(r.Failure):r.fixture(path)
        with mock.patch('sys.stdout',new=io.StringIO()):self.assertEqual(r.main(['--scenarios','menu,menu']),2)
    def test_powershell_entry_and_bridge_parse_offline(self):
        shell=shutil.which('pwsh')
        if not shell:self.skipTest('PowerShell not available')
        for path in (ROOT/'tools/Invoke-PreyVRRegression.ps1',ROOT/'tools/regression/bridge.ps1'):
            code="$e=$null;[System.Management.Automation.Language.Parser]::ParseFile($args[0],[ref]$null,[ref]$e)|Out-Null;if($e.Count){$e|Out-String|Write-Output;exit 1}"
            # -File avoids -Command's platform-specific argument quoting.
            script=self.root/'parse.ps1';script.write_text('param($Path)\n'+code.replace('$args[0]','$Path'),encoding='utf-8')
            result=subprocess.run([shell,'-NoProfile','-NonInteractive','-File',str(script),str(path)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        result=subprocess.run([shell,'-NoProfile','-NonInteractive','-File',str(ROOT/'tools/Invoke-PreyVRRegression.ps1'),'-Python',sys.executable,
                               '-CaptureFrames','3','-FrameGap','7','-BudgetSeconds','120'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr);plan=json.loads(result.stdout);self.assertEqual(plan['mode'],'PLAN_ONLY')
        self.assertEqual(plan['limits'],dict(captureFrames=3,minimumFrameGap=7,runSeconds=120,cleanupSeconds=45))
        result=subprocess.run([shell,'-NoProfile','-NonInteractive','-File',str(ROOT/'tests/RegressionBridge.Tests.ps1')],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

if __name__=='__main__':unittest.main(verbosity=2)
