"""Extend the existing final FAT audit for the isolated matched stack."""
from pathlib import Path
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
s=(task/'audit-r41-diag.py').read_text()
s=s.replace("ROOT = Path('/home/whyyds/ipados-research/repos/UniXNU')", "ROOT = Path('/home/whyyds/ipados-research/reference-r42/UniXNU')")
s=s.replace("'mrr-r41-apriv-diag'):","'mrr-r41-apriv-diag', 'mrr-r42-reference'):",2)
needle="    if name.endswith('/Info.plist'):"
extra='''    if options.tag == 'mrr-r42-reference':
        assert 'gpu-storage8-test=1' not in args.split()
        assert 'diag=1' in args.split()
        assert name.startswith('addons/'), 'Unexpected daemon or unrelated addon entry'
        if name.endswith('/NativeAdrenoMetal'):
            for marker in (b'REF42 qualification', b'REF42 %s fill=%d c=%d tri=%d bad=%d', b'REF42 runtime'):
                assert marker in data, ('missing reference qualification', marker)
            assert b'BYTE8 qualification' not in data
            import re
            header = (ROOT/'build/turnip-smoke/NativeTurnipShaders.h').read_text()
            checked = {}
            for shader in ('smoke_fill_comp', 'smoke_triangle_vert', 'smoke_triangle_frag'):
                words = re.search(r'kSpv_'+shader+r'\\[\\] = \\{(.*?)\\};', header, re.S).group(1)
                spv = b''.join(struct.pack('<I', int(word,16)) for word in re.findall(r'0x[0-9a-fA-F]+', words))
                assert spv and spv in data, ('missing real GPU test shader',shader)
                checked[shader] = sha(spv)
            entry['reference_gpu_test_shaders'] = checked
        if name.endswith('/libvulkan_freedreno.dylib'):
            assert b'TU_A650_STORAGE8_TEST' not in data, 'experimental byte-storage library packaged'
        if name.endswith('/gpu-build.json'):
            identity = json.loads(data)
            assert identity['component'] == '83b667824cb88c89473480cdf0c2c7276cd3ffc8'
            assert identity['bridge_component'] == '555b13d57e09bff70996a88cff64f1275256d5cf'
            assert identity['reference_runtime_tree']
            entry['reference_build_identity'] = identity
'''
assert needle in s
s=s.replace(needle,extra+needle,1)
needle="report = dict(image=str(IMAGE)"
extra='''# The original Apple trust modules remain byte-for-byte identical.
original = (ROOT/'build/original-static-system-trust/original-static-system.bundle').read_bytes()
assert sha(original) == '7416ca4f8377146626bb284e2133c76bee6cb4e3ee0af5d648b186235a7323a7'
def trust_modules(blob):
    count = struct.unpack_from('<I',blob)[0]
    offsets = list(struct.unpack_from('<%dI'%count,blob,4))+[len(blob)]
    return [blob[a:b] for a,b in zip(offsets,offsets[1:])]
original_modules = trust_modules(original)
final_modules = trust_modules(trust)
assert len(final_modules)==3 and final_modules[1:]==original_modules
assert struct.unpack_from('<I',final_modules[0],20)[0]==2, 'only plugin and Turnip owner hashes expected'
assert record['payload_kernel_sha256']=='dc0ec800bec97a4c6e801ceadb19825e30998c44862d8261ca98894d816cb2de'
assert record['adt_sha256']=='3840af88f8f4424d9a25b7e94779c0024f767b7300ee9eca003f452082a55303'
'''
s=s.replace(needle,extra+needle,1)
(task/'audit-r42-reference.py').write_text(s)
print('Prepared extended r42 FAT/ABI/test-shader/signature audit')
