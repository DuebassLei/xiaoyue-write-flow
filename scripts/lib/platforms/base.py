# -*- coding: utf-8 -*-
"""平台适配器基类：统一各平台的『格式化』与『发布』接口。

新增平台只需实现一个适配器并在 platforms/__init__.py 注册，
上层 new_article/build/publish 脚本无需改动。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Any


class PlatformAdapter(ABC):
    name: str = "base"
    display_name: str = "基础平台"
    # 该通道当前是否已实现完整发布能力
    publish_ready: bool = False

    @abstractmethod
    def format(self, blocks: List[Dict[str, Any]], theme: Dict, image_map: Dict[str, str] | None = None) -> str:
        """把 blocks 渲染为目标平台可用的内容（HTML 或文本）。"""
        ...

    def build_assets(self, workspace: Path, theme: Dict, inline: bool = True) -> Dict[str, str]:
        """可选：为平台生成专属产物文件，返回 {文件名: 说明} 字典。

        inline=True 表示把本地图片转成 data URI 内联进产物。
        """
        return {}

    def publish(self, workspace: Path, meta: Dict, **kwargs) -> Dict[str, Any]:
        """发布到平台，默认未实现。"""
        raise NotImplementedError(f"{self.display_name} 通道尚未实现发布能力")
