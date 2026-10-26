#include "preyvr/WeaponRigAlignment.h"

#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>

namespace preyvr::weaponrig {
namespace {
constexpr std::uintptr_t kBoneVtable = 0x1D212B8;
constexpr std::uintptr_t kSkinVtable = 0x1D1EDA8;
constexpr std::uintptr_t kWrenchVtable = 0x1E92F00;
constexpr std::uintptr_t kDisruptorVtable = 0x1E31290;
constexpr std::uintptr_t kCharacterBindingVtable = 0x1CB1328;
constexpr std::uintptr_t kCharacterVtable = 0x1D22200;
constexpr std::uintptr_t kManagerVtable = 0x1D22110;
constexpr std::uintptr_t kSkeletonVtable = 0x1D2A3E8;
constexpr unsigned kMaxJoints = 768, kMaxAttachments = 256;

bool ValidQ(const Quaternion& q)
{
    const float n = q.x*q.x + q.y*q.y + q.z*q.z + q.w*q.w;
    return std::isfinite(n) && n > 0.81f && n < 1.21f;
}
Quaternion Inverse(const Quaternion& q) { return {-q.x, -q.y, -q.z, q.w}; }

struct Reader {
    Memory memory;
    template<class T> bool Get(std::uintptr_t p, std::size_t offset, T& value) const {
        if (!memory.read || !p || offset > std::numeric_limits<std::uintptr_t>::max() - p ||
            sizeof(T) > std::numeric_limits<std::uintptr_t>::max() - (p + offset)) { return false; }
        return memory.read(memory.context, p + offset, &value, sizeof(T));
    }
    bool Is(std::uintptr_t p, std::uintptr_t expected) const {
        std::uintptr_t v = 0;
        return Get(p, 0, v) && v == expected;
    }
    bool Count(std::uintptr_t array, unsigned limit, unsigned& count) const {
        std::uint32_t raw = 0;
        if (array < 4 || !Get(array - 4, 0, raw)) { return false; }
        count = raw & 0x7fffffffu;
        return count <= limit;
    }
    bool String(std::uintptr_t p, char (&name)[128]) const {
        if (!p) { return false; }
        for (unsigned i = 0; i < sizeof(name); ++i) {
            if (!Get(p, i, name[i])) { return false; }
            if (!name[i]) { return i != 0; }
            // Asset helper names are ASCII. Refuse unsupported names, rather
            // than changing the engine's case-insensitive lookup semantics.
            if (static_cast<unsigned char>(name[i]) > 127) { return false; }
        }
        name[127] = 0;
        return false;
    }
    bool Rotation(std::uintptr_t p, std::size_t offset, Quaternion& q) const {
        return Get(p, offset, q) && ValidQ(q);
    }
    bool PoseRotation(std::uintptr_t array, unsigned count, int index, Quaternion& q) const {
        return index >= 0 && count<=kMaxJoints &&
            static_cast<unsigned>(index) < count && Rotation(array, index * 0x1Cull, q);
    }
    bool BindRotation(std::uintptr_t skeleton, int index, Quaternion& q) const {
        // Concrete embedded pose vtable 0x1D27228, +0x48 -> 0x87C6D0:
        // return *(this+0x18) + index*28. This is a raw slice, NOT a DynArray.
        // Count lives at embedded pose +8 (skeleton+0x20), not slice[-4].
        std::uintptr_t array=0;
        unsigned count=0;
        return index>=0 && Get(skeleton,0x20,count) && count<=kMaxJoints &&
            static_cast<unsigned>(index)<count && Get(skeleton,0x30,array) &&
            Rotation(array,index*0x1Cull,q);
    }
};

bool EqualName(const char* a, const char* b)
{
    for (unsigned i = 0; i < 128; ++i) {
        const auto lower = [](char c) { return c >= 'A' && c <= 'Z' ? c + ('a' - 'A') : c; };
        if (lower(a[i]) != lower(b[i])) { return false; }
        if (!a[i]) { return true; }
    }
    return false;
}

bool Skeleton(const Reader& r, std::uintptr_t base, std::uintptr_t character,
              std::uintptr_t& skeleton, std::uintptr_t& joints, unsigned& count)
{
    return r.Is(character, base + kCharacterVtable) && r.Get(character, 0x10, skeleton) &&
        r.Is(skeleton, base + kSkeletonVtable) && r.Get(skeleton, 8, joints) &&
        r.Count(joints, kMaxJoints, count) && count != 0;
}

bool Descendant(const Reader& r, std::uintptr_t joints, unsigned count, int socket, int wrist)
{
    if (wrist < 0 || static_cast<unsigned>(wrist) >= count) { return false; }
    for (unsigned step = 0; step < count; ++step) {
        if (socket < 0 || static_cast<unsigned>(socket) >= count) { return false; }
        if (socket == wrist) { return true; }
        std::int16_t parent = -1;
        if (!r.Get(joints, socket * 0xA8ull + 0x18, parent)) { return false; }
        socket = parent;
    }
    return false; // cyclic or detached hierarchy
}

bool NoSimulation(const Reader& r, std::uintptr_t attachment)
{
    std::uint8_t simulation = 0, redirect = 0;
    return r.Get(attachment, 0x30, simulation) && r.Get(attachment, 0x33, redirect) &&
        !simulation && !redirect;
}
} // namespace

Status ReadDrawBarrel(const Memory& memory,std::uintptr_t base,const RigIdentity& owner,
                     std::uintptr_t drawnCharacter,std::uintptr_t renderBinding,
                     const float m[12],DrawBarrel& out)
{
    out={};const Reader r{memory};
    if(!base||base>std::numeric_limits<std::uintptr_t>::max()-0x2000000||!m||!owner.generation||!owner.itemId||!owner.weapon||!owner.character||
       !owner.attachment||!owner.binding||renderBinding!=owner.binding)return Status::invalidOwner;
    std::uintptr_t mount=0,binding=0,manager=0,parent=0,child=0;
    if(!r.Get(owner.weapon,0x2B0,mount)||mount!=owner.attachment||!r.Is(mount,base+kBoneVtable)||
       !r.Get(mount,0x20,binding)||binding!=owner.binding||!r.Is(binding,base+kCharacterBindingVtable)||
       !r.Get(mount,0x28,manager)||!r.Is(manager,base+kManagerVtable)||!r.Get(manager,0x18,parent)||parent!=owner.character||
       !r.Get(binding,8,child)||child>std::numeric_limits<std::uintptr_t>::max()-0x40||
       child!=drawnCharacter||child==parent||!r.Is(child,base+kCharacterVtable))return Status::invalidOwner;
    if(!NoSimulation(r,mount))return Status::simulatedMount;
    std::uintptr_t helpers=0,namePointer=0;unsigned count=0;char wanted[128]{};
    const auto wm=child+0x18;
    if(!r.Is(wm,base+kManagerVtable)||!r.Get(wm,0x18,parent)||parent!=child||
       !r.Get(wm,0x20,helpers)||!r.Count(helpers,kMaxAttachments,count)||
       !r.Get(owner.weapon,0x2F0,namePointer)||!r.String(namePointer,wanted))return Status::missingHelper;
    if(r.Is(owner.weapon,base+kDisruptorVtable))std::memcpy(wanted,"fx_muzzle",sizeof("fx_muzzle"));
    for(unsigned n=0;n<count;++n){
        std::uintptr_t helper=0,p=0;char name[128]{};
        if(!r.Get(helpers,n*8ull,helper))return Status::unsupportedHelper;
        const bool bone=r.Is(helper,base+kBoneVtable),skin=r.Is(helper,base+kSkinVtable);
        if((!bone&&!skin)||!r.Get(helper,skin?0x18:0x10,p)||!r.String(p,name))return Status::unsupportedHelper;
        if(!EqualName(wanted,name))continue;
        if(!bone||!NoSimulation(r,helper)||!r.Get(helper,0x28,p)||p!=wm)return Status::unsupportedHelper;
        Quaternion q{};Vec3 t{};
        // Steam concrete +0x68 -> 0x822C80 returns this+0x130. The
        // ProjectAttachment writer 0x7A2C20 bakes the extra transform here.
        // Applying +0x14C again would double the adjustment.
        if(!r.Rotation(helper,0x130,q)||!r.Get(helper,0x140,t))return Status::invalidBasis;
        for(int k=0;k<12;++k)if(!std::isfinite(m[k]))return Status::invalidBasis;
        const float determinant=m[0]*(m[5]*m[10]-m[6]*m[9])-m[1]*(m[4]*m[10]-m[6]*m[8])+m[2]*(m[4]*m[9]-m[5]*m[8]);
        if(!std::isfinite(determinant)||std::fabs(determinant)<1e-6f)return Status::invalidBasis;
        if(!std::isfinite(t.x)||!std::isfinite(t.y)||!std::isfinite(t.z))return Status::invalidBasis;
        const auto transform=[&](Vec3 v){return Vec3{m[0]*v.x+m[1]*v.y+m[2]*v.z,
            m[4]*v.x+m[5]*v.y+m[6]*v.z,m[8]*v.x+m[9]*v.y+m[10]*v.z};};
        Vec3 axis=transform(Rotate(q,{0,1,0}));const float length=std::sqrt(axis.x*axis.x+axis.y*axis.y+axis.z*axis.z);
        if(!std::isfinite(length)||length<.001f||length>1000.f)return Status::invalidBasis;
        Vec3 position=transform(t);position.x+=m[3];position.y+=m[7];position.z+=m[11];
        if(!std::isfinite(position.x)||!std::isfinite(position.y)||!std::isfinite(position.z))return Status::invalidBasis;
        out={position,{axis.x/length,axis.y/length,axis.z/length},child,helper};return Status::ready;
    }
    return Status::missingHelper;
}

Status ReadBasis(const Memory& memory, std::uintptr_t moduleBase,
                 const RigIdentity& owner, std::uintptr_t absolutePose,
                 unsigned absoluteCount, int wristJoint, Basis& out)
{
    out = {};
    const Reader r{memory};
    if (!moduleBase || moduleBase > std::numeric_limits<std::uintptr_t>::max() - 0x2000000 ||
        !owner.generation || !owner.itemId || !owner.weapon || !owner.attachment || !owner.binding ||
        !owner.character) { return Status::invalidOwner; }
    std::uintptr_t mount = 0, binding = 0, manager = 0, character = 0;
    if (!r.Get(owner.weapon, 0x2B0, mount) || mount != owner.attachment ||
        !r.Is(mount, moduleBase + kBoneVtable) || !r.Get(mount, 0x20, binding) ||
        binding != owner.binding || !r.Get(mount, 0x28, manager) ||
        !r.Is(manager, moduleBase + kManagerVtable) || !r.Get(manager, 0x18, character) ||
        character != owner.character) { return Status::invalidOwner; }
    if (!r.Is(binding, moduleBase + kCharacterBindingVtable)) { return Status::unsupportedBinding; }
    if (!NoSimulation(r, mount)) { return Status::simulatedMount; }
    std::uintptr_t skeleton = 0, joints = 0, bindPose = 0;
    unsigned count = 0;
    if (!Skeleton(r, moduleBase, character, skeleton, joints, count) ||
        !r.Get(skeleton, 0x30, bindPose)) { return Status::invalidSkeleton; }
    Basis candidate{};
    if (!r.Get(mount, 0x15C, candidate.socketJoint)) { return Status::invalidMount; }
    if (!Descendant(r, joints, count, candidate.socketJoint, wristJoint)) { return Status::unrelatedSocket; }
    Quaternion wrist{}, socket{}, bind{}, absoluteDefault{}, extra{};
    if (!r.PoseRotation(absolutePose, absoluteCount, wristJoint, wrist) ||
        !r.PoseRotation(absolutePose, absoluteCount, candidate.socketJoint, socket) ||
        !r.BindRotation(skeleton, candidate.socketJoint, bind) ||
        !r.Rotation(mount, 0x114, absoluteDefault) || !r.Rotation(mount, 0x14C, extra)) {
        return Status::invalidMount;
    }
    // The consumer reads J * relativeDefault * K. ProjectAttachment rebuilds
    // relativeDefault = inverse(B) * A only while projected bit 0x4000 is clear.
    // With the bit set, use the field the consumer will actually read, including
    // any native adjustment made since projection.
    std::uint32_t flags = 0;
    if (!r.Get(mount, 8, flags)) { return Status::invalidMount; }
    Quaternion relativeDefault = Multiply(Inverse(bind), absoluteDefault);
    if ((flags & 0x4000u) && !r.Rotation(mount, 0xF8, relativeDefault)) { return Status::invalidMount; }
    candidate.weaponInWrist = Multiply(Multiply(Multiply(
        Inverse(wrist), socket), relativeDefault), extra);

    std::uintptr_t weaponCharacter = 0, weaponSkeleton = 0, weaponJoints = 0;
    unsigned weaponCount = 0;
    if (!r.Get(binding, 8, weaponCharacter) || weaponCharacter == character ||
        !Skeleton(r, moduleBase, weaponCharacter, weaponSkeleton, weaponJoints, weaponCount)) {
        return Status::invalidSkeleton;
    }
    const std::uintptr_t weaponManager = weaponCharacter + 0x18;
    std::uintptr_t managerOwner = 0, helpers = 0, helperName = 0;
    unsigned helperCount = 0;
    if (!r.Is(weaponManager, moduleBase + kManagerVtable) ||
        !r.Get(weaponManager, 0x18, managerOwner) || managerOwner != weaponCharacter ||
        !r.Get(weaponManager, 0x20, helpers) || !r.Count(helpers, kMaxAttachments, helperCount) ||
        !r.Get(owner.weapon, 0x2F0, helperName)) {
        return Status::missingHelper;
    }
    // Live Steam wrench: concrete vtable 0x1E92F00, empty ammo helper,
    // identity root/cog bind rotations. It has no barrel to reconcile. Align
    // its authored model frame to the controller instead of capturing an
    // arbitrary equip angle, or refusing all positional hand motion.
    // This is an explicit melee presentation policy, not a fabricated muzzle.
    char first=0;
    if (r.Is(owner.weapon,moduleBase+kWrenchVtable) && r.Get(helperName,0,first) && !first) {
        candidate.barrelInWeapon = {};
        candidate.source = Source::wrenchModel;
        out=candidate;
        return Status::ready;
    }
    if (!r.String(helperName,candidate.helper)) { return Status::missingHelper; }
    // The Disruptor's positional "muzzle" is authored with +Y along +Z of
    // the visible weapon. Its fx_muzzle has the barrel-facing frame instead
    // (both default and published transforms measured in the loaded save).
    // Asset-specific presentation policy; the ammo position/name stays native.
    if(r.Is(owner.weapon,moduleBase+kDisruptorVtable)) {
        std::memcpy(candidate.helper,"fx_muzzle",sizeof("fx_muzzle"));
    }
    // Mirror native lookup precedence: attachment first, then skeleton joint.
    // Never fall through from an unsupported matching attachment to a joint.
    for (unsigned i = 0; i < helperCount; ++i) {
        std::uintptr_t helper = 0, namePointer = 0;
        char name[128]{};
        if (!r.Get(helpers, i * 8ull, helper)) { return Status::unsupportedHelper; }
        const bool bone=r.Is(helper,moduleBase+kBoneVtable);
        const bool skin=r.Is(helper,moduleBase+kSkinVtable);
        // Concrete +0x10 virtual getters: bone 0x8CE820 -> [this+0x10],
        // skin 0xE92610 -> [this+0x18]. An unrelated skin is not a refusal;
        // a matching skin still cannot supply the bone formula below.
        if ((!bone && !skin) || !r.Get(helper,skin?0x18:0x10,namePointer) ||
            !r.String(namePointer, name)) {
            return Status::unsupportedHelper;
        }
        if (!EqualName(candidate.helper, name)) { continue; }
        if (!bone) { return Status::unsupportedHelper; }
        std::uintptr_t helperManager = 0;
        int helperJoint = -1;
        if (!r.Get(helper, 0x28, helperManager) || helperManager != weaponManager ||
            !NoSimulation(r, helper) || !r.Get(helper, 0x15C, helperJoint) ||
            helperJoint < 0 || static_cast<unsigned>(helperJoint) >= weaponCount) {
            return Status::unsupportedHelper;
        }
        Quaternion authored{}, helperExtra{};
        if (!r.Rotation(helper, 0x114, authored) || !r.Rotation(helper, 0x14C, helperExtra)) {
            return Status::invalidBasis;
        }
        candidate.barrelInWeapon = Multiply(authored, helperExtra);
        candidate.source = Source::attachmentDefault;
        out = candidate;
        return Status::ready;
    }
    for (unsigned i = 0; i < weaponCount; ++i) {
        std::uintptr_t namePointer = 0;
        char name[128]{};
        if (!r.Get(weaponJoints, i * 0xA8ull, namePointer) || !r.String(namePointer, name)) {
            return Status::missingHelper;
        }
        if (!EqualName(candidate.helper, name)) { continue; }
        std::uintptr_t weaponBind = 0;
        if (!r.Get(weaponSkeleton, 0x30, weaponBind) ||
                !r.BindRotation(weaponSkeleton, static_cast<int>(i), candidate.barrelInWeapon)) {
            return Status::invalidBasis;
        }
        candidate.source = Source::jointBind;
        out = candidate;
        return Status::ready;
    }
    return Status::missingHelper;
}

bool SolveWrist(const Quaternion& characterWorld, const Quaternion& aimWorld,
                const Basis& basis, Quaternion& wristModel)
{
    if (basis.source == Source::none || !ValidQ(characterWorld) || !ValidQ(aimWorld) ||
        !ValidQ(basis.weaponInWrist) || !ValidQ(basis.barrelInWeapon)) { return false; }
    wristModel = Multiply(Multiply(Multiply(Inverse(characterWorld), aimWorld),
                                   Inverse(basis.barrelInWeapon)), Inverse(basis.weaponInWrist));
    return true;
}

bool ReadContactGeometry(const Memory& memory,std::uintptr_t base,const RigIdentity& owner,
                         std::uintptr_t absolute,unsigned count,int wristJoint,ContactGeometry& out)
{
    out={};Basis basis{};
    if(ReadBasis(memory,base,owner,absolute,count,wristJoint,basis)!=Status::ready)return false;
    const Reader r{memory};
    std::uintptr_t skeleton=0,bindArray=0,weaponCharacter=0;
    Pose wrist{},socket{},bind{},authored{},relative{},extra{};
    std::uint32_t flags=0;
    auto finite=[](Vec3 v){return std::isfinite(v.x)&&std::isfinite(v.y)&&std::isfinite(v.z);};
    auto pose=[&](std::uintptr_t p,std::size_t offset,Pose& value){
        return r.Get(p,offset,value)&&ValidQ(value.orientation)&&finite(value.position);
    };
    auto inverse=[](Pose p){const auto q=Inverse(p.orientation);return Pose{q,Rotate(q,{-p.position.x,-p.position.y,-p.position.z})};};
    if(!r.Get(owner.character,0x10,skeleton)||!r.Get(skeleton,0x30,bindArray)||
       !pose(absolute,wristJoint*0x1Cull,wrist)||!pose(absolute,basis.socketJoint*0x1Cull,socket)||
       !pose(bindArray,basis.socketJoint*0x1Cull,bind)||!pose(owner.attachment,0x114,authored)||
       !r.Rotation(owner.attachment,0x14c,extra.orientation)||!r.Get(owner.attachment,8,flags))return false;
    relative=Compose(inverse(bind),authored);
    if((flags&0x4000u)&&!pose(owner.attachment,0xf8,relative))return false;
    ContactGeometry candidate{};
    candidate.weaponInWrist=Compose(Compose(Compose(inverse(wrist),socket),relative),extra);
    if(!r.Get(owner.binding,8,weaponCharacter)||!r.Is(weaponCharacter,base+kCharacterVtable)||
       !r.Get(weaponCharacter,0x9f0,candidate.minimum)||!r.Get(weaponCharacter,0x9fc,candidate.maximum))return false;
    const auto lo=candidate.minimum,hi=candidate.maximum;
    if(!finite(lo)||!finite(hi)||lo.x>hi.x||lo.y>hi.y||lo.z>hi.z)return false;
    const float extent=std::sqrt((hi.x-lo.x)*(hi.x-lo.x)+(hi.y-lo.y)*(hi.y-lo.y)+(hi.z-lo.z)*(hi.z-lo.z));
    if(extent<.03f||extent>1.8f||std::fabs(lo.x)>2||std::fabs(lo.y)>2||std::fabs(lo.z)>2||
       std::fabs(hi.x)>2||std::fabs(hi.y)>2||std::fabs(hi.z)>2)return false;
    candidate.wrench=basis.source==Source::wrenchModel;out=candidate;return true;
}

bool ListWeaponFrames(const Memory& memory, std::uintptr_t base, const RigIdentity& owner, HelperInfo* out,
                      unsigned capacity, unsigned& count, Vec3& minimum, Vec3& maximum)
{
    count = 0;
    const Reader r{memory};
    std::uintptr_t weaponCharacter = 0, skeleton = 0, joints = 0, helpers = 0, bindArray = 0;
    unsigned jointCount = 0, helperCount = 0;
    if (!owner.binding || !r.Get(owner.binding, 8, weaponCharacter) ||
        !Skeleton(r, base, weaponCharacter, skeleton, joints, jointCount)) { return false; }
    r.Get(weaponCharacter, 0x9f0, minimum);
    r.Get(weaponCharacter, 0x9fc, maximum);
    const std::uintptr_t manager = weaponCharacter + 0x18;
    if (r.Is(manager, base + kManagerVtable) && r.Get(manager, 0x20, helpers) &&
        r.Count(helpers, kMaxAttachments, helperCount)) {
        for (unsigned i = 0; i < helperCount && count < capacity; ++i) {
            std::uintptr_t helper = 0, namePointer = 0;
            char name[128]{};
            if (!r.Get(helpers, i * 8ull, helper)) { break; }
            const bool bone = r.Is(helper, base + kBoneVtable);
            const bool skin = r.Is(helper, base + kSkinVtable);
            if ((!bone && !skin) || !r.Get(helper, skin ? 0x18 : 0x10, namePointer) ||
                !r.String(namePointer, name)) { continue; }
            HelperInfo& info = out[count];
            std::memcpy(info.name, name, sizeof(info.name) - 1);
            info.bone = bone;
            if (bone) { r.Get(helper, 0x114, info.frame); }
            ++count;
        }
    }
    if (r.Get(skeleton, 0x30, bindArray)) {
        for (unsigned i = 0; i < jointCount && count < capacity; ++i) {
            std::uintptr_t namePointer = 0;
            char name[128]{};
            if (!r.Get(joints, i * 0xA8ull, namePointer) || !r.String(namePointer, name)) { continue; }
            HelperInfo& info = out[count];
            std::memcpy(info.name, name, sizeof(info.name) - 1);
            info.joint = true;
            r.Get(bindArray, i * 0x1Cull, info.frame);
            ++count;
        }
    }
    return true;
}

const char* SourceName(Source source)
{
    switch (source) {
    case Source::attachmentDefault: return "attachment_default";
    case Source::jointBind: return "joint_bind";
    case Source::wrenchModel: return "wrench_model";
    default: return "none";
    }
}
const char* StatusName(Status status)
{
    switch (status) {
    case Status::ready: return "basis_ready";
    case Status::applied: return "applied";
    case Status::disabled: return "disabled";
    case Status::noSample: return "no_sample";
    case Status::invalidOwner: return "invalid_owner";
    case Status::unsupportedBinding: return "unsupported_binding";
    case Status::invalidSkeleton: return "invalid_skeleton";
    case Status::invalidMount: return "invalid_mount";
    case Status::simulatedMount: return "simulated_mount";
    case Status::unrelatedSocket: return "unrelated_socket";
    case Status::missingHelper: return "missing_helper";
    case Status::unsupportedHelper: return "unsupported_helper";
    case Status::invalidBasis: return "invalid_basis";
    case Status::staleAim: return "stale_aim";
    case Status::writeFailed: return "write_failed";
    }
    return "unknown";
}
} // namespace preyvr::weaponrig
