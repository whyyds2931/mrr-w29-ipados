from pathlib import Path
task=Path('/mnt/h/matepad-linux/port/MRR-W29-iPadOS/.scratch')
s=(task/'r38-probe-tests.cpp').read_text()
s=s.replace('#include "r38-actual-lowering.h"','#include "r40-actual-lowering.h"')
s=s.replace('#include "r38-actual-size-lowering.h"','')
s=s.replace('        ir3_nir_lower_ssbo_size(b->shader, 2);','        // r40 exact byte range is loaded from software metadata, with no RESINFO conversion.')
s=s.replace('EXPECT_EQ(nir_src_as_uint(desc->src[0]), 5u);','EXPECT_EQ(nir_src_as_uint(desc->src[0]), 4u);')
s=s.replace('    nir_print_shader(b->shader, stderr);','')
s += r'''
TEST_F(A650Bytes, OriginalWordCannotCrossPartialTail) {
    nir_store_ssbo(b, nir_imm_int(b, 0x12345678), buffer(), nir_imm_int(b, 256), .write_mask=1, .align_mul=4);
    lower(); hardwareSize(259);
    EXPECT_EQ(count(nir_intrinsic_store_ssbo), 0u);
}
TEST_F(A650Bytes, WordVectorRetainsOnlyWholeInBoundsComponents) {
    nir_store_ssbo(b, nir_imm_ivec4(b, 1, 2, 3, 4), buffer(), nir_imm_int(b, 252), .write_mask=15, .align_mul=4);
    lower(); hardwareSize(259);
    EXPECT_EQ(count(nir_intrinsic_store_ssbo), 1u);
}
TEST_F(A650Bytes, ShiftedByteOffsetWithinRange) {
    nir_store_ssbo(b, nir_imm_intN_t(b, 1, 8), buffer(), nir_imm_int(b, 64), .write_mask=1, .align_mul=4, .offset_shift=2);
    lower(); hardwareSize(259);
    EXPECT_EQ(count(nir_intrinsic_ssbo_atomic), 2u);
}
TEST_F(A650Bytes, ShiftedByteOffsetOutsideRange) {
    nir_store_ssbo(b, nir_imm_intN_t(b, 1, 8), buffer(), nir_imm_int(b, 65), .write_mask=1, .align_mul=4, .offset_shift=2);
    lower(); hardwareSize(259);
    EXPECT_EQ(count(nir_intrinsic_ssbo_atomic), 0u);
}
TEST_F(A650Bytes, OriginalAtomicCannotAccessNullRange) {
    nir_ssbo_atomic(b, 32, buffer(), nir_imm_int(b, 0), nir_imm_int(b, 1), .atomic_op=nir_atomic_op_iadd);
    lower(); hardwareSize(0);
    EXPECT_EQ(count(nir_intrinsic_ssbo_atomic), 0u);
}
TEST_F(A650Bytes, GlobalConversionKeepsValidPartialWordAtomics) {
    byteStore(258); lower(); hardwareSize(259);
    nir_lower_ssbo_options options = {.native_offset=true, .min_ssbo_size=0, .bounds_check=false};
    nir_lower_ssbo(b->shader, &options);
    nir_validate_shader(b->shader, "after actual Mesa SSBO-to-global lowering");
    EXPECT_EQ(count(nir_intrinsic_ssbo_atomic), 0u);
    EXPECT_EQ(count(nir_intrinsic_global_atomic), 2u);
    EXPECT_EQ(count(nir_intrinsic_load_ssbo), 0u);
    EXPECT_EQ(count(nir_intrinsic_store_ssbo), 0u);
}
'''
(task/'r40-nir-tests.cpp').write_text(s)
runner=(task/'check-r38-nir.py').read_text().replace('r38','r40')
exec(compile(runner,'check-r40-nir.py','exec'))
