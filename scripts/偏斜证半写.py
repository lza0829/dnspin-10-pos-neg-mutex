#!/usr/bin/env python3
"""偏斜证半写：测试钩子注入半写残格，验证禁假已废，再清残回活。

独立临时库；重复运行安全。`python3 -I scripts/偏斜证半写.py`。
退出码 0 表示半写失败闭与清残回活均成立。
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


def main() -> int:
    c = sqlite3.connect(库路径)
    c.row_factory = sqlite3.Row
    析钉栈.初始化(c)
    析钉栈.清场归零(c)
    入时 = c.execute(
        "SELECT MIN(入时) FROM 正缓存格 WHERE 名键 LIKE 'skew.%'"
    ).fetchone()[0]
    长格 = c.execute(
        "SELECT 格号 FROM 正缓存格 WHERE 名键='skew.long'"
    ).fetchone()["格号"]

    # 1) 测试钩子只准造残
    r = TTL偏斜闸.注入半写(c, 长格)
    assert r["态"] == "残"
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"]
    print(f"注入半写后格态={态}")
    if 态 != "残":
        print("半写失败：格未入残态", file=sys.stderr)
        return 1

    # 2) 残格扫废必失败闭，禁假已废：无扫次、无废、无证
    扫前 = c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0]
    try:
        TTL偏斜闸.扫废到期(c, 现在=入时 + 9999)
        print("半写失守：残格竟被扫", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"残格扫废失败闭={e}")
    扫后 = c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0]
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"]
    证 = c.execute(
        "SELECT COUNT(*) FROM 偏阈证 WHERE 格号=?", (长格,)
    ).fetchone()[0]
    if not (扫前 == 扫后 and 态 == "残" and 证 == 0):
        print("半写失守：出现假已废或半截扫次", file=sys.stderr)
        return 1

    # 3) 清残回活，再扫真废，证落齐
    清 = TTL偏斜闸.清残(c)
    print(f"清残={清}")
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"]
    if 态 != "活":
        print("清残失败：未回活", file=sys.stderr)
        return 1
    TTL偏斜闸.扫废到期(c, 现在=入时 + 9999)
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"]
    证行 = c.execute(
        "SELECT 证号,格号,TTL秒,扫时,扫次 FROM 偏阈证 WHERE 格号=?", (长格,)
    ).fetchall()
    print(f"清残后扫废格态={态} 偏斜证={[dict(x) for x in 证行]}")
    if 态 != "废" or len(证行) != 1:
        print("清残后扫废异常", file=sys.stderr)
        return 1
    c.close()
    _临时.cleanup()
    print("半写验收通过：残格禁假已废，清残回活后真废带证")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
