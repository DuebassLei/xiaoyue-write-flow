# -*- coding: utf-8 -*-
"""平台适配器注册表。"""
from __future__ import annotations

from typing import Dict, List

from .base import PlatformAdapter
from .wechat import WechatAdapter
from .xiaohongshu import XiaohongshuAdapter

_REGISTRY: Dict[str, PlatformAdapter] = {
    "wechat": WechatAdapter(),
    "xiaohongshu": XiaohongshuAdapter(),
}


def get_adapter(name: str) -> PlatformAdapter:
    if name not in _REGISTRY:
        raise KeyError(f"未知平台：{name}，已支持：{', '.join(_REGISTRY)}")
    return _REGISTRY[name]


def list_platforms() -> List[Dict]:
    return [
        {"name": a.name, "display_name": a.display_name, "publish_ready": a.publish_ready}
        for a in _REGISTRY.values()
    ]
