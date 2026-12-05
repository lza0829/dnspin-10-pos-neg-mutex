"""TTL偏斜闸：扫废失败闭闸门。

落法约定（全仓唯一口径，勿各说各话）：
- 偏斜证独立成表 ``偏阈证``，钉在寿期扫次旁：每证携带 ``扫次``，与 ``寿期扫``
  在同一事务内同写同成败；不嵌进正/负缓存格行，格表只允许改 ``态``。
- 扫废只许动已过 TTL 的活格；未到期被扫必红（记 ``偏阈拒``，错码 ``TTL偏斜扫``）。
- 半写残格（态='残'）任何时候不得扫成废，必须先 ``清残`` 回活。
- 单格扫废持票，票钉格号；邻格持票串扫必拒，票一次性。
- 时钟只接受测试钩子 ``注入时钟`` 注入；前端像素倒计时不得冒充 TTL 源。
"""
from __future__ import annotations

import time
import uuid

# 错码：所有闸内拒绝/失败闭统一前缀
错码 = "TTL偏斜扫"

# seed 分键：短/长 TTL 分袋，键名不同、重置互不串
短TTL键 = "skew.short"
长TTL键 = "skew.long"
短TTL秒 = 1
长TTL秒 = 3600
袋 = ((短TTL键, 短TTL秒), (长TTL键, 长TTL秒))

格类表 = {"正": "正缓存格", "负": "负缓存格"}

DDL = """
CREATE TABLE IF NOT EXISTS 偏阈证 (
  证号 TEXT PRIMARY KEY,
  格号 TEXT NOT NULL,
  格类 TEXT NOT NULL,
  TTL秒 INTEGER NOT NULL,
  扫时 REAL NOT NULL,
  扫次 INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS 偏阈拒 (
  拒号 INTEGER PRIMARY KEY AUTOINCREMENT,
  格号 TEXT NOT NULL,
  格类 TEXT NOT NULL,
  原因 TEXT NOT NULL,
  扫时 REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS 偏阈票 (
  票号 TEXT PRIMARY KEY,
  格号 TEXT NOT NULL,
  格类 TEXT NOT NULL,
  发时 REAL NOT NULL,
  态 TEXT NOT NULL
);
"""

# 测试钩子：覆盖扫废时钟。None 表示还原系统时钟。
_时钟覆盖: float | None = None


def 注入时钟(秒: float | None) -> None:
    """单测 TTL 钩子，可重复注入；传 None 还原。"""
    global _时钟覆盖
    _时钟覆盖 = 秒


def _now() -> float:
    return time.time() if _时钟覆盖 is None else _时钟覆盖


def 初始化(c) -> None:
    c.executescript(DDL)
    # 旧库寿期扫补偏阈号列（新库由析钉栈 DDL 之外在此补齐）
    cols = [r[1] for r in c.execute("PRAGMA table_info(寿期扫)").fetchall()]
    if "偏阈号" not in cols:
        c.execute("ALTER TABLE 寿期扫 ADD COLUMN 偏阈号 TEXT")
    c.commit()


def _开闸(c) -> None:
    """失败闭入口：调用方未开事务则抢写锁，杜绝双线程扫同格。"""
    if not c.in_transaction:
        c.execute("BEGIN IMMEDIATE")


def _失败闭(e: Exception) -> ValueError:
    if isinstance(e, ValueError):
        return e
    return ValueError(f"{错码}:失败闭:{e}")


def _找格(c, 格号: str):
    for 格类, 表 in 格类表.items():
        r = c.execute(f"SELECT * FROM {表} WHERE 格号=?", (格号,)).fetchone()
        if r:
            return 格类, 表, r
    return None


def _判格(态: str, 入时: float, ttl: int, now: float) -> str | bool:
    """True 放行；否则返回红因（残格由整窗失败闭处理，见扫废到期）。"""
    if 态 != "活":
        return "非活格"
    if 入时 + ttl > now:
        return "未到期"
    return True


def _记拒(c, 格号: str, 格类: str, 原因: str, now: float) -> None:
    c.execute(
        "INSERT INTO 偏阈拒(格号,格类,原因,扫时) VALUES(?,?,?,?)",
        (格号, 格类, 原因, now),
    )


def _记拒落账(c, 格号: str, 格类: str, 原因: str, now: float) -> None:
    """红灯样张独立落账：先提交当前失败事务外的红账，保证可回翻。"""
    if c.in_transaction:
        c.commit()
    c.execute(
        "INSERT INTO 偏阈拒(格号,格类,原因,扫时) VALUES(?,?,?,?)",
        (格号, 格类, 原因, now),
    )
    c.commit()


def _写证(c, 证号: str, 格号: str, 格类: str, ttl: int, now: float, 扫次: int) -> None:
    c.execute(
        "INSERT INTO 偏阈证(证号,格号,格类,TTL秒,扫时,扫次) VALUES(?,?,?,?,?,?)",
        (证号, 格号, 格类, ttl, now, 扫次),
    )


def 扫废到期(c, 现在: float | None = None) -> dict:
    """整窗扫废：未到期/残格记红不废；扫次表与偏斜证同窗同写，失败闭。"""
    now = _now() if 现在 is None else 现在
    废正 = 废负 = 拒数 = 0
    try:
        _开闸(c)
        cur = c.execute(
            "INSERT INTO 寿期扫(废正,废负,扫时,偏阈号) VALUES(0,0,?,NULL)",
            (now,),
        )
        扫次 = cur.lastrowid
        偏阈号 = f"偏阈-{扫次:06d}"
        序 = 0
        for 格类, 表 in 格类表.items():
            for r in c.execute(
                f"SELECT 格号,入时,TTL秒,态 FROM {表} WHERE 态 IN ('活','残')"
            ).fetchall():
                if r["态"] == "残":
                    # 半写残格：禁假已废，整窗失败闭（不写扫次、不改任何格）
                    raise RuntimeError("半写残格未清")
                判 = _判格(r["态"], r["入时"], r["TTL秒"], now)
                if 判 is not True:
                    _记拒(c, r["格号"], 格类, 判, now)
                    拒数 += 1
                    continue
                u = c.execute(
                    f"UPDATE {表} SET 态='废' WHERE 格号=? AND 态='活'",
                    (r["格号"],),
                )
                if u.rowcount != 1:  # 并发下被别家先废：失败闭，整窗回滚
                    raise RuntimeError("同格抢先扫废")
                序 += 1
                证号 = f"证-{扫次:06d}-{格类}{序:03d}"
                _写证(c, 证号, r["格号"], 格类, r["TTL秒"], now, 扫次)
                if 格类 == "正":
                    废正 += 1
                else:
                    废负 += 1
        c.execute(
            "UPDATE 寿期扫 SET 废正=?,废负=?,偏阈号=? WHERE 扫次=?",
            (废正, 废负, 偏阈号, 扫次),
        )
        c.commit()
    except Exception as e:
        c.rollback()
        raise _失败闭(e) from e
    return {
        "ok": True,
        "废正": 废正,
        "废负": 废负,
        "拒数": 拒数,
        "扫次": 扫次,
        "偏阈号": 偏阈号,
    }


def 发偏阈票(c, 格号: str, 格类: str = "正") -> dict:
    """票钉格号；邻格不得串用。"""
    if 格类 not in 格类表:
        raise ValueError(f"{错码}:未知格类:{格类}")
    表 = 格类表[格类]
    row = c.execute(f"SELECT 态 FROM {表} WHERE 格号=?", (格号,)).fetchone()
    if not row:
        raise ValueError(f"{错码}:无此格:{格号}")
    now = _now()
    票号 = f"票-{格号}-{uuid.uuid4().hex[:8]}"
    c.execute(
        "INSERT INTO 偏阈票(票号,格号,格类,发时,态) VALUES(?,?,?,?,?)",
        (票号, 格号, 格类, now, "活"),
    )
    c.commit()
    return {"ok": True, "票号": 票号, "格号": 格号, "格类": 格类}


def 扫一格(c, 格号: str, 票号: str | None, 现在: float | None = None) -> dict:
    """持票单格扫废：无票/串格/未到期/残格一律红，错码 TTL偏斜扫。"""
    now = _now() if 现在 is None else 现在
    try:
        _开闸(c)
        票 = c.execute("SELECT * FROM 偏阈票 WHERE 票号=?", (票号,)).fetchone()
        if not 票:
            raise ValueError(f"{错码}:无票")
        if 票["态"] != "活":
            raise ValueError(f"{错码}:票已用")
        if 票["格号"] != 格号:
            raise ValueError(f"{错码}:邻格票禁串")
        找到 = _找格(c, 格号)
        if not 找到:
            raise ValueError(f"{错码}:无此格:{格号}")
        格类, 表, r = 找到
        if r["态"] == "残":
            _记拒落账(c, 格号, 格类, "半写残格", now)
            raise ValueError(f"{错码}:半写残格未清")
        判 = _判格(r["态"], r["入时"], r["TTL秒"], now)
        if 判 is not True:
            _记拒落账(c, 格号, 格类, 判, now)
            raise ValueError(f"{错码}:{判}")
        cur = c.execute(
            "INSERT INTO 寿期扫(废正,废负,扫时,偏阈号) VALUES(0,0,?,NULL)",
            (now,),
        )
        扫次 = cur.lastrowid
        偏阈号 = f"偏阈-{扫次:06d}"
        c.execute(f"UPDATE {表} SET 态='废' WHERE 格号=? AND 态='活'", (格号,))
        c.execute("UPDATE 偏阈票 SET 态='用' WHERE 票号=?", (票号,))
        证号 = f"证-{扫次:06d}-{格类}001"
        _写证(c, 证号, 格号, 格类, r["TTL秒"], now, 扫次)
        if 格类 == "正":
            c.execute("UPDATE 寿期扫 SET 废正=1,偏阈号=? WHERE 扫次=?", (偏阈号, 扫次))
        else:
            c.execute("UPDATE 寿期扫 SET 废负=1,偏阈号=? WHERE 扫次=?", (偏阈号, 扫次))
        c.commit()
    except Exception as e:
        c.rollback()
        raise _失败闭(e) from e
    return {"ok": True, "格号": 格号, "证号": 证号, "扫次": 扫次, "偏阈号": 偏阈号}


def 注入半写(c, 格号: str, 格类: str = "正") -> dict:
    """测试钩子：把活格打成半写残格（态='残'），禁假已废。"""
    if 格类 not in 格类表:
        raise ValueError(f"{错码}:未知格类:{格类}")
    表 = 格类表[格类]
    row = c.execute(f"SELECT 态 FROM {表} WHERE 格号=?", (格号,)).fetchone()
    if not row:
        raise ValueError(f"{错码}:无此格:{格号}")
    if row["态"] != "活":
        raise ValueError(f"{错码}:仅活格可注入半写:{row['态']}")
    c.execute(f"UPDATE {表} SET 态='残' WHERE 格号=?", (格号,))
    c.commit()
    return {"ok": True, "格号": 格号, "格类": 格类, "态": "残"}


def 清残(c) -> dict:
    """半写清残：残格回活，不允许伪装成废。"""
    n = 0
    for 表 in 格类表.values():
        cur = c.execute(f"UPDATE {表} SET 态='活' WHERE 态='残'")
        n += cur.rowcount
    c.commit()
    return {"ok": True, "清残": n}


def 重植TTL袋(c, 现在: float | None = None) -> dict:
    """短/长 TTL 分袋重置，可重复：只动 skew.* 分键，不碰主链格。"""
    now = _now() if 现在 is None else 现在
    for 键, ttl in 袋:
        c.execute("DELETE FROM 正缓存格 WHERE 名键=?", (键,))
        格号 = f"正-袋-{键}-{uuid.uuid4().hex[:8]}"
        c.execute(
            "INSERT INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) VALUES(?,?,?,?,?,?)",
            (格号, 键, f"袋答-{键}", ttl, now, "活"),
        )
    c.commit()
    return {"ok": True, "袋": [{"名键": k, "TTL秒": t} for k, t in 袋]}


def 样张(c, 格号: str | None = None) -> dict:
    """偏阈验收样张：废行（证）与红行（拒）按格号过滤。"""
    if 格号:
        证 = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM 偏阈证 WHERE 格号=? ORDER BY 扫时", (格号,)
            ).fetchall()
        ]
        拒 = [
            dict(r)
            for r in c.execute(
                "SELECT * FROM 偏阈拒 WHERE 格号=? ORDER BY 扫时", (格号,)
            ).fetchall()
        ]
    else:
        证 = [dict(r) for r in c.execute("SELECT * FROM 偏阈证 ORDER BY 扫时").fetchall()]
        拒 = [dict(r) for r in c.execute("SELECT * FROM 偏阈拒 ORDER BY 扫时").fetchall()]
    return {"证": 证, "拒": 拒}


def 残格数(c) -> int:
    n = 0
    for 表 in 格类表.values():
        n += c.execute(f"SELECT COUNT(*) FROM {表} WHERE 态='残'").fetchone()[0]
    return n
