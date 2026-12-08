from pathlib import Path
root=Path('/home/whyyds/ipados-research/repos/UniXNU')
front=root/'drivers/AdrenoMetal'
p=front/'NativeTurnipByteTest.h';s=p.read_text()
s=s.replace('bindings[4]', 'bindings[5]').replace('i < 4; ++i)', 'i < 5; ++i)').replace('dsl.bindingCount = 4;', 'dsl.bindingCount = 5;')
s=s.replace('VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 4}', 'VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 5}').replace('writes[4]', 'writes[5]')
s=s.replace('&infos[i == 0 ? 0 : i + 1]', '&infos[i == 0 || i == 4 ? 0 : i + 1]').replace('d.device, 4, writes', 'd.device, 5, writes')
p.write_text(s)
p=front/'shaders/smoke_bytes.comp';s=p.read_text()
s=s.replace('layout(push_constant)', 'layout(set=0, binding=4, std430) readonly buffer Words { uint v[]; } wordInput;\nlayout(push_constant)')
s=s.replace('uint8_t y = uint8_t(x + p.salt);', '''uint wordByte = (wordInput.v[i >> 2] >> ((i & 3u) * 8u)) & 255u;
    uint8_t y = uint8_t(x + p.salt + uint(x != wordByte));''')
s=s.replace('int8_t(int(x) - 128)', 'int8_t(int(x) - 128 + int(signedOutput.v[3 + i]) + 91)')
s=s.replace('uint8_t(255u - x));', 'uint8_t(255u - x)) + vectorOutput.v[1 + i] - u8vec4(165);')
p.write_text(s)
print('Byte test additionally cross-checks R32 reads, signed and vector byte reads')
