"""邻格偏斜禁串：票钉格号、邻票串扫红、票一次性；同格并发扫失败闭。"""
from __future__ import annotations

import sqlite3
import threading

import pytest

from app.modules import TTL偏斜闸


def test_邻格票禁串(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    短格, 长格 = 袋["短格"], 袋["长格"]
    邻票 = 闸.发偏阈票(c, 长格)["票号"]
    with pytest.raises(ValueError) as ei:
        闸.扫一格(c, 短格, 邻票, 现在=袋["入时"] + 9999)
    assert "邻格票禁串" in str(ei.value)
    # 串扫不动任何格，不发票对应格也未被废
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "活"
    assert c.execute(
        "SELECT 态 FROM 偏阈票 WHERE 票号=?", (邻票,)
    ).fetchone()["态"] == "活"


def test_无票提前废绿即错(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 短格 = 袋["c"], 袋["闸"], 袋["短格"]
    with pytest.raises(ValueError) as ei:
        闸.扫一格(c, 短格, None, 现在=袋["入时"] + 9999)
    assert "无票" in str(ei.value)
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "活"
    assert c.execute("SELECT COUNT(*) FROM 偏阈证").fetchone()[0] == 0


def test_票一次性用过即红(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 短格 = 袋["c"], 袋["闸"], 袋["短格"]
    票 = 闸.发偏阈票(c, 短格)["票号"]
    闸.扫一格(c, 短格, 票, 现在=袋["入时"] + 5)
    with pytest.raises(ValueError) as ei:
        闸.扫一格(c, 短格, 票, 现在=袋["入时"] + 5)
    assert "票已用" in str(ei.value)


def test_双线程扫同格失败闭(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸, 短格 = 袋["c"], 袋["闸"], 袋["短格"]
    import app.db as dbmod  # 夹具已 reload，库路径指向临时库

    c.commit()  # 确保主线程无未提交事务
    结果 = {}
    持锁 = threading.Event()
    放锁 = threading.Event()

    def 守锁方():
        cc = sqlite3.connect(dbmod.库路径, timeout=0.2)
        try:
            cc.execute("BEGIN IMMEDIATE")  # 先抢写锁并持有
            持锁.set()
            放锁.wait(timeout=5)
            cc.rollback()
        finally:
            cc.close()

    def 抢扫方():
        cc = sqlite3.connect(dbmod.库路径, timeout=0.2)
        cc.row_factory = sqlite3.Row
        try:
            持锁.wait(timeout=5)
            try:
                闸.扫废到期(cc, 现在=袋["入时"] + 5)
                结果["抢"] = "胜"
            except ValueError:
                结果["抢"] = "败"
        finally:
            cc.close()

    t1 = threading.Thread(target=守锁方)
    t2 = threading.Thread(target=抢扫方)
    t1.start(); t2.start()
    t2.join(timeout=10)
    assert 结果.get("抢") == "败"  # 锁被占：同窗失败闭，无扫次无改动
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "活"
    放锁.set()
    t1.join(timeout=10)
    # 锁释放后同一格可正常扫废，且全链路只有这一废、这一证
    闸.扫废到期(c, 现在=袋["入时"] + 5)
    assert c.execute(
        "SELECT 态 FROM 正缓存格 WHERE 格号=?", (短格,)
    ).fetchone()["态"] == "废"
    assert c.execute(
        "SELECT COUNT(*) FROM 偏阈证 WHERE 格号=?", (短格,)
    ).fetchone()[0] == 1


def test_失败闭回滚不留半截扫次(ttl_skew_ok):
    袋 = ttl_skew_ok
    c, 闸 = 袋["c"], 袋["闸"]
    闸.注入半写(c, 袋["长格"])
    before = c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0]
    with pytest.raises(ValueError):
        闸.扫废到期(c, 现在=袋["入时"] + 9999)
    after = c.execute("SELECT COUNT(*) FROM 寿期扫").fetchone()[0]
    assert before == after
