#include "RegressionOutcomes.h"
#include "RegressionProbe.h"
#include "AimTakeover.h"
#include "WeaponAttachment.h"
#include "RenderFrame.h"
#include "HudLayer.h"
#include "HudBridge.h"
#include "HeadTrackingHook.h"
#include "Bootstrap.h"
#include "NativeHudValue.h"
#include "preyvr/LatestSnapshot.h"
#include "preyvr/WeaponRigAlignment.h"
#include "preyvr/RenderFrameTable.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
namespace preyvr::dll {
namespace {
std::atomic<bool> observing{false},uiReady{false},drawReady{false};
std::atomic<std::uint64_t> uiSerial{0},drawSerial{0};
std::atomic<std::uint64_t> observationGeneration{1};
LatestSnapshot<UiOutcome> pauseState,pdaState;
LatestSnapshot<WeaponDrawOutcome> drawState;
bool ReadMemory(void*,std::uintptr_t p,void* out,std::size_t size){
    __try {if(!p)return false;std::memcpy(out,reinterpret_cast<const void*>(p),size);return true;}
    __except(EXCEPTION_EXECUTE_HANDLER){return false;}
}
bool Get(NativeHudApi& api,const char* path,NativeHudValue& v){
    __try {return reinterpret_cast<NativeHudApi::Get>(api.base+0x18ABE10)(api.root,&v,path);}
    __except(EXCEPTION_EXECUTE_HANDLER){observing.store(false,std::memory_order_release);return false;}
}
bool Number(NativeHudApi& api,const char* path,int& out){
    NativeHudValue v{};bool good=Get(api,path,v)&&v.type==3;double d=0;
    if(good){std::memcpy(&d,&v.payload,8);good=std::isfinite(d)&&d>=0&&d<=256&&std::floor(d)==d;}
    const bool released=api.Release(v);if(!released)observing.store(false,std::memory_order_release);
    if(good&&released)out=static_cast<int>(d);return good&&released;
}
bool Boolean(NativeHudApi& api,const char* path,bool& out){
    NativeHudValue v{};const bool good=Get(api,path,v)&&v.type==2;
    if(good)out=(v.payload&0xff)!=0;const bool released=api.Release(v);
    if(!released)observing.store(false,std::memory_order_release);return released&&good;
}
bool String(NativeHudApi& api,const char* path,char* out,std::size_t size){
    NativeHudValue v{};const bool good=Get(api,path,v)&&CopyNativeHudString(v,out,size);
    const bool released=api.Release(v);if(!released)observing.store(false,std::memory_order_release);return released&&good;
}
bool DrawContracts(std::uintptr_t base){
    __try {
        // Concrete bone getter and its actual live QuatT storage. The full
        // supported-module hash is checked by SmokeStatus before installation.
        const unsigned char getter[]={0x48,0x8d,0x81,0x30,0x01,0,0,0xc3};
        return *reinterpret_cast<std::uintptr_t*>(base+0x1D212B8+0x68)==base+0x822C80&&
            std::memcmp(reinterpret_cast<void*>(base+0x822C80),getter,sizeof(getter))==0;
    } __except(EXCEPTION_EXECUTE_HANDLER){return false;}
}
}
DWORD SetRegressionObservation(unsigned enabled){
    if(enabled>1)return ERROR_INVALID_PARAMETER;
    observing.store(false,std::memory_order_release);observationGeneration.fetch_add(1,std::memory_order_acq_rel);
    pauseState.Clear();pdaState.Clear();drawState.Clear();
    observing.store(enabled!=0,std::memory_order_release);return 0;
}
bool RegressionObservationEnabled(){return observing.load(std::memory_order_acquire);}
void PrepareRegressionObservation(){
    if(!RegressionObservationEnabled()||SmokeStatus()!=2)return;
    if(!uiReady.load())uiReady.store(EnsureUiOutcomeObservation());
    if(!drawReady.load()){
        const auto base=reinterpret_cast<std::uintptr_t>(GetModuleHandleW(L"PreyDll.dll"));
        if(base&&DrawContracts(base))drawReady.store(EnsureWeaponDrawObservation());
    }
}
void ObserveUiOutcome(void* root,OutcomeMovie movie){
    if(!RegressionObservationEnabled()||!uiReady.load()||movie==OutcomeMovie::none)return;
    UiOutcome out{};out.observationGeneration=observationGeneration.load();
    out.root=reinterpret_cast<std::uintptr_t>(root);out.modalEpoch=HudMenuEpoch();
    NativeHudApi api{root,reinterpret_cast<std::uintptr_t>(GetModuleHandleW(L"PreyDll.dll"))};
    if(api.Valid()){
        if(movie==OutcomeMovie::pause){
            out.valid=Boolean(api,"_root.pause.isOpenBool",out.open)&&out.open&&
                Number(api,"_root.pause.currentNum",out.index)&&Number(api,"_root.pause.btnArray.length",out.count)&&out.index<out.count;
            if(out.valid){
                char path[80];std::snprintf(path,sizeof(path),"_root.pause.btnArray.%d.0",out.index);
                out.valid=String(api,path,out.content,sizeof(out.content));
                std::snprintf(path,sizeof(path),"_root.pause.btnArray.%d.2",out.index);
                out.valid=Boolean(api,path,out.enabled)&&out.enabled&&out.valid;
            }
        }else{
            out.valid=String(api,"_root.btn.currentPage",out.content,sizeof(out.content))&&
                Number(api,"_root.btn.currentTabPointer.currentPageNum",out.index);
            char path[100];std::snprintf(path,sizeof(path),"_root.btn.currentTabPointer.tabNameArray.%d",out.index);
            // The requested tab may change before its content opens. Require
            // the tab's page name to agree with openPage's currentPage writer.
            if(out.valid){
                if(String(api,path,out.selection,sizeof(out.selection)))out.valid=PdaPageMatches(out.selection,out.content);
                else{
                    // The native AbilitiesTab deliberately omits tabNameArray.
                    // Verify its actual selected clip, not merely currentPage.
                    std::memset(out.selection,0,sizeof(out.selection));out.selectionIsClip=true;
                    std::snprintf(path,sizeof(path),"_root.btn.currentTabPointer.tabMCArray.%d",out.index);
                    out.valid=String(api,path,out.selection,sizeof(out.selection))&&
                        PdaPageMatches({},out.content,out.index,out.selection);
                }
            }
            out.open=HudInventoryIsOpen();out.enabled=true;out.valid=out.valid&&out.open;
        }
    }
    out.serial=++uiSerial;out.stampNs=MonotonicNanoseconds();
    if(RegressionObservationEnabled()&&out.observationGeneration==observationGeneration.load())
        (movie==OutcomeMovie::pause?pauseState:pdaState).Publish(out);
}
bool ReadUiOutcome(OutcomeMovie movie,UiOutcome& out){
    const bool read=(movie==OutcomeMovie::pause?pauseState:pdaState).TryRead(out);
    return read&&RegressionObservationEnabled()&&out.observationGeneration==observationGeneration.load()&&out.valid&&HudMenuStateKnown()&&out.modalEpoch==HudMenuEpoch()&&
        FreshSample(MonotonicNanoseconds(),out.stampNs,100000000ull)&&
        ((movie==OutcomeMovie::pause&&HudVisibleModalMask()==1)||(movie==OutcomeMovie::pda&&HudInventoryIsOpen()));
}
bool PrepareWeaponDrawOutcome(void* character,void* params,const float* matrix,WeaponDrawOutcome& out){
    if(!RegressionObservationEnabled()||!drawReady.load()||!params||!matrix)return false;
    out.observationGeneration=observationGeneration.load();
    GameplayPoseFrame frame{};EquippedRig owner{};aim::Sample ray{};
    if(!TryGetGameplayPoseFrame(frame)||!TryGetEquippedRig(frame.player,owner))return false;
    std::uintptr_t binding=0;float copy[12]{};
    if(!ReadMemory(nullptr,reinterpret_cast<std::uintptr_t>(params)+0x48,&binding,sizeof(binding))||binding!=owner.binding||
       !ReadMemory(nullptr,reinterpret_cast<std::uintptr_t>(matrix),copy,sizeof(copy)))return false;
    bool isNearest=false;
    __try {isNearest=renderframe::NearestFromRenderArguments(params,character);}__except(EXCEPTION_EXECUTE_HANDLER){return false;}
    if(!isNearest)return false;
    out.owner=owner.generation;out.reference=frame.referenceGeneration;out.trackingEpoch=frame.tracking.epoch;
    out.character=reinterpret_cast<std::uintptr_t>(character);out.binding=binding;
    weaponrig::DrawBarrel barrel{};
    const auto base=reinterpret_cast<std::uintptr_t>(GetModuleHandleW(L"PreyDll.dll"));
    if(weaponrig::ReadDrawBarrel({nullptr,ReadMemory},base,owner,out.character,binding,copy,barrel)==weaponrig::Status::ready&&
       TryGetAimSample(ray)&&aim::Usable(ray,owner.generation,frame.referenceGeneration,MonotonicNanoseconds(),100000000ull)&&
       ray.trackingSequence==frame.tracking.sequence&&
       FreshSample(MonotonicNanoseconds(),frame.publishedNs,100000000ull)){
        const float length=std::sqrt(ray.direction.x*ray.direction.x+ray.direction.y*ray.direction.y+ray.direction.z*ray.direction.z);
        if(std::isfinite(length)&&length>.9f&&length<1.1f){
            out.direction=barrel.direction;out.muzzle=barrel.origin;out.helper=barrel.helper;out.aimSequence=ray.trackingSequence;
            out.aimDirection={ray.direction.x/length,ray.direction.y/length,ray.direction.z/length};
            const float dot=out.direction.x*out.aimDirection.x+out.direction.y*out.aimDirection.y+out.direction.z*out.aimDirection.z;
            out.angleDegrees=std::acos(std::clamp(dot,-1.f,1.f))*57.2957795f;out.valid=true;
        }
    }
    return true; // matching but unsupported draws invalidate the previous success
}
void CompleteWeaponDrawOutcome(WeaponDrawOutcome out){
    if(!RegressionObservationEnabled()||out.observationGeneration!=observationGeneration.load())return;
    out.serial=++drawSerial;out.stampNs=MonotonicNanoseconds();drawState.Publish(out);
}
bool ReadWeaponDrawOutcome(WeaponDrawOutcome& out){
    GameplayPoseFrame frame{};EquippedRig owner{};
    return RegressionObservationEnabled()&&drawState.TryRead(out)&&out.observationGeneration==observationGeneration.load()&&out.valid&&
        FreshSample(MonotonicNanoseconds(),out.stampNs,100000000ull)&&TryGetGameplayPoseFrame(frame)&&
        TryGetEquippedRig(frame.player,owner)&&owner.generation==out.owner&&owner.binding==out.binding&&
        frame.referenceGeneration==out.reference&&frame.tracking.epoch==out.trackingEpoch;
}
}
