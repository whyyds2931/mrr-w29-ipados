#!/usr/bin/env python3
# 修正 root_match_volume_uuid 为 OS 卷 UUID 04769D26（不是容器 UUID 50f8a67f）。
path = "/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/board.toml"
t = open(path, encoding="utf-8").read()

old = 'root_match_volume_uuid = "50f8a67f-afc1-4a1b-bcbb-82162674c67f"'
new = 'root_match_volume_uuid = "04769D26-2CA0-4825-B443-E2E5F88300F2"'

assert old in t, "old uuid not found"
t = t.replace(old, new)
open(path, "w", encoding="utf-8").write(t)
print("OK: root_match_volume_uuid 已修正为 04769D26-2CA0-4825-B443-E2E5F88300F2")
