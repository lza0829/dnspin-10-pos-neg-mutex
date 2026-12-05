from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接
from app.modules import TTL偏斜闸, 析钉栈

api = APIRouter()


class 窗体(BaseModel):
    条数: int = Field(default=3, ge=1, le=8)
    名键: str = "svc.local"
    现在: float | None = None


class 格窗(BaseModel):
    格号: str
    格类: str = "正"
    票号: str | None = None
    现在: float | None = None


def _run(fn, *a, **kw):
    c = 连接()
    try:
        return fn(c, *a, **kw)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.get("/api/健康")
def 健康():
    return {"ok": True, "名": "析钉"}


@api.get("/api/情概况")
def 情概况():
    return _run(析钉栈.情概况)


@api.get("/api/列表/{name}")
def 列表(name: str):
    return _run(析钉栈.列表, name)


@api.post("/api/清场归零")
def 清场归零():
    return _run(析钉栈.清场归零)


@api.post("/api/灌一撮问询")
def 灌一撮问询(body: 窗体):
    return _run(析钉栈.灌一撮问询, body.条数)


@api.post("/api/扫废到期")
def 扫废到期(body: 窗体):
    return _run(析钉栈.扫废到期, body.现在)


@api.post("/api/发偏阈票")
def 发偏阈票(body: 格窗):
    return _run(TTL偏斜闸.发偏阈票, body.格号, body.格类)


@api.post("/api/偏阈扫一格")
def 偏阈扫一格(body: 格窗):
    return _run(TTL偏斜闸.扫一格, body.格号, body.票号, body.现在)


@api.get("/api/偏阈样张")
def 偏阈样张(格号: str | None = None):
    return _run(TTL偏斜闸.样张, 格号)


@api.post("/api/测试钩子/注入半写")
def 注入半写(body: 格窗):
    # 测试专用钩子：只准造残，禁止任何形式的假已废
    return _run(TTL偏斜闸.注入半写, body.格号, body.格类)


@api.post("/api/清残")
def 清残():
    return _run(TTL偏斜闸.清残)


@api.post("/api/重植TTL袋")
def 重植TTL袋():
    return _run(TTL偏斜闸.重植TTL袋)


@api.post("/api/权威刷新回填")
def 权威刷新回填(body: 窗体):
    return _run(析钉栈.权威刷新回填, body.名键)


@api.post("/api/半截回填")
def 半截回填(body: 窗体):
    return _run(析钉栈.半截回填, body.名键)


@api.get("/api/析核对")
def 析核对():
    return _run(析钉栈.析核对)
