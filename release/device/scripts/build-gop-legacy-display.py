#!/usr/bin/env python3
"""Bind an owned concrete backend to the unchanged original Legacy lifecycle."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/native-legacy-display';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'kits/XnuPrelink'))
from native_prelink import macho,backed_offset,exports
def run(cmd,**kw):return subprocess.check_output([str(x) for x in cmd],timeout=90,**kw)
def require(v,why):
    if not v:raise SystemExit(why)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def late_stage(src,dst,symbol):
    """Disable automatic C++ registration without corrupting a Mach-O object.

    A relocatable Mach-O uses S_MOD_INIT_FUNC_POINTERS to make ld collect the
    constructor pointer.  Keep the section bytes, relocation and every file
    offset intact, but turn that section into ordinary data and export the
    initializer for the board probe's explicit preModLoad/postModLoad call.
    """
    data=bytearray(Path(src).read_bytes())
    require(len(data)>=32 and struct.unpack_from('<I',data,0)[0]==0xfeedfacf,
            f'Late staging requires a 64-bit Mach-O object: {src}')
    ncmds=struct.unpack_from('<I',data,16)[0]
    off=32;symtab=None;section=None
    for _ in range(ncmds):
        cmd,size=struct.unpack_from('<II',data,off)
        require(size>=8 and off+size<=len(data),'Malformed Mach-O load command')
        if cmd==0x19: # LC_SEGMENT_64; MH_OBJECT keeps the segment command name empty.
            nsects=struct.unpack_from('<I',data,off+64)[0]
            for index in range(nsects):
                at=off+72+80*index
                sect=data[at:at+16].rstrip(b'\0')
                seg=data[at+16:at+32].rstrip(b'\0')
                if (seg,sect)==(b'__DATA',b'__mod_init_func'):
                    require(section is None,'More than one __DATA,__mod_init_func section')
                    section=at
        elif cmd==0x2: # LC_SYMTAB
            symtab=off
        off+=size
    require(section is not None,'Missing __DATA,__mod_init_func section')
    require(symtab is not None,'Missing LC_SYMTAB')
    flags=struct.unpack_from('<I',data,section+64)[0]
    require((flags&0xff)==0x9,'Initializer section is not S_MOD_INIT_FUNC_POINTERS')
    name=b'__late_init'
    data[section:section+16]=name+b'\0'*(16-len(name))
    struct.pack_into('<I',data,section+64,flags&~0xff) # S_REGULAR
    symoff,nsyms,stroff,strsize=struct.unpack_from('<IIII',data,symtab+8)
    strings=data[stroff:stroff+strsize];found=False
    for index in range(nsyms):
        at=symoff+index*16
        strx,kind=struct.unpack_from('<IB',data,at)
        end=strings.find(b'\0',strx)
        if end>=0 and strings[strx:end].decode(errors='replace')==symbol:
            data[at+4]=kind|1 # N_EXT
            found=True
    require(found,f'Initializer symbol not found: {symbol}')
    Path(dst).write_bytes(data)
print(run(['python3',ROOT/'scripts/audit-mobile-graphics-legacy.py'],text=True),end='')
audit=json.loads((ROOT/'build/display-analysis/mobile-graphics-legacy-abi.json').read_text())
pure=audit['abstract_slots'];methods=audit['methods']
header='''// SPDX-License-Identifier: BSD-2-Clause-Patent
// Opaque ABI storage for the exact original class, not source-level access
// to its private fields. The actual original metadata supplies its full
// Framebuffer/Service/IOService ancestry. Only qualified base prototypes may
// be called from source; opaque entries are original dispatch targets only.
#pragma once
#include <IOKit/IOService.h>
#include <libkern/libkern.h>
struct OriginalLegacySwapRequest;
struct OriginalLegacyStateRequest;
class IOMobileFramebufferLegacy : public IOService {
 OSDeclareAbstractStructors(IOMobileFramebufferLegacy)
 unsigned char originalPrivate[0x18a0-sizeof(IOService)];
public:
 // Both fields are qualified by the complete original slot-249 getter.
 // This modifies this object's own mode state, never a vtable or executable.
 void installBootDimensions(uint32_t width,uint32_t height) {
  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this)+5808)=width;
  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this)+5812)=height;
 }
 const OriginalLegacySwapRequest *pendingSwapRequest() const {
  const OriginalLegacySwapRequest *request=nullptr;
  memcpy(&request,reinterpret_cast<const unsigned char *>(this)+5480,sizeof(request));return request;
 }
 // The real normal scanout backend removes its pending head before calling
 // slot 295. Slot 312 is a discard path (terminal state 8), not presentation.
 // The queue is a tail queue (head at +5480, tail pointer at +5488, each request's next at +2960 and previous-link at +2968): taking the head
 // moves the next request, if a client already queued one behind it (int-132: swap 3 arrived during swap 2's GPU copy and the old
 // single-entry form refused to retire swap 2, so every wait on it stayed busy), up to the head. The original queue's reference
 // moves to the current-swap slot for the original completion body.
 bool activateOnlyPendingSwap(const OriginalLegacySwapRequest *request) {
  auto self=reinterpret_cast<unsigned char *>(this);
  auto bytes=reinterpret_cast<const unsigned char *>(request);
  const void *current=nullptr,*head=nullptr,*tail=nullptr,*next=nullptr,*previous=nullptr;
  memcpy(&current,self+5472,8);memcpy(&head,self+5480,8);memcpy(&tail,self+5488,8);
  if(!request || current || head!=request)return false;
  memcpy(&next,bytes+2960,8);memcpy(&previous,bytes+2968,8);
  if(previous!=self+5480)return false;
  if(next) {
   const void *link=self+5480;
   memcpy(const_cast<unsigned char *>(reinterpret_cast<const unsigned char *>(next))+2968,&link,8);
  } else if(tail!=bytes+2960)return false;
  memcpy(self+5472,&request,8);
  if(next) {memcpy(self+5480,&next,8);}
  else {const void *empty=nullptr,*emptyTail=self+5480;memcpy(self+5480,&empty,8);memcpy(self+5488,&emptyTail,8);}
  return true;
 }
 void free() override;
 bool init(OSDictionary *properties=nullptr) override;
 IOReturn setProperties(OSObject *) override;
 void systemWillShutdown(IOOptionBits) override;
 IOService *probe(IOService *,SInt32 *) override;
 bool start(IOService *) override;
 void stop(IOService *) override;
 IOWorkLoop *getWorkLoop() const override;
 IOReturn newUserClient(task_t,void *,UInt32,IOUserClient **) override;
 IOReturn setPowerState(unsigned long,IOService *) override;
'''
for i in range(168,358):
    if i==184:header+=' virtual bool isMainDisplay();\n'
    elif i==188:header+=' virtual IOReturn getDotPitch(uint32_t *);\n'
    elif i==213:header+=' virtual IOReturn supportedFrameInfo(uint32_t,uint32_t *,char *,uint32_t *)=0;\n'
    elif i==249:header+=' virtual void getDisplayDimensions(uint32_t *,uint32_t *);\n'
    elif i==290:header+=' virtual void kickSwapQueue();\n'
    elif i==296:header+=' virtual bool validateSwap(const OriginalLegacySwapRequest *);\n'
    elif i==295:header+=' virtual void completeCurrentSwap();\n'
    elif i==337:header+=' virtual IOReturn collectCompletionReports(uint32_t,void *,uint32_t *,uint32_t)=0;\n'
    elif i==288:header+=' virtual bool startHardware();\n'
    elif i==301:header+=' virtual bool getRefreshAttributes(uint64_t *,bool);\n'
    elif i==354:header+=' virtual int applyStateRequest(OriginalLegacyStateRequest *,bool);\n'
    elif i in pure:header+=f' virtual __attribute__((noreturn)) void opaque{i}()=0;\n'
    else:header+=f' virtual __attribute__((deprecated("Unclassified ABI: never call from source"))) void opaque{i}();\n'
header+='};\nstatic_assert(sizeof(IOMobileFramebufferLegacy)==0x18a0,"Actual original instance extent");\n'

# The swap request's field offsets belong to the original request ABI, so the board supplies
# them with the class shape: the component reads them and never defines them.
header += ('enum : unsigned {kRequestSurfaces = 2624, kRequestMasks = 792, kRequestRect0 = 17,\n'
           '                  kRequestRect1 = 81, kRequestOptions = 804, kRequestDims = 816};\n')
header += ('#define NATIVE_LEGACY_LEAVES(LEAF) ' + ' '.join('LEAF(%d)' % i for i in pure if i not in (213, 337)) + '\n')
header += ('enum : unsigned {kLegacyStateRequested = 5836, kLegacyStatePowered = 5840};\n'
           '// Slot 354, the original display state setter. What the original body at 0xfffffff0057970cc\n'
           '// reads is fixed: a word at 0 and one at 4 for display +5836, a word at 8 and one at 12 for\n'
           '// +5840 (each store gated on the first word of its pair and skipped when the old value is\n'
           '// equal), and the byte at 16, tested with eor #1. That is the first 17 bytes, and getting\n'
           '// them right is what makes the call work.\n'
           '// The size below is NOT read out of the original: it is the 28 bytes that\n'
           '// {1,0,0,1,1,{}} initialises, i.e. 17 rounded to the alignment chosen for the struct.\n'
           '// The original never indexes past 16, so the padding is only there to give the object a\n'
           '// defined size. The assert below locks that decision against a later edit; it does not\n'
           '// prove the original ABI is 28 bytes, and it must not be quoted as if it did.\n'
           'struct OriginalLegacyStateRequest {\n'
           '  uint32_t skipRequested, requested, skipPowered, powered;\n'
           '  uint8_t changed, pad[11];\n'
           '};\n'
           'static_assert(sizeof(OriginalLegacyStateRequest) == 28,\n'
           '              "the size this port chose: the original indexes the first 17 bytes only");\n')
header += ('enum : unsigned {kLegacyVsyncClients = 5592,\n'
           '                 kRequestBytes = kRequestSurfaces + 4 * sizeof(void *)};\n'
           '// The request is read as bytes at the offsets above, so its size is derived from the\n'
           '// highest of them rather than written down.\n'
           'struct OriginalLegacySwapRequest { unsigned char bytes[kRequestBytes]; };\n'
           'static_assert(sizeof(OriginalLegacySwapRequest) >= kRequestSurfaces + 32,\n'
           '              "the declared blob must cover the highest offset the component reads");\n')
# The header is a build input the compiler opens immediately after this line.

(OUT/'OriginalLegacyFramebufferABI.h').write_text(header)
print(run(['python3',ROOT/'scripts/build-arm-driver.py','NativeLegacyDisplay'],text=True),end='')
obj=OUT/'NativeLegacyDisplay.o';raw=obj.read_bytes();image=macho(raw)
st=next(p for c,p,_ in image['commands'] if c==2);sy,count,strings,_=struct.unpack_from('<4I',raw,st+8);symbols=[]
for i in range(count):
    ix,kind,section,_,va=struct.unpack_from('<IBBHQ',raw,sy+i*16)
    symbols.append((raw[strings+ix:raw.index(b'\0',strings+ix)].decode(),va,kind))
vtable=next(va for name,va,_ in symbols if name=='__ZTV19NativeLegacyDisplay');relocations={}
for segment in image['segments']:
    for sec in segment['sections']:
        if sec['va']<=vtable<sec['va']+sec['size']:
            ro,rc=struct.unpack_from('<2I',raw,sec['command_offset']+56)
            for i in range(rc):
                offset,bits=struct.unpack_from('<2I',raw,ro+i*8)
                if bits>>27&1 and bits>>28==0 and bits>>25&3==3:relocations[sec['va']+offset]=symbols[bits&0xffffff][0]
compiled=[relocations.get(vtable+16+i*8) for i in range(358)]
require(all(compiled) and vtable+16+358*8 not in relocations,'Exact owned 358-entry vtable')
candidate=ROOT/'build/xnu-prelink/native-owner-mobile-graphics-candidate.macho'
if not candidate.exists():  # pruned: same fallback as scripts/audit-mobile-graphics-legacy.py (identical original family executable)
    later=sorted((ROOT/'build/xnu-prelink').glob('native-owner-ufs-cpu-desktop-*-candidate.macho'),key=lambda f:f.stat().st_mtime)
    require(later,'No reference candidate available');candidate=later[-1]
old=candidate.read_bytes();old_image=macho(old)
names={n:v for v,group in exports(old,old_image).items() for n in group}
def read(va,n):
    at=backed_offset(old_image['segments'],va,n,len(old));return old[at:at+n]
bindings={'__ZN25IOMobileFramebufferLegacyC2EPK11OSMetaClass':0xfffffff0057865cc,
          '__ZN25IOMobileFramebufferLegacyD2Ev':0xfffffff005786618,
          '__ZN25IOMobileFramebufferLegacy10gMetaClassE':0xfffffff006b35940,
          '__ZTV25IOMobileFramebufferLegacy':int(audit['legacy_vptr'],16)-16}
owned=[];native=[]
for i,name in enumerate(compiled):
    expected=int(methods[i]['address'],16)
    if name.startswith(('__ZN19NativeLegacyDisplay','__ZNK19NativeLegacyDisplay')):
        owned.append(i);require(i in (0,1,7,14,84,86,87,141,155,184,188,288,290,296,301) or i in pure,'Only qualified own methods and guarded leaves override')
    elif '25IOMobileFramebufferLegacy' in name:
        require(i not in pure,'No unresolved original abstract backend target');bindings[name]=expected
    else:
        require(i<168 and names.get(name)==expected,'Actual inherited native base symbol '+str(i));native.append(i)
require(owned==sorted([0,1,7,14,84,86,87,141,155,184,188,288,290,296,301]+pure),'Exact owned method set')
undefined={n for n,_,k in symbols if k==1 and 'IOMobileFramebufferLegacy' in n}
require(undefined==set(bindings),'All and only actual original-class imports qualified')
# Exact original IOSurface getters, independently observed through the real
# original swap request. These aliases call original code; no object layout
# is substituted and no original method/vtable is patched.
for name,address,field,wide in [
    ('descriptor',0xfffffff004b9ead0,48,True),('width',0xfffffff004b9ebbc,88,True),
    ('height',0xfffffff004b9ebc4,96,True),('stride',0xfffffff004b9ebd4,104,True),
    ('allocation',0xfffffff004b9ebfc,144,True),('format',0xfffffff004b9ebac,128,False),
    ('planes',0xfffffff004b9ebf4,152,False)]:
    expected=(0xf9400000 if wide else 0xb9400000)|((field//(8 if wide else 4))<<10)
    require(read(address,8)==struct.pack('<2I',expected,0xd65f03c0),'Exact original surface getter '+name)
    bindings['_native_legacy_surface_'+name]=address
# The original display-refresh notification sender (self, timestamp, continuous host time, frame interval): it sends the six-word
# vsync message (type 5) to every client entry queued at +5592, the tail queue that selector 72's registration (slot 208) fills at
# +5512 + type*16. The platform subclass that normally calls it on each panel vblank is not part of this port.
require(read(0xfffffff005796720,16)==bytes.fromhex('ff0302d1fd7b07a9fdc30191a0831ff8') and
        read(0xfffffff005796830,4)==bytes.fromhex('08ed4af9') and
        read(0xfffffff00579685c,16)==bytes.fromhex('e2230091c3008052240080521684ff97') and
        read(0xfffffff005795fbc,4)==bytes.fromhex('0ab182d2'),
        'Original vsync sender, its +5592 queue and six-word drop-allowed async send')
bindings['_native_legacy_vsync_notify']=0xfffffff005796720
# Slot 301 fills the six refresh words that setDisplayRefreshProperties publishes as IOMFBDisplayRefresh (minimum interval, its mach
# time, maximum interval, its mach time, step, its mach time; intervals in 32.32 seconds): the generic body fixes the minimum at
# 0x04444444 (1/60 s), and the render server paces its display timer by it.
require(int(methods[301]['address'],16)==0xfffffff00579ea5c and read(0xfffffff00579ea68,8)==bytes.fromhex('888888d28888a0f2') and
        read(0xfffffff00579ec54,4)==bytes.fromhex('08b544f9'),
        'Original slot-301 refresh words with the 1/60 s minimum, called by setDisplayRefreshProperties')
# setDisplayRefreshProperties itself (self): fills the six words through slot 301 and publishes them as IOMFBDisplayRefresh. Nothing in
# the family calls it (the platform subclass does), so without it the render server falls back to its own 1/60 s heartbeat.
require(read(0xfffffff00579ebb8,16)==bytes.fromhex('ff0302d1fd7b07a9fdc30191a0031ff8') and
        read(0xfffffff00579ed54,16)==bytes.fromhex('086540f90173ff90218c0c9100013fd6'),
        'Original setDisplayRefreshProperties publishing IOMFBDisplayRefresh through setProperty')
bindings['_native_legacy_set_refresh_properties']=0xfffffff00579ebb8
# Both protected destructors/constructors must follow the exact original chain.
def branch(pc):
    word=struct.unpack('<I',read(pc,4))[0];require(word&0xfc000000==0x94000000,'Actual protected base call')
    value=word&0x3ffffff;return pc+4*(value-(1<<26) if value&(1<<25) else value)
require(branch(0xfffffff0057865fc)==0xfffffff00577b510 and branch(0xfffffff005786630)==0xfffffff00577b55c,
        'Original protected Legacy C2/D2 really call their original Service bases')
# Actual caller passes only self at slot 288 and tests bit zero of w0.
require(read(0xfffffff005787ef8,16)==bytes.fromhex('080040f9088144f900013fd6e0000037'),
        'Original bool start_hardware() call and result check')
getter=int(methods[249]['address'],16)
for offset,field in [(0x30,5808),(0x58,5812)]:
    require(struct.unpack('<I',read(getter+offset,4))[0]==0xb9400000|((field//4)<<10)|(8<<5)|8,
            'Actual original width/height getter fields')
require(int(methods[295]['address'],16)==0xfffffff005795b88 and
        read(0xfffffff005795b98,16)==bytes.fromhex('e00740f9280080520101001272d3ff97'),
        'Actual original slot-295 passes true to the normal current completion body')
require(read(0xfffffff00578aa7c,24)==bytes.fromhex('080040f9084545f9030080d2e20303aa0400805200013fd6'),
        'Original completion calls optional report slot 337 with null outputs and zero limit')
require(read(0xfffffff005777e9c,16)==bytes.fromhex('080040f908e142f900013fd6c0000036'),
        'Original isMainDisplay dispatch uses only self and tests boolean bit zero')
asm=OUT/'original-bindings.S';asm.write_text(''.join(f'.globl {name}\n.set {name}, {va:#x}\n' for name,va in sorted(bindings.items())))
sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
run(['xcrun','clang','-target','arm64-apple-ios17.0','-isysroot',sdk,'-c',asm,'-o',OUT/'original-bindings.o'])
late=OUT/'NativeLegacyDisplay.late.o'
late_stage(obj,late,'__GLOBAL__sub_I_NativeLegacyDisplay.cpp')
def code(data,info):
    sec=next(s for g in info['segments'] for s in g['sections'] if s['name']=='__text');return data[sec['fileoff']:sec['fileoff']+sec['size']]
require(code(raw,image)==code(late.read_bytes(),macho(late.read_bytes())),'Only owned initializer section registration changes')
# The board probes (display, key store) are own-source files of this package. They are compiled from the
# same IOPlatformExpert record the generic driver used, with the warning set the official board script applies.
r=json.loads((ROOT/'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))
cmd=[];args=r['arguments'];i=0;source=ROOT/'kits/mrr_w29/LegacyDisplayProbe.cpp'
while i<len(args):
    value=args[i]
    if value==r['file']:cmd.append(str(source))
    elif value=='-o':cmd+=['-o',str(OUT/'LegacyDisplayProbe.o')];i+=1
    elif value=='-Xclang' and args[i+1].startswith('-W'):i+=1
    elif not value.startswith('-W'):cmd.append(value)
    i+=1
cmd+=['-Wall','-Wextra','-Werror','-Wno-unused-parameter','-Wno-unnecessary-virtual-specifier','-Wno-c99-designator','-Wno-reorder-init-list',
      '-Wno-deprecated-enum-enum-conversion','-I',str(ROOT/'.cache/xnu-work/osfmk')]
run(cmd,cwd=r['directory'])
probe=OUT/'LegacyDisplayProbe.o'

def compile_like_probe(src,obj,*extra):
    run([str(src) if str(arg)==str(source) else str(obj) if str(arg)==str(probe) else arg for arg in cmd]+list(extra),
        cwd=r['directory'])

def code(data,info):
    sec=next(s for g in info['segments'] for s in g['sections'] if s['name']=='__text')
    return data[sec['fileoff']:sec['fileoff']+sec['size']]

# AppleKeyStoreState is required by stock iPadOS user space. Carry the generic
# notification/state stand-in in the same force-loaded archive as the display.
print(run(['python3',ROOT/'scripts/build-arm-driver.py','NativeKeyStoreEvents'],text=True),end='')
keystore_source=ROOT/'kits/mrr_w29/KeyStoreProbe.cpp'
keystore_obj=OUT/'KeyStoreProbe.o'
compile_like_probe(keystore_source,keystore_obj)
key=ROOT/'build/apple-key-store-state'
keyevents=key/'NativeKeyStoreEvents.o'
keyevents_late=key/'NativeKeyStoreEvents.late.o'
late_stage(keyevents,keyevents_late,'__GLOBAL__sub_I_NativeKeyStoreEvents.cpp')
require(code(keyevents.read_bytes(),macho(keyevents.read_bytes()))==
        code(keyevents_late.read_bytes(),macho(keyevents_late.read_bytes())),
        'Owned key-store event-service instructions changed during late staging')

# MRR-W29 has two RT8555 controllers, not the LP8556 used by DBY-W09.
# Build only this board's service and GENI transport.
bl_source=ROOT/'kits/mrr_w29/MrrRt8555Backlight.cpp'
bl_obj=OUT/'MrrRt8555Backlight.o'
compile_like_probe(bl_source,bl_obj,'-Wno-missing-designated-field-initializers')
bl_probe_source=ROOT/'kits/mrr_w29/BacklightProbe.cpp'
bl_probe_obj=OUT/'BacklightProbe.o'
compile_like_probe(bl_probe_source,bl_probe_obj,'-Wno-missing-designated-field-initializers')
geni_source=ROOT/'kits/mrr_w29/GeniI2c.c'
geni_obj=OUT/'GeniI2c.o'
compile_like_probe(geni_source,geni_obj,'-Wno-missing-designated-field-initializers')
bl_late=OUT/'MrrRt8555Backlight.late.o'
late_stage(bl_obj,bl_late,'__GLOBAL__sub_I_MrrRt8555Backlight.cpp')
require(code(bl_obj.read_bytes(),macho(bl_obj.read_bytes()))==
        code(bl_late.read_bytes(),macho(bl_late.read_bytes())),
        'Owned MRR backlight instructions changed during late staging')

# The GOP presenter is the generic component; only its static registration is
# moved to the board-controlled late probe.
print(run(['python3',ROOT/'scripts/build-arm-driver.py','NativeGOPPresenter'],text=True),end='')
gop=ROOT/'build/native-gop-presenter'
gop_obj=gop/'NativeGOPPresenter.o'
gop_late=gop/'NativeGOPPresenter.late.o'
late_stage(gop_obj,gop_late,'__GLOBAL__sub_I_NativeGOPPresenter.cpp')
require(code(gop_obj.read_bytes(),macho(gop_obj.read_bytes()))==
        code(gop_late.read_bytes(),macho(gop_late.read_bytes())),
        'Owned GOP presenter instructions changed during late staging')

archive=OUT/'libNativeLegacyDisplay.late.a'
archive.unlink(missing_ok=True)
run(['llvm-ar','rcs',archive,late,OUT/'original-bindings.o',probe,gop_late,
     keystore_obj,keyevents_late,bl_late,bl_probe_obj,geni_obj])
sources=[ROOT/'drivers/GopFramebuffer/NativeLegacyDisplay.cpp',
         ROOT/'drivers/GopFramebuffer/NativeLegacyRequest.h',
         ROOT/'drivers/GopFramebuffer/NativeGOPPresenter.cpp',
         ROOT/'drivers/GopFramebuffer/NativeGOPWire.h',
         source,keystore_source,ROOT/'drivers/AppleKeyStoreState/NativeKeyStoreEvents.cpp',
         bl_source,bl_probe_source,geni_source]
(OUT/'build-report.json').write_text(json.dumps(dict(
    source_sha256={str(p.relative_to(ROOT)):sha(p) for p in sources},
    generated_abi_sha256=sha(OUT/'OriginalLegacyFramebufferABI.h'),
    original_candidate_sha256=sha(candidate),
    original_audit_sha256=sha(ROOT/'build/display-analysis/mobile-graphics-legacy-abi.json'),
    compiled_object_sha256=sha(obj),late_object_sha256=sha(late),
    archive_sha256=sha(archive),bindings={n:hex(v) for n,v in bindings.items()},
    virtual_entries=358,owned_entries=owned,inherited_native_entries=native,
    guarded_backend_leaves=[i for i in pure if i not in (213,337)],
    original_instructions_modified=False,driver_initialized=False,
    display_presented=False,desktop=False),indent=2)+'\n')
print('Built MRR-W29 Legacy GOP display, key-store state and dual-RT8555 backlight archive')
