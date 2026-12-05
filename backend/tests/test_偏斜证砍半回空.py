"""偏斜证砍半回空：半写残格扫必失败闭、禁假已废，清残回活后再扫。"""
from __future__ import annotations

import pytest


def test_半写残格整窗扫失败闭不留扫次(ttl_skew_torn):
    袋 = ttl_skew_torn
    c, 闸, 残格 = 袋["c"], 袋["闸"], 袋["残格"]
    扫次前 = c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0]
    with pytest.raises(ValueError) as ei:
        闸.扫废到期(c, 现在=袋["入时"] + 9999)
    assert "TTL偏斜扫" in str(ei.value)
    assert "失败闭" in str(ei.value)
    # 同窗失败闭：不写扫次、不改任何格
    assert c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0] == 扫次前
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (残格,)
    ).fetchone()["态"] == "残"
    # 残格不得有偏斜证（禁假已废）
    assert c.execute(
        "SELECT COUNT(*) FROM 偏阈证 WHERE 格号=?", (残格,)
    ).fetchone()[0] == 0


def test_半写残格持票单格扫红(ttl_skew_torn):
    袋 = ttl_skew_torn
    c, 闸, 残格 = 袋["c"], 袋["闸"], 袋["残格"]
    票 = 闸.发偏阈票(c, 残格)["票号"]
    with pytest.raises(ValueError) as ei:
        闸.扫一格(c, 残格, 票, 现在=袋["入时"] + 9999)
    assert "半写残格" in str(ei.value)
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (残格,)
    ).fetchone()["态"] == "残"
    # 红账留痕可回翻
    assert c.execute(
        "SELECT COUNT(*) FROM 偏阈拒 WHERE 格号=? AND 原因='半写残格'", (残格,)
    ).fetchone()[0] == 1


def test_清残回活后可扫绿且无假废(ttl_skew_torn):
    袋 = ttl_skew_torn
    c, 闸, 残格 = 袋["c"], 袋["闸"], 袋["残格"]
    r = 闸.清残(c)
    assert r["清残"] == 1
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (残格,)
    ).fetchone()["态"] == "活"
    out = 闸.扫废到期(c, 现在=袋["入时"] + 9999)
    assert out["废正"] >= 1
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (残格,)
    ).fetchone()["态"] == "废"
    证 = c.execute("SELECT * FROM 偏阈证 WHERE 格号=?", (残格,)).fetchall()
    assert len(证) == 1  # 真废才有证，半写期间零证


def test_半写钩子只准造残不准造废(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 长格 = 袋["c"], 袋["闸"], 袋["长格"]
    r = 闸.注入半写(c, 长格)
    assert r["态"] == "残"
    # 已残再注入应被拒，钩子不能把格推进废态
    with pytest.raises(ValueError):
        闸.注入半写(c, 长格)
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"] == "残"


def test_短长TTL分袋重置脚本可重复(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    闸.扫废到期(c, 现在=袋["入时"] + 9999)  # 先扫空两袋
    for _ in range(2):  # 可重复
        r = 闸.重植TTL袋(c, 现在=袋["入时"])
        assert r["ok"]
        行 = c.execute(
            "SELECT 名键,TTL秒,态 FROM 正缓存格 WHERE 名键 LIKE 'skew.%' ORDER BY 名键"
        ).fetchall()
        assert [x["名键"] for x in 行] == ["skew.long", "skew.short"]
        assert {x["TTL秒"] for x in 行} == {1, 3600}
        assert all(x["态"] == "活" for x in 行)
