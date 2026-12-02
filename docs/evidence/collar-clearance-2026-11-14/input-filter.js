const m=Process.getModuleByName('PreyDll.dll');
let input=null,target=null,original=null,callback=null,installed=false;
const expected='4053574881ec88000000488bda488bf94584c0750a443841';
function bytes(){return Array.from(new Uint8Array(target.readByteArray(24))).map(x=>x.toString(16).padStart(2,'0')).join('');}
const f={blocked:[0,0],gamepad:0,other:0};
function install(){
if(installed)return {ready:true};
input=m.base.add(0x224d980+0x58).readPointer();
if(input.isNull())return {ready:false,reason:'input not ready'};
target=input.readPointer().add(12*8).readPointer();
if(Process.id!==20788 || !target.equals(m.base.add(0x9d6d30)) || bytes()!==expected)throw new Error('Wrong target, receiver, callee or patched bytes');
original=new NativeFunction(target,'void',['pointer','pointer','bool']);
callback=new NativeCallback(function(receiver,event,force){
    if(receiver.equals(input) && !event.isNull()){
        const device=event.readU32();
        if(device===0 || device===1){f.blocked[device]++;return;}
        if(device===3)f.gamepad++;else f.other++;
    }
    original(receiver,event,force);
},'void',['pointer','pointer','bool']);
Interceptor.replace(target,callback);Interceptor.flush();
installed=true;return {ready:true,pid:Process.id};
}
rpc.exports={
    install,
    stats(){return {pid:Process.id,blocked:f.blocked,gamepad:f.gamepad,other:f.other,patched:installed&&bytes()!==expected};},
    dispose(){if(installed){Interceptor.revert(target);Interceptor.flush();}return {restored:!installed||bytes()===expected,blocked:f.blocked,gamepad:f.gamepad};}
};
