from __future__ import annotations

from fastapi import Request

from app.core.config import Settings


def get_app_settings(request: Request) -> Settings:
    """从应用实例取配置，保证测试中传入的 Settings 生效。"""
    settings: Settings = request.app.state.settings
    return settings
