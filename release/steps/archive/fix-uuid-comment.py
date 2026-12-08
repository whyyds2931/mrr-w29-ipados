#!/usr/bin/env python3
# 修正 root_match_volume_uuid 的注释（残留的"容器 UUID"错误说明）。
path = "/home/whyyds/ipados-research/repos/UniXNU-mrr_w29/board.toml"
t = open(path, encoding="utf-8").read()

old = '''root_match_volume_uuid = "04769D26-2CA0-4825-B443-E2E5F88300F2"   # 本板 APFS 容器 UUID（nx_uuid），
                                                                    # 从 userdata-root.img 的 NXSB offset 0x28 精确提取。
                                                                    # 匹配 IOMedia 的 UUID 属性（IOPropertyMatch.UUID）。
                                                                    # 注意：不是 dby 的 04769D26（那是 dby 的 OS 卷 UUID）。'''

new = '''root_match_volume_uuid = "04769D26-2CA0-4825-B443-E2E5F88300F2"   # iPad7,1/iPadOS 17.7.11 21H461 固定的 OS 卷 UUID（APFS 卷 UUID）。
                                                                    # 与 dby/gts7xlwifi 同值（同 IPSW 通用）。依据：主仓库
                                                                    # scripts/build-owner-os-policy.py 的 expected_uuid 就是它，且本板
                                                                    # userdata-root.img OS 窗口内 offset 0x3e0c4f0 能精确搜到该 UUID。
                                                                    # 50f8a67f 是本板容器 UUID（nx_uuid，换刷入会变），不能填这里。'''

assert old in t, "old comment not found"
t = t.replace(old, new)
open(path, "w", encoding="utf-8").write(t)
print("OK: 注释已修正")
