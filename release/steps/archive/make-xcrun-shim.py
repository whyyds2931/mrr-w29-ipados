#!/usr/bin/env python3
# Write a local xcrun shim into WSL /tmp that adapts macOS-only clang flags
# to Linux clang for the VerifiedRoot host self-check (check.py).
# This shim is prepended to PATH only for the policy-generation command;
# the system /usr/bin/xcrun is left untouched.
from pathlib import Path

shim = '''#!/bin/bash
# Local xcrun wrapper for VerifiedRoot host checks on Linux.
# Real shim: /usr/bin/xcrun. We only normalize macOS-only clang flags.
set -u

# Pass --show-* / --version / -find straight to the real shim.
case "$1" in
  --show-sdk-path|--show-sdk-version|--show-sdk-build-version|--show-sdk-platform-path|--show-sdk-platform-version|--version|-find|--find|-f)
    exec /usr/bin/xcrun "$@"
    ;;
esac

# Expect: xcrun clang [args...]
if [ "$1" != "clang" ] && [ "$1" != "clang++" ]; then
  exec /usr/bin/xcrun "$@"
fi
tool="$1"; shift

args=()
i=0
n=$#
while [ $i -lt $n ]; do
  a="$1"
  case "$a" in
    -dynamiclib)
      args+=("-shared")
      shift; i=$((i+1))
      ;;
    -isysroot)
      # Drop -isysroot and its argument unless the arg is a real dir.
      if [ $# -ge 2 ] && [ -d "$2" ]; then
        args+=("-isysroot" "$2")
        shift 2; i=$((i+2))
      else
        shift 2; i=$((i+2))
      fi
      ;;
    *)
      args+=("$a")
      shift; i=$((i+1))
      ;;
  esac
done

exec /usr/bin/xcrun "$tool" "${args[@]}"
'''

p = Path('/tmp/mrr-shim/xcrun')
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(shim)
p.chmod(0o755)
print('wrote', p, p.stat().st_size, 'bytes, mode', oct(p.stat().st_mode & 0o777))
