#!/usr/bin/env python3
"""扫废偏斜对撞：双线程扫同格，必须一胜一败（失败闭）。

独立临时库运行，不碰开发库；建议以 `python3 -I scripts/扫废偏斜对撞.py` 启动。
退出码 0 表示失败闭成立，非 0 表示对撞失守。
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

# 先定独立数据目录再导入 app.db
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
    短格 = c.execute(
        "SELECT 格号 FROM 正缓存格 WHERE 名键='skew.short'"
    ).fetchone()["格号"]
    c.commit()

    持锁 = threading.Event()
    放锁 = threading.Event()
    结局 = {}

    def 守锁方():
        cc = sqlite3.connect(库路径, timeout=0.2)
        try:
            cc.execute("BEGIN IMMEDIATE")
            持锁.set()
            放锁.wait(timeout=5)
            cc.rollback()
        finally:
            cc.close()

    def 抢扫方():
        cc = sqlite3.connect(库路径, timeout=0.2)
        cc.row_factory = sqlite3.Row
        try:
            持锁.wait(timeout=5)
            try:
                TTL偏斜闸.扫废到期(cc, 现在=入时 + 5)
                结局["抢"] = "胜"
            except ValueError as e:
                结局["抢"] = f"败:{e}"
        finally:
            cc.close()

    t1 = threading.Thread(target=守锁方)
    t2 = threading.Thread(target=抢扫方)
    t1.start()
    t2.start()
    t2.join(timeout=10)
    放锁.set()
    t1.join(timeout=10)

    抢占 = 结局.get("抢", "未决")
    态 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"]
    print(f"抢扫结局={抢占} 对撞期间格态={态}")
    ok = 抢占.startswith("败:") and 态 == "活"
    if not ok:
        print("对撞失守：锁占用期间扫废未失败闭", file=sys.stderr)
        c.close()
        _临时.cleanup()
        return 1

    # 锁释放后正常扫，且只有一废一证
    TTL偏斜闸.扫废到期(c, 现在=入时 + 5)
    废 = c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"]
    证数 = c.execute(
        "SELECT COUNT(*) FROM 偏阈证 WHERE 格号=?", (短格,)
    ).fetchone()[0]
    print(f"放锁后格态={废} 偏斜证数={证数}")
    ok = 废 == "废" and 证数 == 1
    c.close()
    _临时.cleanup()
    if not ok:
        print("对撞失守：放锁后废/证数量不符", file=sys.stderr)
        return 1
    print("对撞验收通过：失败闭成立，同格只废一次只一证")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
