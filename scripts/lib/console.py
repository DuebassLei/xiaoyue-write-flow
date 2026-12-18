# -*- coding: utf-8 -*-
"""Windows 控制台输出兜底。

Windows 默认控制台编码是 GBK，脚本里的 ✓/✗/⚠ 等符号会触发
UnicodeEncodeError，导致质检结果打不出来、进程异常退出。
所有 CLI 入口在 import 业务模块前调用 setup()，一次性解决。
"""
from __future__ import annotations

import sys

_FIXED = False


def setup() -> None:
    """把 stdout/stderr 切到 UTF-8（幂等，重复调用无害）。"""
    global _FIXED
    if _FIXED:
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            # 已被关闭/重定向到不支持 reconfigure 的对象时忽略
            pass
    _FIXED = True
