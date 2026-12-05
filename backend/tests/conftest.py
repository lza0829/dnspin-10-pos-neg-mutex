"""TTL 偏斜闸场景夹具。

- ttl_skew_ok：独立临时库，已清场并分键植入短TTL=1s/长TTL=3600 两袋。
- ttl_skew_torn：在 ok 基础上经测试钩子把长TTL格打成半写残格。
时钟一律走 TTL偏斜闸.注入时钟 钩子，可重复注入，用后还原。
"""
from __future__ import annotations

import importlib
import os
import tempfile

import pytest


@pytest.fixture()
def ttl_skew_ok(monkeypatch):
    临时 = tempfile.TemporaryDirectory()
    monkeypatch.setenv("数据目录", 临时.name)
    import app.db as db
    importlib.reload(db)
    from app.modules import 析钉栈, TTL偏斜闸

    c = db.连接()
    析钉栈.初始化(c)
    析钉栈.清场归零(c)
    TTL偏斜闸.注入时钟(None)
    入时 = c.execute(
        "SELECT MIN(入时) FROM 正缓存格 WHERE 名键 LIKE 'skew.%'"
    ).fetchone()[0]
    yield {
        "c": c,
        "入时": 入时,
        "栈": 析钉栈,
        "闸": TTL偏斜闸,
        "短格": c.execute(
            "SELECT 格号 FROM 正缓存格 WHERE 名键='skew.short'"
        ).fetchone()["格号"],
        "长格": c.execute(
            "SELECT 格号 FROM 正缓存格 WHERE 名键='skew.long'"
        ).fetchone()["格号"],
    }
    TTL偏斜闸.注入时钟(None)
    c.close()
    临时.cleanup()


@pytest.fixture()
def ttl_skew_torn(ttl_skew_ok):
    闸 = ttl_skew_ok["闸"]
    c = ttl_skew_ok["c"]
    闸.注入半写(c, ttl_skew_ok["长格"])
    ttl_skew_ok["残格"] = ttl_skew_ok["长格"]
    return ttl_skew_ok


@pytest.fixture(autouse=True)
def _隔离默认库(monkeypatch):
    """不使用 ttl_skew_* 夹具的测试（如 test_主链）也落到临时库，互不串袋。"""
    临时 = tempfile.TemporaryDirectory()
    monkeypatch.setenv("数据目录", 临时.name)
    import app.db as db

    importlib.reload(db)
    yield
    临时.cleanup()
