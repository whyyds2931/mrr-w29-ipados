# MRR-W29 Adreno 650 port record

The GPU port uses the MRR Linux inputs from `H:/matepad-linux`: the SM8250
GPU/GMU/SMMU nodes, the `gpu_mem` reservation at `0x8681a000`, and the local
`a650_gmu.bin`, `a650_sqe.fw`, and `a650_zap` split image. The generated C
provider records the byte counts and SHA256 values of every embedded image.

The register windows are the SM8250 values used by Linux and the A650 reference
port: GPU `0x03d00000`, GMU `0x03d6a000`, GPUCC `0x03d90000`, GPU SMMU
`0x03da0000`, RSCC `0x03de0000`, GCC `0x00100000`, and GPU interrupt SPI 300.
These are SoC-level facts; no MatePad 11 board power constants are imported.

The first MRR runtime mode is `pipa-gpu=3`. It enables only the CX power
domain and GPU SMMU clocks. It does not submit GPU commands or replace the GOP
scanout path. Higher modes remain gated on real MRR logs.

The Linux reference run recorded in `H:/matepad-linux/docs/gpu-v23-validation.md`
initialized FD650/GMU and completed CP_NOP fences. That is evidence for the
firmware and SoC sequence, not proof that the XNU mode-3 path is device-verified.
