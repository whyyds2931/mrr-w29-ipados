from pathlib import Path
root=Path('/home/whyyds/ipados-research/reference-r42/UniXNU')
host=root/'build/r42-cross-tools'
host.mkdir(exist_ok=True)
for tool in ['clang','clang++']:
    wrapper=host/tool
    wrapper.write_text('#!/bin/sh\nexec /opt/unixnu-linux/llvm/bin/'+tool+' -target arm64-apple-ios17.0 "$@"\n')
    wrapper.chmod(0o755)
p=root/'scripts/build-turnip-darwin.py'
s=p.read_text()
s=s.replace("    find = lambda tool: read(['xcrun', '--sdk', sdk_name, '--find', tool])", """    tool_overrides = {'clang': os.environ.get('CROSS_CLANG'), 'clang++': os.environ.get('CROSS_CLANGXX'),
                      'ar': '/usr/lib/llvm-21/bin/llvm-ar', 'strip': '/opt/unixnu-linux/CommandLineTools/usr/bin/strip'}
    find = lambda tool: tool_overrides.get(tool) or read(['xcrun', '--sdk', sdk_name, '--find', tool])""")
s=s.replace("'-fuse-ld=' + darwin_linker", "'--ld-path=' + darwin_linker")
s=s.replace("'clang': os.environ.get('CROSS_CLANG'), 'clang++': os.environ.get('CROSS_CLANGXX')", "'clang': str(ROOT/'build/r42-cross-tools/clang'), 'clang++': str(ROOT/'build/r42-cross-tools/clang++')")
p.write_text(s)
# A failed Meson setup has no build graph and can be kept beside the new one.
out=root/'build/mesa-tu-ios'
if out.exists() and not (out/'build.ninja').exists():
    suffix=1
    while out.with_name('mesa-tu-ios-configure-'+str(suffix)).exists():
        suffix+=1
    out.rename(out.with_name('mesa-tu-ios-configure-'+str(suffix)))
print('Reference host build now honors explicit cross tools')
