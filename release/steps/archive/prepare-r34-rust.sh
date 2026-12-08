#!/usr/bin/env bash
set -euo pipefail
unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY all_proxy
R34_HOST=/home/whyyds/ipados-research/metal-r34
mkdir -p "$R34_HOST"
curl -fsSL --retry 3 https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init -o "$R34_HOST/rustup-init"
chmod +x "$R34_HOST/rustup-init"
"$R34_HOST/rustup-init" -y --no-modify-path --profile minimal --default-toolchain 1.98.0 --target aarch64-apple-ios
export PATH=/home/whyyds/.cargo/bin:$PATH
cargo +1.98.0 install apple-codesign --locked --root "$R34_HOST"
