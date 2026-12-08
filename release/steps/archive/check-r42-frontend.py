from pathlib import Path
import subprocess
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
sdk='/home/whyyds/ipados-research/metal-r34/ios-sdks/iPhoneOS17.5.sdk'
command=['/opt/unixnu-linux/llvm/bin/clang++','-target','arm64-apple-ios17.0','-isysroot',sdk,
         '-O2','-Wall','-Wextra','-Werror','-std=c++17','-fobjc-arc','-Wno-deprecated-declarations',
         '-Wno-unused-but-set-variable','-fsyntax-only','-x','objective-c++']
for include in ['drivers/Adreno740','kits/AdrenoPM4','.cache/mesa-work/include','build/turnip-smoke']:
    command+=['-I',str(root/include)]
command += [str(root/'drivers/AdrenoMetal'/p) for p in ['NativeAdrenoMetalPlugin.mm','NativeBridgeMetalFrontend.mm']]
with (task/'r42-frontend-syntax.log').open('w') as out:
    r=subprocess.run(command,cwd=root,stdout=out,stderr=subprocess.STDOUT)
print((task/'r42-frontend-syntax.log').read_text()[-5000:])
raise SystemExit(r.returncode)
