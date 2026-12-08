#!/usr/bin/env bash
set -u

root="$HOME/ipados-research/repos/UniXNU/out/mrr-w29/ipados-17.7.11-21H461/mrr_w29"
obj="$root/tree/build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837"
log="$root/logs/kernel.log"

export PATH="/opt/unixnu-linux/CommandLineTools/usr/bin:/opt/unixnu-linux/bin:$PATH"
export CLT_PREFIX=/opt/unixnu-linux/CommandLineTools/usr
export XCTOOLCHAIN_PREFIX=/opt/unixnu-linux/XcodeDefault.xctoolchain/usr
export CROSS_CLANG=/opt/unixnu-linux/llvm/bin/clang
export DARWIN_TRIPLE=arm64-apple-ios17.0
export CROSS_EXTRA_FLAGS='-mllvm -disable-atexit-based-global-dtor-lowering'
export CCC_OVERRIDE_OPTIONS='# +-Wno-missing-designated-field-initializers +-Wno-unused-but-set-global'

cd "$obj"
cmd=$(grep '^/opt/unixnu-linux/CommandLineTools/usr/bin/clang++ .* -filelist link.filelist' "$log" | tail -n 1)
if [[ -z "$cmd" ]]; then
  echo "final link command not found" >&2
  exit 1
fi

run_case() {
  local name=$1
  local drop=$2
  local add=${3:-}
  local arg
  local skip_next=0
  local -a args out

  # The line is emitted by make and contains shell quotes around a few
  # section names. Re-evaluate only this trusted local build-log line so the
  # replay receives the same argv as the original shell.
  eval "args=($cmd)"
  out=()
  for arg in "${args[@]}"; do
    if (( skip_next )); then
      out+=("/tmp/unixnu-link-$name")
      skip_next=0
      continue
    fi
    if [[ "$arg" == -o ]]; then
      out+=("$arg")
      skip_next=1
      continue
    fi
    if [[ "$arg" == *"$drop"* ]]; then
      continue
    fi
    out+=("$arg")
  done
  if [[ -n "$add" ]]; then
    out+=("$add")
  fi

  echo "CASE $name drop=$drop add=$add"
  "${out[@]}" >"/tmp/unixnu-link-$name.log" 2>&1
  local rc=$?
  echo "RC=$rc"
  tail -n 12 "/tmp/unixnu-link-$name.log"
}

run_case no-vroot libVerifiedRootProbe.a
run_case no-qcom libQcomXnuUsbDebug.a
run_case no-power libShengPlatformPower.a
run_case no-ufs libShengUfs.a
run_case no-virtio libVirtioMmioBlock.a
run_case no-ram NativeRamBlock.o
run_case no-corecrypto libcorecrypto_kernel_noasm-namespaced.a
run_case no-pthread libpthread_kernel.a
run_case no-armdt libArmDTPlatform.a
run_case no-armcpu libArmCpu.a
run_case no-aes libSoftwareAES.a

power_members=/tmp/unixnu-power-members
mkdir -p "$power_members"
(
  cd "$power_members"
  rm -f ShengPlatformPower.late.o original-bindings.o
  /opt/unixnu-linux/CommandLineTools/usr/bin/ar -x \
    "$root/tree/build/sheng-platform-power/libShengPlatformPower.a"
)
run_case power-late-only libShengPlatformPower.a "$power_members/ShengPlatformPower.late.o"
run_case power-bindings-only libShengPlatformPower.a "$power_members/original-bindings.o"
