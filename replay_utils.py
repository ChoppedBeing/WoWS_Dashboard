import json
import struct
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from wows_api import SHIP_TYPE_SHORT


def read_arena_info_safe(arena_path: Path, retries: int = 3, delay: float = 0.2) -> Dict[str, Any]:
    """tempArenaInfo.json を競合に配慮してリトライ付きで読み込む。"""
    last_exc: Optional[Exception] = None
    for attempt in range(max(1, retries)):
        try:
            text = arena_path.read_text(encoding="utf-8")
            if not text.strip():
                raise ValueError("tempArenaInfo.json が空です。")
            return json.loads(text)
        except (json.JSONDecodeError, OSError, ValueError) as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(delay)
    raise RuntimeError(f"tempArenaInfo.json の読み込みに失敗しました: {last_exc}")


def parse_replay_header(replay_path: Path) -> Dict[str, Any]:
    """wowsreplayの先頭JSONメタデータを安全に読み取る。"""
    try:
        with replay_path.open("rb") as f:
            header = f.read(12)
            if len(header) < 12:
                return {}
            _, _, json_size = struct.unpack("<III", header)
            if json_size <= 0 or json_size > 2_000_000:
                return {}
            raw_json = f.read(json_size)
        return json.loads(raw_json.decode("utf-8", errors="replace"))
    except Exception:
        return {}


def resolve_replay_player_ship(
    meta: Dict[str, Any],
    encyclopedia: Dict[str, Dict[str, Any]],
) -> Tuple[str, int, str]:
    """リプレイヘッダーと艦艇辞書から、自艦の (艦名, Tier, 艦種略称) を解決する。"""
    player_name = str(meta.get("playerName", "") or "")
    vehicles = [v for v in (meta.get("vehicles") or []) if isinstance(v, dict)]
    ship_id_str = ""
    # relation == 0 が自艦。`0 or -1` は -1 になってしまうため、明示的に判定する。
    # まず relation で探し、見つからなければプレイヤー名一致にフォールバックする。
    for v in vehicles:
        rel = v.get("relation")
        try:
            rel_int = int(rel) if rel is not None else -1
        except (TypeError, ValueError):
            rel_int = -1
        if rel_int == 0:
            ship_id_str = str(v.get("shipId", "") or "")
            break
    if not ship_id_str and player_name:
        for v in vehicles:
            if str(v.get("name", "")) == player_name:
                ship_id_str = str(v.get("shipId", "") or "")
                break

    if ship_id_str and encyclopedia and ship_id_str in encyclopedia:
        sinfo = encyclopedia[ship_id_str]
        name = str(sinfo.get("name") or meta.get("playerVehicle") or f"Ship({ship_id_str})")
        tier = int(sinfo.get("tier") or 0)
        stype_raw = str(sinfo.get("type") or "")
        stype = SHIP_TYPE_SHORT.get(stype_raw, stype_raw or "-")
        return name, tier, stype

    fallback_name = str(meta.get("playerVehicle") or "-")
    return fallback_name, 0, "-"


def scan_replays(
    replays_dir: str,
    encyclopedia: Dict[str, Dict[str, Any]],
    max_files: int = 500,
) -> List[Dict[str, Any]]:
    """replays_dir 内の .wowsreplay ヘッダーを新しい順に最大 max_files 件スキャンする。"""
    r_dir = Path(replays_dir)
    if not r_dir.exists():
        return []
    files = sorted(
        [p for p in r_dir.glob("*.wowsreplay") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:max_files]

    rows: List[Dict[str, Any]] = []
    for p in files:
        meta = parse_replay_header(p)
        if not meta:
            continue
        ship_name, tier, stype = resolve_replay_player_ship(meta, encyclopedia)
        rows.append({
            "file_path": str(p),
            "file_name": p.name,
            "dateTime": str(meta.get("dateTime", "-") or "-"),
            "mapDisplayName": str(meta.get("mapDisplayName") or meta.get("mapName") or "-"),
            "matchGroup": str(meta.get("matchGroup", "-") or "-"),
            "playerName": str(meta.get("playerName", "-") or "-"),
            "ship_name": ship_name,
            "tier": tier,
            "ship_type": stype,
            "playerVehicle": str(meta.get("playerVehicle", "-") or "-"),
            "duration": int(meta.get("duration", 0) or 0),
        })
    return rows
