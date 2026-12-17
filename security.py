"""ローカルAPI向けの最小限のCSRF/Origin対策（純関数中心）。

脅威モデル: サーバーは127.0.0.1のみで待ち受けるが、利用者が開いた
外部Webサイトからブラウザ経由でローカルAPIを叩かれる（CSRF /
DNSリバインディング）ことを防ぐ。同一PC上の別プロセスは対象外
（その時点で設定ファイル自体を読めるため）。
"""

from __future__ import annotations

import hmac
import secrets
from typing import Optional
from urllib.parse import urlparse

CSRF_HEADER = "x-csrf-token"
LOCAL_HOSTNAMES = {"127.0.0.1", "localhost", "::1"}
# トークン不要のGET（秘密情報を含まない）。healthはランチャーの
# 生存確認・旧サーバー判定に使うため無認証のままにする。
PUBLIC_GET_PATHS = {"/api/health", "/api/csrf-token"}
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def generate_csrf_token() -> str:
    """サーバー起動ごとに変わるCSRFトークンを生成する。"""
    return secrets.token_urlsafe(32)


def hostname_of(host_header: Optional[str]) -> str:
    """Hostヘッダからホスト名だけを取り出す（ポート・IPv6括弧を除去）。"""
    host = str(host_header or "").strip().lower()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end] if end > 0 else host
    return host.rsplit(":", 1)[0] if ":" in host else host


def is_local_host(host_header: Optional[str]) -> bool:
    return hostname_of(host_header) in LOCAL_HOSTNAMES


def origin_is_local(origin: Optional[str]) -> bool:
    """Originがローカル（127.0.0.1/localhost）のhttpオリジンか。

    開発時のViteプロキシ（localhost:5173 → 127.0.0.1:8000）のように
    ポートや表記が違うローカル同士も許可する。外部サイトのOriginは
    ここで落ちる。Origin無し（ランチャー等の非ブラウザ）は呼び出し側で扱う。
    """
    if not origin:
        return False
    parsed = urlparse(origin.strip())
    return parsed.scheme == "http" and (parsed.hostname or "").lower() in LOCAL_HOSTNAMES


def token_matches(supplied: Optional[str], expected: str) -> bool:
    if not supplied or not expected:
        return False
    return hmac.compare_digest(str(supplied), expected)


def requires_csrf_token(method: str, path: str) -> bool:
    """状態変更系は全て、GETは秘密・個人データを含むもの全てにトークン必須。

    公開GETはhealth（バージョンのみ）とcsrf-token取得だけ。
    CSVダウンロードもGETだがトークン必須とし、フロントはfetchで取得する。
    """
    if not path.startswith("/api/"):
        return False
    if method.upper() in MUTATING_METHODS:
        return True
    if method.upper() == "GET":
        return path not in PUBLIC_GET_PATHS
    return False
