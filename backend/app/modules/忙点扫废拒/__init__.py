"""旧空桩目录改挂：扫废闸实装于 app.modules.TTL偏斜闸，本目录仅留指针。"""
from app.modules.TTL偏斜闸 import *  # noqa: F401,F403
from app.modules.TTL偏斜闸 import 扫废到期, 扫一格, 发偏阈票  # noqa: F401
