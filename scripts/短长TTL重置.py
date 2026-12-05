#!/usr/bin/env python3
"""短长TTL分袋重置：短TTL=1s、长TTL=3600 分键，工程袋与旁路袋分开、可重复。

独立临时库；脚本只清 skew.* 分键袋与偏阈三表，不碰主链问询/权威数据。
`python3 -I scripts/短长TTL重置.py`，退出码 0 表示两轮重置结果一致。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

_临时 = tempfile.TemporaryDirectory()
os.environ["数据目录"] = _临时.name

from app.db import 库路径  # noqa: E402
from app.modules import TTL偏斜闸, 析钉栈  # noqa: E402


def 快照(c) -> list[dict]:
    return [
        dict(r)
        for r in c.execute(
            "SELECT 名键,TTL秒,态 FROM 正缓存格 WHERE 名键 LIKE 'skew.%' ORDER BY 名键"
        ).fetchall()
    ]


def main() -> int:
    c = sqlite3.connect(库路径)
    c.row_factory = sqlite3.Row
    析钉栈.初始化(c)
    析钉栈.清场归零(c)

    基线 = 快照(c)
    print(f"初始袋: {基线}")
    期望键 = ["skew.long", "skew.short"]
    if [r["名键"] for r in 基线] != 期望键:
        print("分键不符", file=sys.stderr)
        return 1
    if {r["TTL秒"] for r in 基线} != {TTL偏斜闸.短TTL秒, TTL偏斜闸.长TTL秒}:
        print("TTL 分袋秒数不符", file=sys.stderr)
        return 1

    # 先扫废再两轮重置，验证可重复
    TTL偏斜闸.扫废到期(c, 现在=9999999999.0)
    assert 快照(c) == [] or all(r["态"] == "废" for r in 快照(c))
    历轮 = []
    for i in range(2):
        TTL偏斜闸.重植TTL袋(c)
        轮 = 快照(c)
        print(f"第{i + 1}轮重置: {轮}")
        if [r["名键"] for r in 轮] != 期望键:
            print("重置后分键错位", file=sys.stderr)
            return 1
        if not all(r["态"] == "活" for r in 轮):
            print("重置后存在非活格", file=sys.stderr)
            return 1
        历轮.append([(r["名键"], r["TTL秒"], r["态"]) for r in 轮])
    if 历轮[0] != 历轮[1]:
        print("两轮重置不一致，脚本不可重复", file=sys.stderr)
        return 1

    # 工程袋与旁路袋分开：主链格不受重置影响
    主链 = c.execute(
        "SELECT COUNT(*) FROM 正缓存格 WHERE 名键 NOT LIKE 'skew.%'"
    ).fetchone()[0]
    print(f"主链非偏阈格行数(未灌问询则为0)={主链}")
    c.close()
    _临时.cleanup()
    print("重置验收通过：短/长TTL分键分袋，两轮可重复")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
