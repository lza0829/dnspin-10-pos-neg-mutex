"""到期可扫绿：过TTL才废、偏斜证四字段齐全、扫次与证同写、样张按格号过滤。"""
from __future__ import annotations


def test_短TTL到期整窗扫绿长格仍红(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    短格, 长格 = 袋["短格"], 袋["长格"]
    r = 闸.扫废到期(c, 现在=袋["入时"] + 2)
    assert r["废正"] == 1 and r["废负"] == 0
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "废"
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"] == "活"


def test_到期边界等号可扫(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 短格 = 袋["c"], 袋["闸"], 袋["短格"]
    # 入时 + TTL秒 <= now 即到期；恰等号可扫绿
    r = 闸.扫废到期(c, 现在=袋["入时"] + 1)
    assert r["废正"] == 1
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "废"


def test_偏斜证四字段齐全且与扫次同写(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 短格 = 袋["c"], 袋["闸"], 袋["短格"]
    r = 闸.扫废到期(c, 现在=袋["入时"] + 2)
    扫次 = r["扫次"]
    证 = c.execute("SELECT * FROM 偏阈证 WHERE 格号=?", (短格,)).fetchall()
    assert len(证) == 1
    z = 证[0]
    # 核对位：格号、偏斜证有无、TTL秒、扫时
    assert z["格号"] == 短格
    assert z["TTL秒"] == 1
    assert z["扫时"] == 袋["入时"] + 2
    assert z["证号"].startswith("证-")
    # 扫次表与偏斜证同写：证的扫次就是寿期扫主键
    寿 = c.execute("SELECT * FROM 寿期扫 WHERE 扫次=?", (扫次,)).fetchone()
    assert 寿["偏阈号"].startswith("偏阈-")
    assert z["扫次"] == 寿["扫次"]
    # 无证提前废绿即错：有废行必有证
    废行 = c.execute(
        "SELECT 格号 FROM 正缓存格 WHERE 态='废'"
    ).fetchall()
    证格 = {x["格号"] for x in c.execute("SELECT 格号 FROM 偏阈证")}
    assert {x["格号"] for x in 废行} <= 证格


def test_十样张按格号过滤废行(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    # 再造 8 个分键短TTL格，凑足 10 个可废格（含原短袋=9，另加一格不同名键=10）
    for i in range(8):
        c.execute(
            "INSERT INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) VALUES(?,?,?,?,?,?)",
            (f"正-批-{i}", f"batch.{i}", "答", 1, 袋["入时"], "活"),
        )
    c.execute(
        "INSERT INTO 正缓存格(格号,名键,应答摘要,TTL秒,入时,态) VALUES(?,?,?,?,?,?)",
        ("正-批-9", "batch.9", "答", 1, 袋["入时"], "活"),
    )
    c.commit()
    闸.扫废到期(c, 现在=袋["入时"] + 2)
    废数 = c.execute("SELECT COUNT(*) FROM 正缓存格 WHERE 态='废'").fetchone()[0]
    assert 废数 == 10
    证数 = c.execute("SELECT COUNT(*) FROM 偏阈证").fetchone()[0]
    assert 证数 == 10
    # 按格号过滤废行样张：只回看其中一格
    样张 = 闸.样张(c, 格号="正-批-3")
    assert len(样张["证"]) == 1
    assert 样张["证"][0]["格号"] == "正-批-3"
    assert 样张["拒"] == []


def test_时钟钩子可重复注入_TTL灯与扫次同源(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    for 跳 in (1, 2, 3):
        闸.注入时钟(袋["入时"] + 跳)
        闸.扫废到期(c)
    闸.注入时钟(None)
    g = 袋["栈"].情概况(c)
    末 = c.execute(
        "SELECT 扫次,扫时 FROM 寿期扫 ORDER BY 扫次 DESC LIMIT 1"
    ).fetchone()
    assert g["扫次"] == 末["扫次"]
    assert g["TTL灯"] == 末["扫时"]
