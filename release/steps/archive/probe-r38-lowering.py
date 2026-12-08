from pathlib import Path
import subprocess
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
s=(task/'r38-nir-tests.cpp').read_text()
s += r'''
TEST_F(A650Bytes, MixedAccessesRetainDescriptorAndSize) {
    auto *value = nir_load_ssbo(b, 1, 8, buffer(), nir_imm_int(b, 1), .align_mul = 1);
    auto *size = nir_get_ssbo_size(b, 32, buffer());
    nir_store_ssbo(b, value, buffer(), nir_imm_int(b, 17), .write_mask = 1, .align_mul = 1);
    nir_store_ssbo(b, size, buffer(), nir_imm_int(b, 32), .write_mask = 1, .align_mul = 4);
    byteStore(4, 4, 15);
    lower();
    nir_opt_constant_folding(b->shader);
    nir_print_shader(b->shader, stderr);
    nir_foreach_block(block, b->impl) nir_foreach_instr(instr, block) {
        if (instr->type != nir_instr_type_intrinsic) continue;
        auto *in = nir_instr_as_intrinsic(instr);
        if (in->intrinsic != nir_intrinsic_get_ssbo_size) continue;
        auto *desc = nir_def_as_intrinsic(in->src[0].ssa);
        ASSERT_TRUE(nir_src_is_const(desc->src[0]));
        EXPECT_EQ(nir_src_as_uint(desc->src[0]), 5u);
    }
}
'''
(task/'r38-probe-tests.cpp').write_text(s)
runner=(task/'check-r38-nir.py').read_text().replace("task/'r38-nir-tests.cpp'", "task/'r38-probe-tests.cpp'").replace("task/'r38-nir-tests.log'", "task/'r38-probe-tests.log'")
exec(compile(runner, 'check-r38-nir.py', 'exec'))
