"""Offline native/UI outcome contracts. Never loads a DLL or opens a process.

--assets selects the private extraction/JPEXS directory described in the report.
Only hashes and contract facts are emitted; no game assets/scripts are copied.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from verify_h005_skinning import DEFAULT_MODULE, EXPECTED_SHA256
from verify_native_wrist import verify as verify_wrist

ASSETS={
 'danielle_pausemenu.gfx':'ebd5b4fdf04dde94b213b477f37d9bb117e2073ec2c083b4ac9409a3b56e6e8f',
 'danielle_pda.gfx':'2bc1b12cde3509643eac5d1c101b0937905996c0e789f688febee273d5e429bd'}
ANCHORS={
 'binding_is_render_param_instance':(0x334E04,'488b6a28488bf948894a48498bf0488b4908'),
 'live_helper_getter':(0x822C80,'488d8130010000c3'),
 'live_helper_writer':(0x7A2F9B,'f30f119b30010000f30f119334010000f20f118340010000898348010000'),
 'native_managed_string_decoder':(0xE88A2F,'41c1e90641f6c1017419488b4210488b10'),
 'matrix_copied_into_render_object':(0x81D194,'418b068903418b4604894304418b4608894308418b460c89430c')}

def verify(assets=None):
    data=DEFAULT_MODULE.read_bytes();digest=hashlib.sha256(data).hexdigest()
    assert digest==EXPECTED_SHA256,'unsupported Steam DLL'
    pe=struct.unpack_from('<I',data,0x3c)[0];assert struct.unpack_from('<H',data,pe+4)[0]==0x8664
    n=struct.unpack_from('<H',data,pe+6)[0];optional=struct.unpack_from('<H',data,pe+20)[0]
    sections=[struct.unpack_from('<III',data,pe+24+optional+i*40+12) for i in range(n)]
    def at(rva,size):
        for va,count,raw in sections:
            if va<=rva and rva+size<=va+count:return data[raw+rva-va:raw+rva-va+size]
        raise ValueError('RVA outside raw section')
    checks=[]
    for name,(rva,text) in ANCHORS.items():
        expected=bytes.fromhex(text);found=at(rva,len(expected));assert found==expected,name
        assert bytes([found[0]^1])+found[1:]!=expected
        checks.append(dict(name=name,rva=hex(rva),bytes=text,mutationRejected=True))
    assert struct.unpack('<Q',at(0x1EB4B60+0x130,8))[0]==0x1818AB710
    assert struct.unpack('<Q',at(0x1D212B8+0x68,8))[0]==0x180822C80
    assert struct.unpack('<Q',at(0x1D212B8+0x70,8))[0]==0x1807A2250
    assert struct.unpack('<Q',at(0x1D212B8+0x78,8))[0]==0x1807A2C20
    assert at(0xE8C5F4,7)==bytes.fromhex('488b99e8000000')
    assert at(0xE8AD5F,7)==bytes.fromhex('488b99f0000000') # player = proxy-8
    assert at(0xE8C72F,6)==bytes.fromhex('ff9030010000')
    for site,target in ((0xE8C604,0x9B630),(0xE8AD72,0x9B630),(0xE8C73C,0x1B3FA30),(0xE8C744,0x1B3FA30)):
        call=at(site,5);assert call[0]==0xe8 and site+5+struct.unpack_from('<i',call,1)[0]==target
    # GFx type 4 is jump-table index 3 after DEC. Follow the actual native
    # player's value-conversion call, rather than inferring a string layout.
    assert struct.unpack('<I',at(0xE88AC4+3*4,4))[0]==0xE88A2F
    assert at(0xE8AE21,6)==bytes.fromhex('ff9088000000')
    call=at(0xE8AE9D,5);assert call[0]==0xe8 and 0xE8AE9D+5+struct.unpack_from('<i',call,1)[0]==0xE889D0
    result=dict(environment='static',gameLaunched=False,targetSha256=digest,pointerWidth=64,
                checks=checks,nativeWrist=verify_wrist(),assetChecks=[],
                limits='Contracts/bytes and asset writers only. No native getter acceptance, render execution, GPU pixels or headset measured.')
    if assets:
        assets=Path(assets)
        for name,expected in ASSETS.items():
            path=assets/'patch/libs/ui/gfx'/name;actual=hashlib.sha256(path.read_bytes()).hexdigest()
            assert actual==expected,'unsupported movie '+name
            result['assetChecks'].append(dict(movie=name,sha256=actual))
        scripts={
          'pause-as/scripts/frame_1/DoAction.as':['var pause = new code.Shell.PauseMenu();'],
          'pause-as/scripts/__Packages/code/Shell/PauseMenu.as':['this.currentNum = _loc4_ - 1;',
              'this.btnArray[this.currentNum][iID]','fscommand("PauseSelect",_loc2_);'],
          'pda-as/scripts/__Packages/code/PDA/Inventory.as':['_root.btn.currentPage = "INVENTORY";',
              'fscommand("currentOpenPage",_root.btn.currentPage);'],
          'pda-as/scripts/__Packages/code/PDA/Common/ButtonController.as':['this.currentTabPointer.currentPageNum = _loc3_;',
              'fscommand("requestOpenPage",WhatPage);','this.currentTabPointer.tabMCArray[this.currentTabPointer.currentPageNum]'],
          'pda-as/scripts/__Packages/code/PDA/Tabs/MapTab.as':['new Array(_root.map,_root.station)','new Array("MAP","STATIONMAP")'],
          'pda-as/scripts/__Packages/code/PDA/StationMap.as':['this.btn = btnController;','this.btn.currentPage = "STATION MAP";'],
          'pda-as/scripts/__Packages/code/PDA/Tabs/AbilitiesTab.as':['this.tabMCArray = new Array("skills_mc");','this.tabPageArray = new Array(_root.abil);'],
          'pda-as/scripts/__Packages/code/PDA/Abilities.as':['_root.btn.currentPage = "ABILITIES";','fscommand("currentOpenPage",_root.btn.currentPage);'],
          'pda-as/scripts/frame_1/DoAction.as':['var btn = new code.PDA.Common.ButtonController();','var station = new code.PDA.StationMap(btn);'],
          'pda-as/scripts/__Packages/code/PDA/Tabs/DataTab.as':['"AUDIOLOGS"','"FABRICATIONPLANS"']}
        for name,fragments in scripts.items():
            raw=(assets/name).read_bytes();text=raw.decode('utf-8-sig')
            assert all(fragment in text for fragment in fragments),'asset producer/consumer not found: '+name
            result['assetChecks'].append(dict(script=name,sha256=hashlib.sha256(raw).hexdigest(),facts=len(fragments)))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--assets',type=Path);parser.add_argument('--out',type=Path)
    args=parser.parse_args();text=json.dumps(verify(args.assets),indent=2)+'\n'
    if args.out:args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(text,encoding='utf-8',newline='\n')
    print(text)
