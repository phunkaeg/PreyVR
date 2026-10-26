// Actual diagnostic serializer; all publications replaced, no game memory.
#include "../src/dll/RegressionProbe.cpp"
#include "../src/dll/NativeHudValue.h"
#include <iostream>
#include <stdexcept>
#include <cstring>
namespace {bool fresh=true;unsigned long long generation=2;float cameraZ=3;void Check(bool b,const char* s){if(!b)throw std::runtime_error(s);}}
namespace preyvr::dll {
bool RegressionObservationEnabled(){return true;}
bool ReadUiOutcome(OutcomeMovie movie,UiOutcome& out){out={};out.serial=9;out.index=1;out.count=4;
 const char* text=movie==OutcomeMovie::pause?"resume":"MAP";std::memcpy(out.content,text,std::strlen(text)+1);return fresh;}
bool ReadWeaponDrawOutcome(WeaponDrawOutcome& out){out={};out.serial=8;out.owner=4;out.reference=2;out.trackingEpoch=3;
 out.direction=out.aimDirection={0,1,0};return fresh;}
bool TryGetTrackingFrame(TrackingFrame& t){t={};t.publishedNs=fresh?MonotonicNanoseconds()-1000000:1;t.epoch=3;t.sequence=7;
 t.headValidity=t.hands[0].gripValidity=t.hands[1].gripValidity={true,true,true,true,0};return true;}
bool TryGetGameplayPoseFrame(GameplayPoseFrame& p,bool){p={};p.publishedNs=MonotonicNanoseconds()-1000000;p.referenceGeneration=2;p.tracking.epoch=3;
 p.cameraCentreValid=true;p.cameraCentre={1,2,cameraZ};p.weaponGeneration=4;return true;}
bool TryGetSupportGripTargetXr(Vec3& v){v={.1f,1.3f,-.4f};return true;}
unsigned long long HeadTrackingReferenceGeneration(){return generation;}
bool HudMenuStateKnown(){return fresh;}unsigned long long HudVisibleModalMask(){return 16;}
unsigned long long HudMenuEpoch(){return 5;}unsigned long long HudMenuStateSampleCount(){return 20;}
bool HudInventoryIsOpen(){return fresh;}bool HudGameplayInputAllowed(){return false;}bool VrOptionsInputOwned(){return false;}
bool MenuNavigationEnabled(){return true;}unsigned long long MenuNavigationActionCount(){return 2;}
bool TwoHandedAimHeld(){return false;}bool SupportGripNear(){return true;}unsigned TwoHandedAimEnabled(){return 1;}
bool TwoHandGripToggle(){return false;}
bool NativeFlightSessionActive(){return true;}int NativeFlightObservedState(){return 9;}DWORD NativeFlightObservedOwnerError(){return 0;}
unsigned NativeFlightControlsEnabled(){return 1;}unsigned SurfaceGrabEnabled(){return 0;}
unsigned SurfaceGrabReach(){return 10;}unsigned SurfacePushStrength(){return 100;}unsigned SurfacePushLimit(){return 150;}
SurfaceGrabCounters ReadSurfaceGrabCounters(){return {2,1,30,1,0,false,false,0,42};}
unsigned long long InventoryLayerFrameCount(){return 100;}bool InventoryCaptureEnabled(){return true;}
const char* XrTrackingSpaceName(){return "STAGE";}
unsigned BodyYawFollowEnabled(){return 1;}unsigned BodyRoomScaleEnabled(){return 0;}
}
int main(int argc,char** argv){try{
 using namespace preyvr::dll;
 Check(PdaPageMatches("STATIONMAP","STATION MAP")&&PdaPageMatches("AUDIOLOGS","AUDIO LOGS")&&
       PdaPageMatches("FABRICATIONPLANS","FABRICATION PLANS"),"asset-proven PDA tab/content aliases accepted");
 Check(!PdaPageMatches("INVENTORY","MAP")&&!PdaPageMatches("STATIONMAP","MAP")&&!PdaPageMatches("","")&&
       !PdaPageMatches(" "," "),"requested but unopened/empty content cannot pass");
 Check(PdaPageMatches({},"ABILITIES",0,"skills_mc"),"native single-page abilities tab uses selected clip");
 Check(!PdaPageMatches({},"ABILITIES",1,"skills_mc")&&!PdaPageMatches({},"INVENTORY",0,"skills_mc")&&
       !PdaPageMatches({},"ABILITIES",0,"inventory_mc")&&!PdaPageMatches("NEUROMODS","ABILITIES"),
       "missing tab names cannot bypass selected-clip and opened-page agreement");
 char text[16]{};const char* chars="INVENTORY";NativeHudValue value{};value.type=4;value.payload=reinterpret_cast<std::uintptr_t>(chars);
 Check(CopyNativeHudString(value,text,sizeof(text))&&std::strcmp(text,chars)==0,"unmanaged native string copied");
 value.type=0x44;value.payload=reinterpret_cast<std::uintptr_t>(&chars);
 Check(CopyNativeHudString(value,text,sizeof(text))&&std::strcmp(text,chars)==0,"managed native string dereferences pData before copy");
 value.payload=1;Check(!CopyNativeHudString(value,text,sizeof(text)),"bad managed pointer refuses under guard");
 value.type=3;value.payload=reinterpret_cast<std::uintptr_t>(chars);Check(!CopyNativeHudString(value,text,sizeof(text)),"number is not guessed as text");
 value.type=4;Check(!CopyNativeHudString(value,text,4),"truncation cannot certify selected content");
 const auto first=RegressionStateJson("fixture_1");Check(first.find("\"request\":\"fixture_1\"")!=std::string::npos,"request echoed exactly");
 Check(first.find("\"pose\":{\"valid\":true")!=std::string::npos,"positive-control pose accepted");
 cameraZ=NAN;const auto bad=RegressionStateJson("fixture_nan");Check(bad.find("nan,")==std::string::npos&&bad.find("[1,2,null]")!=std::string::npos,"nonfinite data emits JSON null");
 Check(bad.find("\"pose\":{\"valid\":false")!=std::string::npos,"nonfinite camera cannot authenticate pose");cameraZ=3;
 Check(first.find("\"captures\":2")!=std::string::npos&&first.find("\"mask\":16")!=std::string::npos,"actual observed counters and modal mask preserved");
 Check(first.find("\"releaseSerial\":42")!=std::string::npos,"delivered release receipt remains distinct from held submissions");
 Check(first.find("\"content\":\"MAP\"")!=std::string::npos&&first.find("\"angleDegrees\":0")!=std::string::npos,"native content and rendered-axis measurement serialized");
 Check(first.find("\"observation\":true")!=std::string::npos,"diagnostic ownership is visible for restoration");
 fresh=false;const auto stale=RegressionStateJson("fixture_2");Check(stale.find("\"tracking\":{\"valid\":false")!=std::string::npos,"stale tracking explicitly invalid");
 Check(stale.find("\"pose\":{\"valid\":false")!=std::string::npos,"stale tracking cannot authenticate gameplay pose");
 Check(RegressionStateJson("bad\ncommand").find("\"result\":87")!=std::string::npos,"injected/malformed request denied");
 Check(RegressionStateJson("").find("\"result\":87")!=std::string::npos,"missing token denied");
 if(argc>1&&std::string(argv[1])=="--json")std::cout<<first;else std::cout<<"regression_probe: correlation, JSON values and stale publication gates passed\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
