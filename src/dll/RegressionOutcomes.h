#pragma once
#include "preyvr/VrMath.h"
#include <cstdint>
#include <string_view>
#include <windows.h>
namespace preyvr::dll {
enum class OutcomeMovie:unsigned {none,pause,pda};
inline bool PdaPageMatches(std::string_view tab,std::string_view opened,int index=-1,std::string_view clip={}){
    // AbilitiesTab has no tabNameArray. Its sole selected clip is skills_mc;
    // Abilities::openPage writes ABILITIES. Do not accept other missing names.
    if(tab.empty()&&index==0&&clip=="skills_mc"&&opened=="ABILITIES")return true;
    // Native tab IDs omit spaces used by the opened page's display name.
    std::size_t a=0,b=0;bool any=false;
    while(true){
        while(a<tab.size()&&tab[a]==' ')++a;
        while(b<opened.size()&&opened[b]==' ')++b;
        if(a==tab.size()||b==opened.size())return a==tab.size()&&b==opened.size()&&any;
        if(tab[a++]!=opened[b++])return false;
        any=true;
    }
}
struct UiOutcome {
    bool valid=false,open=false,enabled=false;
    int index=-1,count=0;
    char content[96]{};
    char selection[96]{};
    bool selectionIsClip=false;
    std::uintptr_t root=0;
    std::uint64_t serial=0,stampNs=0,modalEpoch=0,observationGeneration=0;
};
struct WeaponDrawOutcome {
    bool valid=false;
    std::uint64_t serial=0,stampNs=0,owner=0,reference=0,trackingEpoch=0,aimSequence=0,observationGeneration=0;
    std::uintptr_t character=0,binding=0,helper=0;
    Vec3 direction{},aimDirection{},muzzle{};
    float angleDegrees=0;
};
DWORD SetRegressionObservation(unsigned enabled); // atomic request; installs only in main-thread drain
bool RegressionObservationEnabled();
void PrepareRegressionObservation(); // main CSystem::Render drain only
void ObserveUiOutcome(void* root,OutcomeMovie movie); // native movie display scope only
bool PrepareWeaponDrawOutcome(void* character,void* params,const float* matrix,WeaponDrawOutcome& out);
void CompleteWeaponDrawOutcome(WeaponDrawOutcome out); // original RenderCHR returned
bool ReadUiOutcome(OutcomeMovie movie,UiOutcome& out);
bool ReadWeaponDrawOutcome(WeaponDrawOutcome& out);
}
