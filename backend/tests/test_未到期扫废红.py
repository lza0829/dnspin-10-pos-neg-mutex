"""未到期禁扫：长TTL格不得进废行，被扫必红、必留红账，无证不得废绿。"""
from __future__ import annotations

import pytest


def test_长TTL未到期整窗不进废行(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 长格, 短格 = 袋["c"], 袋["闸"], 袋["长格"], 袋["短格"]
    r = 闸.扫废到期(c, 现在=袋["入时"] + 2)
    assert r["ok"]
    # 短TTL=1s 已到期可废；长TTL=3600 未到期，不得进废行
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "废"
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"] == "活"
    assert not c.execute(
        "SELECT 1 FROM 偏阈证 WHERE 格号=?", (长格,)
    ).fetchone()
    # 未到期被扫必须红：红账可回翻
    红 = c.execute(
        "SELECT * FROM 偏阈拒 WHERE 格号=? AND 原因='未到期'", (长格,)
    ).fetchall()
    assert len(红) == 1


def test_未到期废行样张按格号过滤为空(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 长格 = 袋["c"], 袋["闸"], 袋["长格"]
    # 时钟停在未到期点，长短两袋全红
    闸.扫废到期(c, 现在=袋["入时"] + 0.5)
    样张 = 闸.样张(c, 格号=长格)
    # 偏阈证栏空：无证提前废绿即错
    assert 样张["证"] == []
    # 红行按格号过滤得到该格的未到期红账
    assert all(r["格号"] == 长格 for r in 样张["拒"])
    assert any(r["原因"] == "未到期" for r in 样张["拒"])


def test_未到期持票单格扫错码TTL偏斜扫(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 长格 = 袋["c"], 袋["闸"], 袋["长格"]
    票 = 闸.发偏阈票(c, 长格)["票号"]
    with pytest.raises(ValueError) as ei:
        闸.扫一格(c, 长格, 票, 现在=袋["入时"] + 10)
    assert str(ei.value).startswith("TTL偏斜扫")
    assert "未到期" in str(ei.value)
    # 红不误废、不误耗票
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (长格,)
    ).fetchone()["态"] == "活"
    assert c.execute(
        "SELECT 态 FROM 偏阈票 WHERE 票号=?", (票,)
    ).fetchone()["态"] == "活"


def test_未到期重扫偏阈号与格号同屏可回翻(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 长格 = 袋["c"], 袋["闸"], 袋["长格"]
    闸.扫废到期(c, 现在=袋["入时"] + 0.3)
    闸.扫废到期(c, 现在=袋["入时"] + 0.6)
    扫行 = c.execute("SELECT 扫次,偏阈号 FROM 寿期扫 ORDER BY 扫次").fetchall()
    assert len(扫行) == 2
    # 寿期扫页先露偏阈号，且每行都有偏阈号（与扫次同窗落）
    assert all(r["偏阈号"].startswith("偏阈-") for r in 扫行)
    样张 = 闸.样张(c, 格号=长格)
    assert len(样张["拒"]) == 2
    assert all(r["格号"] == 长格 for r in 样张["拒"])
