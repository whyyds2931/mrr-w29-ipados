#!/usr/bin/env python3
"""Qualify an owned offline HID source against the unchanged target IOHIDDevice."""
import hashlib,json,struct,subprocess,sys
from pathlib import Path
from kernel_target import ARCH, IOS_VERSION
if ARCH != 'arm64' or IOS_VERSION.split('.')[0] != '17':
    raise SystemExit('The original HID ABI builder only supports arm64 iOS 17. '
                     'Use build-sheng-source-drivers.py for a source-interface compile audit; '
                     'its output still requires target-family linking and runtime qualification.')
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'build/mrr-touch';OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'kits/XnuPrelink'))
from native_prelink import macho,backed_offset,exports
sys.path.insert(0, str(Path(__file__).resolve().parent))
from kernel_target import TRIPLE

def run(cmd,**kw):return subprocess.check_output([str(x) for x in cmd],timeout=90,**kw)
def require(value,why):
    if not value:raise SystemExit(why)
# The original reference candidate (v9) is the exact pinned carrier. If it is gone (build products are pruned), any later candidate
# built from the same original components is accepted: it must match its own plan and carry the same original IOHIDFamily
# instruction hash; every instruction/ABI check below still runs against it.
V9_SHA='df5d6ebda4d0cb2faea663e6bb393e6e12fcf9f52a197ffd58e6f75274a076ab'
HID_TEXT_SHA='7e4c5104814f2e773d5be13d092dec53ee44ba5a61a81264b229780406e86b72'
p=ROOT/'build/xnu-prelink/native-owner-mobile-graphics-candidate.macho'
if not p.exists():
    later=sorted((ROOT/'build/xnu-prelink').glob('native-owner-ufs-cpu-desktop-*-candidate.macho'),key=lambda f:f.stat().st_mtime)
    require(later,'No reference candidate available')
    p=later[-1]
b=p.read_bytes();plan=json.loads(p.with_suffix('.json').read_text());m=macho(b)
require(hashlib.sha256(b).hexdigest()==plan['candidate_sha256'],'Reference candidate matches its plan')
require(plan['candidate_sha256']==V9_SHA or plan['original_executable_sha256']['com.apple.iokit.IOHIDFamily']==HID_TEXT_SHA,'Exact original HID reference candidate')
def read(a,n):
    at=backed_offset(m['segments'],a,n,len(b));return b[at:at+n]
names={n:a for a,ns in exports(b,m).items() for n in ns}
e=next(e for e in plan['extents'] if e['module']=='com.apple.iokit.IOHIDFamily' and e['segment']=='__TEXT_EXEC')
require(hashlib.sha256(read(e['va'],e['size'])).hexdigest()==plan['original_executable_sha256']['com.apple.iokit.IOHIDFamily'],'Complete original HID instructions unchanged')
vptr=0xfffffff005d045c0;methods=struct.unpack('<207Q',read(vptr,207*8))
base=struct.unpack('<168Q',read(names['__ZTV9IOService']+16,168*8))
changed=[i for i in range(168) if methods[i]!=base[i]]
require(changed==[0,1,7,12,14,21,23,76,81,82,86,87,91,92,93,101,132,140],'Exact original HID native-base overrides')
require([i for i,a in enumerate(methods) if a==names['___cxa_pure_virtual']]==[180] and all(methods) and read(vptr+207*8,24)==bytes(24),'Exact original 207-slot abstract device')
# Original C2 calls the actual native IOService C2 through its existing thunk;
# its own vptr store and D2 tail-call remain unchanged.
require(read(0xfffffff004ad94f8,0x20)==bytes.fromhex('fd7bbfa9fd0300912bd90094489100f008011791080000f9fd7bc1a8c0035fd6'),'Original protected constructor and exact vptr store')
require(struct.unpack('<Q',read(0xfffffff005d00f10,8))[0]==names['__ZN9IOServiceC2EPK11OSMetaClass'],'Actual native protected constructor binding')
require(struct.unpack('<Q',read(0xfffffff005d00f18,8))[0]==names['__ZN9IOServiceD2Ev'],'Actual native protected destructor binding')
# Original start passes (self, provider) to slot 168, then (self, &descriptor)
# to pure slot 180 and checks the real returned status/descriptor.
require(read(0xfffffff004ad9aec,0x34)==bytes.fromhex('680240f908a142f9e00313aae10314aa00013fd6680240f9603d003608d142f9e1630091e00313aa00013fd6a02d0035e00f40f9'),'Original handleStart and report-descriptor ABI')
require(methods[181]==0xfffffff004add0c4 and read(0xfffffff004add110,28)==bytes.fromhex('680240f9081543f9e00313aae20316aae30315aae40314aa00013fd6'),'Original handleReport forwards timestamp, report, type and options')
header='''// Generated from the qualified original image; opaque private storage only.
#pragma once
#include <IOKit/IOService.h>
#include <IOKit/IOMemoryDescriptor.h>
class IOHIDDevice : public IOService {
 OSDeclareAbstractStructors(IOHIDDevice)
 unsigned char originalPrivate[0xd0-sizeof(IOService)];
public:
 using IOService::setProperty;
 IOReturn Dispatch(IORPC) override;
 void free() override;
 bool init(OSDictionary *properties=nullptr) override;
 bool setProperty(const OSSymbol *,OSObject *) override;
 bool willTerminate(IOService *,IOOptionBits) override;
 IOReturn configureReport(IOReportChannelList *,IOReportConfigureAction,void *,void *) override;
 IOReturn updateReport(IOReportChannelList *,IOReportUpdateAction,void *,void *) override;
 bool start(IOService *) override;
 void stop(IOService *) override;
 bool handleOpen(IOService *,IOOptionBits,void *) override;
 void handleClose(IOService *,IOOptionBits) override;
 bool handleIsOpen(const IOService *) const override;
 bool matchPropertyTable(OSDictionary *,SInt32 *) override;
 IOReturn message(UInt32,IOService *,void *) override;
 IOReturn newUserClient(task_t,void *,UInt32,OSDictionary *,IOUserClient **) override;
'''
for i in range(168,207):
    if i==171:header+=' virtual OSString *newTransportString() const;\n'
    elif i==173:header+=' virtual OSString *newProductString() const;\n'
    elif i==180:header+=' virtual IOReturn newReportDescriptor(IOMemoryDescriptor **) const=0;\n'
    elif i==181:header+=' virtual IOReturn handleReport(IOMemoryDescriptor *,unsigned,IOOptionBits);\n'
    else:header+=f' virtual __attribute__((deprecated("Unqualified prototype: never call from source"))) void opaque{i}();\n'
header+='};\nstatic_assert(sizeof(IOHIDDevice)==0xd0,"Original device instance size");\n'
(OUT/'OriginalHidDeviceABI.h').write_text(header)
# Compile against the same source-kernel record as the display; only the
# original HID base is bound to the independently audited target family.
record=json.loads((ROOT/'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))
def compile_source(source,obj):
    cmd=[];args=record['arguments'];i=0
    while i<len(args):
        arg=args[i]
        if arg==record['file']:cmd.append(str(source))
        elif arg in ('-o','-MF','-MT','-MJ'):
            if arg=='-o':cmd+=['-o',str(obj)]
            i+=1
        elif arg=='-Xclang' and args[i+1].startswith('-W'):i+=1
        elif not arg.startswith('-W'):cmd.append(arg)
        i+=1
    if '-o' not in cmd:cmd+=['-o',str(obj)]
    cmd+=['-Wall','-Wextra','-Werror','-Wno-unused-parameter',
          '-Wno-unnecessary-virtual-specifier','-Wno-c99-designator',
          '-Wno-reorder-init-list','-Wno-deprecated-enum-enum-conversion',
          '-I',str(OUT),'-I',str(ROOT/'.cache/xnu-work/osfmk')]
    run(cmd,cwd=record['directory'])
source=ROOT/'kits/mrr_w29/NativeHidInput.cpp'
compile_source(source,OUT/'NativeHidInput.o')
compile_source(ROOT/'kits/mrr_w29/MrrTouchProbe.cpp',OUT/'MrrTouchProbe.o')

obj=OUT/'NativeHidInput.o';raw=obj.read_bytes();om=macho(raw)
st=next(p for c,p,_ in om['commands'] if c==2);sy,count,strings,_=struct.unpack_from('<4I',raw,st+8);symbols=[]
for i in range(count):
    ix,kind,section,_,va=struct.unpack_from('<IBBHQ',raw,sy+i*16)
    symbols.append((raw[strings+ix:raw.index(b'\0',strings+ix)].decode(),va,kind))
vt=next(va for name,va,_ in symbols if name=='__ZTV14NativeHidInput');relocations={}
for segment in om['segments']:
    for sec in segment['sections']:
        if sec['va']<=vt<sec['va']+sec['size']:
            ro,rc=struct.unpack_from('<2I',raw,sec['command_offset']+56)
            for i in range(rc):
                offset,bits=struct.unpack_from('<2I',raw,ro+i*8)
                if bits>>27&1 and bits>>28==0 and bits>>25&3==3:relocations[sec['va']+offset]=symbols[bits&0xffffff][0]
compiled=[relocations.get(vt+16+i*8) for i in range(207)]
require(all(compiled) and vt+16+207*8 not in relocations,'Compiled exact 207-slot vtable')
bindings={'__ZN11IOHIDDeviceC2EPK11OSMetaClass':0xfffffff004ad94f8,'__ZN11IOHIDDeviceD2Ev':0xfffffff004ad9518,'__ZN11IOHIDDevice10gMetaClassE':0xfffffff006ae6fa0,'__ZTV11IOHIDDevice':vptr-16}
owned=[]
for i,name in enumerate(compiled):
    if name.startswith(('__ZN14NativeHidInput','__ZNK14NativeHidInput')):owned.append(i)
    elif '11IOHIDDevice' in name:bindings[name]=methods[i]
    else:require(i<168 and names.get(name)==methods[i],'Actual inherited native method '+str(i))
require(owned==[0,1,7,14,86,87,111,171,173,180],'Only qualified HID methods overridden')
# This kernel compiler resolves qualified super calls through the original vtable.
undefined={n for n,_,k in symbols if k==1 and '11IOHIDDevice' in n}
require(undefined==set(bindings),'All and only actual original HID imports bound')
asm=OUT/'original-bindings.S';asm.write_text(''.join(f'.globl {n}\n.set {n}, {a:#x}\n' for n,a in sorted(bindings.items())))
sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'],text=True).strip()
run(['xcrun','clang','-target',TRIPLE,'-isysroot',sdk,'-c',asm,'-o',OUT/'hid-original-bindings.o'])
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

late=OUT/'NativeHidInput.late.o'
late_stage(obj,late,'__GLOBAL__sub_I_NativeHidInput.cpp')

def code(data,image):
    s=next(s for g in image['segments'] for s in g['sections'] if s['name']=='__text');return data[s['fileoff']:s['fileoff']+s['size']]
require(code(raw,om)==code(late.read_bytes(),macho(late.read_bytes())),'Owned code unchanged by deferred metaclass registration')
(OUT/'abi-audit.json').write_text(json.dumps({'reference_candidate_sha256':plan['candidate_sha256'],'original_text_sha256':plan['original_executable_sha256']['com.apple.iokit.IOHIDFamily'],'original_slots':207,'original_instance_size':208,'owned_slots':owned,'bindings':bindings,'runtime_qualified':False,'source_sha256':hashlib.sha256((ROOT/'kits/mrr_w29/NativeHidInput.cpp').read_bytes()).hexdigest()},indent=2)+'\n')
print('PASS: original HID instruction identity, base imports, call boundaries and exact owned vtable')


# The existing display archive is already force-loaded by this board's config.
archive=ROOT/'build/native-legacy-display/libNativeLegacyDisplay.late.a'
require(archive.exists(),'Build display before MRR touch')
report_path=archive.with_name('build-report.json')
report=json.loads(report_path.read_text())
require(hashlib.sha256(archive.read_bytes()).hexdigest()==report['archive_sha256'],
        'Display archive must match its own audit before adding touch')
run(['llvm-ar','rcs',archive,late,OUT/'hid-original-bindings.o',OUT/'MrrTouchProbe.o'])
report['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
for name in ('NativeHidInput.cpp','MrrTouchProbe.cpp','MrrTouchFrame.h','MrrTouchI2c.h','MrrTouchClock.h','MrrPowerKey.h','MrrTouchPower.h','MrrTouchRpmh.inc','TouchBoard.h'):
    path=ROOT/'kits/mrr_w29'/name
    report['source_sha256'][str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
report['mrr_touch_abi_audit_sha256']=hashlib.sha256((OUT/'abi-audit.json').read_bytes()).hexdigest()
report_path.write_text(json.dumps(report,indent=2)+'\n')
(OUT/'archive-sha256.txt').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'\n')
print('PASS: MRR GT7382 HID appended to display archive; no Novatek dependency')
