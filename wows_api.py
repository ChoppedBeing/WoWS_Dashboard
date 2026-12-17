import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from paths import cache_dir as default_cache_dir

REGION_BASE_URLS = {
    "ASIA": "https://api.worldofwarships.asia",
    "NA": "https://api.worldofwarships.com",
    "EU": "https://api.worldofwarships.eu",
}

SHIP_TYPE_LABELS = {
    "Destroyer": "駆逐艦 (DD)",
    "Cruiser": "巡洋艦 (CA/CL)",
    "Battleship": "戦艦 (BB)",
    "AirCarrier": "航空母艦 (CV)",
    "Submarine": "潜水艦 (SS)",
}

SHIP_TYPE_SHORT = {
    "Destroyer": "DD",
    "Cruiser": "CA",
    "Battleship": "BB",
    "AirCarrier": "CV",
    "Submarine": "SS",
}

NATION_LABELS = {
    "japan": "日本",
    "usa": "アメリカ",
    "ussr": "ソ連",
    "germany": "ドイツ",
    "uk": "イギリス",
    "france": "フランス",
    "italy": "イタリア",
    "pan_asia": "パンアジア",
    "europe": "ヨーロッパ",
    "netherlands": "オランダ",
    "commonwealth": "イギリス連邦",
    "pan_america": "パンアメリカ",
    "spain": "スペイン",
}

PLAYER_ID_CACHE_TTL_SECONDS = 30 * 24 * 3600

# Tier × 艦種ごとの基準期待値（wows-numbers APIが取得できない場合のフォールバック）
FALLBACK_EXPECTED_BY_TYPE_TIER = {
    "Destroyer": {
        1: (8000, 0.55, 50.0), 2: (11000, 0.60, 50.0), 3: (14000, 0.65, 50.0),
        4: (17000, 0.68, 50.0), 5: (20000, 0.70, 50.0), 6: (23000, 0.70, 50.0),
        7: (27000, 0.72, 50.0), 8: (31000, 0.72, 50.0), 9: (36000, 0.74, 50.0),
        10: (42000, 0.75, 50.0), 11: (48000, 0.78, 50.0),
    },
    "Cruiser": {
        1: (10000, 0.60, 50.0), 2: (14000, 0.65, 50.0), 3: (18000, 0.68, 50.0),
        4: (22000, 0.70, 50.0), 5: (27000, 0.72, 50.0), 6: (33000, 0.72, 50.0),
        7: (40000, 0.74, 50.0), 8: (47000, 0.75, 50.0), 9: (55000, 0.76, 50.0),
        10: (65000, 0.78, 50.0), 11: (75000, 0.80, 50.0),
    },
    "Battleship": {
        1: (15000, 0.60, 50.0), 2: (20000, 0.65, 50.0), 3: (26000, 0.68, 50.0),
        4: (33000, 0.70, 50.0), 5: (40000, 0.72, 50.0), 6: (47000, 0.72, 50.0),
        7: (55000, 0.74, 50.0), 8: (63000, 0.75, 50.0), 9: (72000, 0.76, 50.0),
        10: (82000, 0.78, 50.0), 11: (95000, 0.82, 50.0),
    },
    "AirCarrier": {
        4: (25000, 0.60, 50.0), 6: (38000, 0.68, 50.0),
        8: (56000, 0.74, 50.0), 10: (78000, 0.80, 50.0), 11: (95000, 0.85, 50.0),
    },
    "Submarine": {
        6: (22000, 0.60, 50.0), 8: (30000, 0.65, 50.0), 10: (38000, 0.70, 50.0),
    },
}


def get_expected_values(
    ship_id: str,
    ship_type: str,
    tier: int,
    expected_map: Optional[Dict[str, Dict[str, float]]] = None,
) -> Tuple[float, float, float]:
    """艦艇ごとの期待値 (avg_dmg, avg_frags, win_rate_pct) を返す"""
    if expected_map and ship_id in expected_map:
        entry = expected_map[ship_id]
        dmg = float(entry.get("average_damage_dealt", 0) or 0)
        frags = float(entry.get("average_frags", 0) or 0)
        wr = float(entry.get("win_rate", 50.0) or 50.0)
        if dmg > 0 and frags > 0 and wr > 0:
            return dmg, frags, wr

    type_table = FALLBACK_EXPECTED_BY_TYPE_TIER.get(ship_type, {})
    if tier in type_table:
        return type_table[tier]
    if type_table:
        nearest = min(type_table.keys(), key=lambda t: abs(t - tier))
        return type_table[nearest]
    return (max(tier, 1) * 5000.0, 0.70, 50.0)


def calculate_pr(
    avg_dmg: float,
    avg_frags: float,
    win_rate_pct: float,
    exp_dmg: float,
    exp_frags: float,
    exp_wr_pct: float,
) -> int:
    """WoWs Numbers 方式の Personal Rating (PR) を計算"""
    if exp_dmg <= 0 or exp_frags <= 0 or exp_wr_pct <= 0:
        return 0
    r_dmg = avg_dmg / exp_dmg
    r_frags = avg_frags / exp_frags
    r_wins = win_rate_pct / exp_wr_pct

    n_dmg = max(0.0, (r_dmg - 0.4) / 0.6)
    n_frags = max(0.0, (r_frags - 0.1) / 0.9)
    n_wins = max(0.0, (r_wins - 0.7) / 0.3)

    return round(700.0 * n_dmg + 300.0 * n_frags + 150.0 * n_wins)


def get_pr_rating_label(pr: float) -> Tuple[str, str]:
    """PR値に対応するランク名とカラーコードを返す"""
    if pr >= 2450:
        return ("Super Unicum", "#a855f7")
    if pr >= 2100:
        return ("Unicum", "#9333ea")
    if pr >= 1750:
        return ("Great", "#06b6d4")
    if pr >= 1550:
        return ("Very Good", "#10b981")
    if pr >= 1350:
        return ("Good", "#22c55e")
    if pr >= 1100:
        return ("Average", "#eab308")
    if pr >= 750:
        return ("Below Average", "#f97316")
    return ("Bad", "#ef4444")


def load_cached_encyclopedia(region: str = "ASIA", cache_dir: Optional[Path] = None) -> Dict[str, Dict[str, Any]]:
    """APIキー無しでもローカルキャッシュ済みの艦艇辞書があれば読み込む"""
    c_dir = cache_dir or default_cache_dir()
    cache_file = c_dir / f"ships_{region.lower()}.json"
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except (OSError, ValueError):
            pass
    return {}


class WowsApiError(Exception):
    """Wargaming API 呼び出し時のカスタム例外"""


class WowsApiClient:
    def __init__(
        self,
        application_id: str,
        region: str = "ASIA",
        cache_dir: Optional[Path] = None,
    ) -> None:
        self.application_id = application_id.strip()
        self.region = region.upper()
        if self.region not in REGION_BASE_URLS:
            raise ValueError(f"未対応のリージョンです: {region}")
        self.base_url = REGION_BASE_URLS[self.region]
        self.cache_dir = cache_dir or default_cache_dir()
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._thread_local = threading.local()
        self._rate_lock = threading.Lock()
        self._last_req_ts = 0.0

    def _get_session(self) -> requests.Session:
        """スレッドごとに独立した requests.Session を返す"""
        sess = getattr(self._thread_local, "session", None)
        if sess is None:
            sess = requests.Session()
            sess.headers.update({"User-Agent": "WoWs-Local-Dashboard/2.1"})
            self._thread_local.session = sess
        return sess

    def _throttle(self) -> None:
        """10 req/s 上限を超えないように制御"""
        with self._rate_lock:
            now = time.monotonic()
            wait = 0.11 - (now - self._last_req_ts)
            if wait > 0:
                time.sleep(wait)
            self._last_req_ts = time.monotonic()

    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.application_id:
            raise WowsApiError("application_id が設定されていません。")
        url = f"{self.base_url}{endpoint}"
        query = {"application_id": self.application_id}
        if params:
            query.update(params)

        self._throttle()
        sess = self._get_session()
        try:
            resp = sess.get(url, params=query, timeout=15)
            resp.raise_for_status()
            payload = resp.json()
        except requests.RequestException as exc:
            raise WowsApiError(f"API通信エラー [{endpoint}]: {exc}") from exc
        except ValueError as exc:
            raise WowsApiError(f"APIレスポンスのJSON解析に失敗しました [{endpoint}]。") from exc

        if payload.get("status") != "ok":
            err = payload.get("error", {})
            msg = err.get("message", "不明なエラー")
            code = err.get("code", "")
            raise WowsApiError(f"Wargaming APIエラー ({code}) [{endpoint}]: {msg}")

        return payload

    def search_players(self, nickname: str, limit: int = 10) -> List[Dict[str, Any]]:
        name = nickname.strip()
        if len(name) < 3:
            raise WowsApiError("プレイヤー検索は3文字以上で入力してください。")
        payload = self._get(
            "/wows/account/list/",
            {"search": name, "limit": limit, "type": "startswith"},
        )
        return payload.get("data", [])

    def resolve_exact_account_ids(self, nicknames: List[str]) -> Dict[str, Optional[int]]:
        """複数プレイヤー名から account_id を解決（TTL付きローカルキャッシュ併用）"""
        cache_file = self.cache_dir / f"player_ids_{self.region.lower()}.json"
        raw_cache: Dict[str, Any] = {}
        if cache_file.exists():
            try:
                raw_cache = json.loads(cache_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw_cache = {}

        now_ts = time.time()
        results: Dict[str, Optional[int]] = {}
        to_lookup: List[str] = []
        cache_dirty = False

        for name in nicknames:
            if not name or name.startswith(":"):
                results[name] = None
                continue
            entry = raw_cache.get(name)
            if isinstance(entry, dict):
                acc_id = entry.get("id")
                ts = float(entry.get("ts", 0) or 0)
                if acc_id is not None and (now_ts - ts) < PLAYER_ID_CACHE_TTL_SECONDS:
                    results[name] = int(acc_id)
                else:
                    to_lookup.append(name)
            elif isinstance(entry, int):
                # 旧形式キャッシュを新形式に移行しつつ利用
                results[name] = entry
                raw_cache[name] = {"id": entry, "ts": now_ts}
                cache_dirty = True
            else:
                to_lookup.append(name)

        def _fetch_one(nick: str) -> Tuple[str, Optional[int]]:
            try:
                payload = self._get(
                    "/wows/account/list/",
                    {"search": nick, "limit": 1, "type": "exact"},
                )
                data = payload.get("data", [])
                if data:
                    return nick, int(data[0]["account_id"])
            except WowsApiError:
                pass
            return nick, None

        if to_lookup:
            with ThreadPoolExecutor(max_workers=4) as pool:
                for nick, acc_id in pool.map(_fetch_one, to_lookup):
                    results[nick] = acc_id
                    if acc_id is not None:
                        raw_cache[nick] = {"id": acc_id, "ts": now_ts}
                        cache_dirty = True

        if cache_dirty:
            try:
                cache_file.write_text(json.dumps(raw_cache, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass

        return results

    def get_batch_player_info(self, account_ids: List[int]) -> Dict[str, Dict[str, Any]]:
        """最大100人分の総合戦績を1リクエストで一括取得"""
        if not account_ids:
            return {}
        ids_str = ",".join(str(i) for i in account_ids[:100])
        payload = self._get(
            "/wows/account/info/",
            {
                "account_id": ids_str,
                "fields": "account_id,nickname,hidden_profile,statistics.pvp.battles,statistics.pvp.wins,statistics.pvp.damage_dealt,statistics.pvp.frags,statistics.pvp.survived_battles",
            },
        )
        return payload.get("data", {}) or {}

    def get_batch_ship_stats_minimal(self, account_ids: List[int]) -> Dict[str, List[Dict[str, Any]]]:
        """XVM用に複数プレイヤーの艦艇別戦績（必要最小フィールドのみ）を並列取得"""
        results: Dict[str, List[Dict[str, Any]]] = {}

        def _fetch_ships(acc_id: int) -> Tuple[str, List[Dict[str, Any]]]:
            try:
                payload = self._get(
                    "/wows/ships/stats/",
                    {
                        "account_id": str(acc_id),
                        "fields": "ship_id,pvp.battles,pvp.wins,pvp.damage_dealt,pvp.frags,pvp.survived_battles",
                    },
                )
                return str(acc_id), payload.get("data", {}).get(str(acc_id)) or []
            except WowsApiError:
                return str(acc_id), []

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(_fetch_ships, aid) for aid in account_ids]
            for fut in as_completed(futures):
                sid, data = fut.result()
                results[sid] = data
        return results

    def get_player_info(self, account_id: int) -> Dict[str, Any]:
        payload = self._get(
            "/wows/account/info/",
            {
                "account_id": str(account_id),
                "language": "ja",
                "extra": "statistics.pvp_solo,statistics.pvp_div2,statistics.pvp_div3",
            },
        )
        data = payload.get("data", {}).get(str(account_id))
        if not data:
            raise WowsApiError("プレイヤーデータが見つかりませんでした。")
        if data.get("hidden_profile"):
            raise WowsApiError("このプレイヤーのプロフィールは非公開に設定されています。")
        return data

    def get_ship_stats(self, account_id: int) -> List[Dict[str, Any]]:
        payload = self._get(
            "/wows/ships/stats/",
            {
                "account_id": str(account_id),
                "language": "ja",
                "extra": "pvp_solo,pvp_div2,pvp_div3",
            },
        )
        ships = payload.get("data", {}).get(str(account_id))
        return ships or []

    def get_expected_values_map(self) -> Tuple[Dict[str, Dict[str, float]], bool]:
        """wows-numbers の期待値JSONを取得（7日間キャッシュ）。失敗時は空辞書を返す"""
        cache_file = self.cache_dir / "wows_expected.json"
        if cache_file.exists():
            age_seconds = time.time() - cache_file.stat().st_mtime
            if age_seconds < 7 * 24 * 3600:
                try:
                    with cache_file.open("r", encoding="utf-8") as f:
                        data = json.load(f)
                        if isinstance(data, dict) and data:
                            return data, True
                except (OSError, ValueError):
                    pass

        sess = self._get_session()
        for url in [
            "https://api.wows-numbers.com/personal/rating/expected/json/",
            "https://asia.wows-numbers.com/personal/rating/expected/json/",
        ]:
            try:
                resp = sess.get(url, timeout=6)
                if resp.status_code == 200:
                    payload = resp.json()
                    data = payload.get("data", {})
                    if isinstance(data, dict) and data:
                        with cache_file.open("w", encoding="utf-8") as f:
                            json.dump(data, f)
                        return data, True
            except Exception:
                continue
        return {}, False

    def get_encyclopedia_ships(self, force_refresh: bool = False) -> Dict[str, Dict[str, Any]]:
        """艦艇辞書データをローカルに7日間キャッシュして返す"""
        cache_file = self.cache_dir / f"ships_{self.region.lower()}.json"
        if not force_refresh and cache_file.exists():
            age_seconds = time.time() - cache_file.stat().st_mtime
            if age_seconds < 7 * 24 * 3600:
                try:
                    with cache_file.open("r", encoding="utf-8") as f:
                        return json.load(f)
                except (OSError, ValueError):
                    pass

        ships_dict: Dict[str, Dict[str, Any]] = {}
        page_no = 1
        while True:
            payload = self._get(
                "/wows/encyclopedia/ships/",
                {
                    "fields": "ship_id,name,tier,type,nation,is_premium,is_special",
                    "language": "ja",
                    "limit": 100,
                    "page_no": page_no,
                },
            )
            page_data = payload.get("data", {})
            for sid, sinfo in page_data.items():
                if sinfo:
                    ships_dict[str(sid)] = sinfo

            meta = payload.get("meta", {})
            page_total = meta.get("page_total", 1)
            if page_no >= page_total:
                break
            page_no += 1

        with cache_file.open("w", encoding="utf-8") as f:
            json.dump(ships_dict, f, ensure_ascii=False)

        return ships_dict
