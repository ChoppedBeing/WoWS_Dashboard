"""開発版とexe版で共通の、リソース／ユーザーデータ保存先。

- 開発版（.pyから起動）: これまで通り、このフォルダ内に保存する
- exe版（PyInstaller）:  設定・DB・ログを %LOCALAPPDATA%\\WoWsDashboard に保存する
- WOWS_DASHBOARD_DATA_DIR があれば、その場所を最優先する
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "WoWsDashboard"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_dir() -> Path:
    """app.py や .streamlit など、同梱リソースのある場所。"""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return Path(__file__).resolve().parent


def data_dir() -> Path:
    override = os.environ.get("WOWS_DASHBOARD_DATA_DIR", "").strip()
    if override:
        path = Path(override).expanduser()
    elif is_frozen():
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            path = Path(local_app_data) / APP_NAME
        else:
            # LOCALAPPDATAが無い異常環境では、exeの隣に保存する。
            path = Path(sys.executable).resolve().parent / "data"
    else:
        path = Path(__file__).resolve().parent

    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return data_dir() / "config.json"


def database_path() -> Path:
    return data_dir() / "wows_history.db"


def cache_dir() -> Path:
    path = data_dir() / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path

