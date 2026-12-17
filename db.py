import json
import math
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from paths import database_path

DEFAULT_DB_PATH = database_path()

# init_db 済みのDBパス（自動更新のたびに CREATE TABLE 群を走らせないため）
_INITIALIZED_DB_PATHS: set = set()


def _json_safe(obj: Any) -> Any:
    """JSON化できない値（NaN/Inf、numpy型など）を安全な値に変換する。"""
    if obj is None or isinstance(obj, (str, bool, int)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    # numpy スカラー等（.item() で Python 型に変換できるもの）
    item = getattr(obj, "item", None)
    if callable(item):
        try:
            return _json_safe(item())
        except Exception:
            pass
    return str(obj)


def _ensure_xvm_columns(conn: sqlite3.Connection) -> None:
    """既存の xvm_matches テーブルに不足カラムがあれば追加する（後方互換マイグレーション）"""
    cur = conn.execute("PRAGMA table_info(xvm_matches)")
    existing = {row[1] for row in cur.fetchall()}
    migrations = [
        ("result", "TEXT NOT NULL DEFAULT ''"),
        ("player_account_id", "INTEGER NOT NULL DEFAULT 0"),
        ("player_battles_before", "INTEGER NOT NULL DEFAULT 0"),
        ("player_wins_before", "INTEGER NOT NULL DEFAULT 0"),
        ("result_source", "TEXT NOT NULL DEFAULT ''"),
        # 自分と同じ分艦隊のメンバー名（JSON配列文字列）。この列追加前の記録は空。
        ("division_members", "TEXT NOT NULL DEFAULT ''"),
        # ソロ/プラ分類。''=不明（過去記録・判定不可）、'solo' / 'div2' / 'div3'。
        # tempArenaInfo.json に分隊情報はないため、勝敗解決時に個人戦績の
        # pvp_solo / pvp_div2 / pvp_div3 戦闘数の増分から判定して入れる。
        ("play_mode", "TEXT NOT NULL DEFAULT ''"),
        # 記録時点の内訳戦闘数スナップショット。-1 は未取得（判定不可）。
        ("player_solo_battles_before", "INTEGER NOT NULL DEFAULT -1"),
        ("player_div2_battles_before", "INTEGER NOT NULL DEFAULT -1"),
        ("player_div3_battles_before", "INTEGER NOT NULL DEFAULT -1"),
        # 味方/敵の平均r（勝率×PR相関係数）。記録開始前のマッチはNULL。
        ("ally_avg_r", "REAL"),
        ("ally_avg_power", "REAL"),
        ("enemy_avg_power", "REAL"),
        ("enemy_avg_r", "REAL"),
        ("ally_avg_r_weighted", "REAL"),
        ("enemy_avg_r_weighted", "REAL"),
    ]
    for col_name, col_def in migrations:
        if col_name not in existing:
            conn.execute(f"ALTER TABLE xvm_matches ADD COLUMN {col_name} {col_def}")


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    db_path = Path(db_path)
    cache_key = str(db_path.resolve()) if db_path.parent.exists() else str(db_path)
    if cache_key in _INITIALIZED_DB_PATHS and db_path.exists():
        return
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                region TEXT NOT NULL,
                account_id INTEGER NOT NULL,
                nickname TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                battles INTEGER NOT NULL,
                wins INTEGER NOT NULL,
                damage_dealt INTEGER NOT NULL,
                frags INTEGER NOT NULL,
                survived_battles INTEGER NOT NULL,
                xp INTEGER NOT NULL,
                planes_killed INTEGER NOT NULL
            )
            """
        )
        # 艦艇別スナップショット（区間成績の基準）。snapshots 1件に艦艇ごと1行。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS snapshot_ships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
                ship_id INTEGER NOT NULL,
                ship_name TEXT NOT NULL DEFAULT '',
                tier INTEGER NOT NULL DEFAULT 0,
                battles INTEGER NOT NULL DEFAULT 0,
                wins INTEGER NOT NULL DEFAULT 0,
                damage_dealt INTEGER NOT NULL DEFAULT 0,
                frags INTEGER NOT NULL DEFAULT 0,
                survived_battles INTEGER NOT NULL DEFAULT 0,
                UNIQUE(snapshot_id, ship_id)
            )
            """
        )
        # XVMで読み込んだ実マッチのチーム平均勝率履歴。
        # match_key で重複記録を防ぐ（自動更新・再読込・戦闘後の保持表示対策）。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS xvm_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_key TEXT NOT NULL UNIQUE,
                region TEXT NOT NULL,
                map_name TEXT NOT NULL DEFAULT '',
                match_group TEXT NOT NULL DEFAULT '',
                match_datetime TEXT NOT NULL DEFAULT '',
                captured_at TEXT NOT NULL,
                ally_avg_wr REAL NOT NULL,
                enemy_avg_wr REAL NOT NULL,
                diff_wr REAL NOT NULL,
                result TEXT NOT NULL DEFAULT '',
                player_account_id INTEGER NOT NULL DEFAULT 0,
                player_battles_before INTEGER NOT NULL DEFAULT 0,
                player_wins_before INTEGER NOT NULL DEFAULT 0,
                result_source TEXT NOT NULL DEFAULT '',
                division_members TEXT NOT NULL DEFAULT '',
                play_mode TEXT NOT NULL DEFAULT '',
                player_solo_battles_before INTEGER NOT NULL DEFAULT -1,
                player_div2_battles_before INTEGER NOT NULL DEFAULT -1,
                player_div3_battles_before INTEGER NOT NULL DEFAULT -1,
                ally_avg_r REAL,
                ally_avg_power REAL,
                enemy_avg_power REAL,
                enemy_avg_r REAL,
                ally_avg_r_weighted REAL,
                enemy_avg_r_weighted REAL
            )
            """
        )
        _ensure_xvm_columns(conn)

        # マッチングした全ユーザーの勝率×PR相関係数rの記録（将来分析用）。
        # r定義: ランダム戦10戦以上の艦艇を対象にしたPearson相関（通常/戦闘数加重）。
        # 非公開プロフィール・計算不能は corr_r NULL で行だけ残す。
        # match_key は xvm_matches と共通で、勝敗・区分と突き合わせできる。
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS xvm_player_r (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_key TEXT NOT NULL,
                region TEXT NOT NULL DEFAULT '',
                account_id INTEGER NOT NULL DEFAULT 0,
                nickname TEXT NOT NULL DEFAULT '',
                side TEXT NOT NULL DEFAULT '',
                overall_wr REAL,
                overall_pr REAL,
                overall_battles INTEGER,
                avg_tier REAL,
                corr_r REAL,
                corr_r_weighted REAL,
                corr_ship_count INTEGER NOT NULL DEFAULT 0,
                corr_slope REAL,
                corr_intercept REAL,
                corr_x_intercept REAL,
                captured_at TEXT NOT NULL,
                UNIQUE(match_key, account_id, nickname)
            )
            """
        )
        _ensure_player_r_columns(conn)

        # リロードやセッションリセット時にも直前のXVM表示を復元するための永続状態テーブル
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS xvm_last_state (
                region TEXT PRIMARY KEY,
                match_meta_json TEXT NOT NULL,
                ally_json TEXT NOT NULL,
                enemy_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    _INITIALIZED_DB_PATHS.add(cache_key)


def _ensure_player_r_columns(conn: sqlite3.Connection) -> None:
    """既存の xvm_player_r テーブルに回帰パラメータ列がなければ追加する。"""
    cur = conn.execute("PRAGMA table_info(xvm_player_r)")
    existing = {row[1] for row in cur.fetchall()}
    for col_name in ("corr_slope", "corr_intercept", "corr_x_intercept"):
        if col_name not in existing:
            conn.execute(f"ALTER TABLE xvm_player_r ADD COLUMN {col_name} REAL")


def save_snapshot(
    region: str,
    account_id: int,
    nickname: str,
    pvp_stats: Dict[str, Any],
    db_path: Path = DEFAULT_DB_PATH,
    ship_stats: Optional[List[Dict[str, Any]]] = None,
) -> int:
    """総合スナップショットを保存する。ship_stats を渡すと艦艇別も保存する。"""
    init_db(db_path)
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO snapshots (
                region, account_id, nickname, captured_at,
                battles, wins, damage_dealt, frags,
                survived_battles, xp, planes_killed
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                region,
                int(account_id),
                nickname,
                now_iso,
                int(pvp_stats.get("battles", 0) or 0),
                int(pvp_stats.get("wins", 0) or 0),
                int(pvp_stats.get("damage_dealt", 0) or 0),
                int(pvp_stats.get("frags", 0) or 0),
                int(pvp_stats.get("survived_battles", 0) or 0),
                int(pvp_stats.get("xp", 0) or 0),
                int(pvp_stats.get("planes_killed", 0) or 0),
            ),
        )
        snapshot_id = int(cur.lastrowid)
        if ship_stats:
            conn.executemany(
                """
                INSERT OR REPLACE INTO snapshot_ships (
                    snapshot_id, ship_id, ship_name, tier,
                    battles, wins, damage_dealt, frags, survived_battles
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        snapshot_id,
                        int(s.get("ship_id", 0) or 0),
                        str(s.get("ship_name", "") or ""),
                        int(s.get("tier", 0) or 0),
                        int(s.get("battles", 0) or 0),
                        int(s.get("wins", 0) or 0),
                        int(s.get("damage_dealt", 0) or 0),
                        int(s.get("frags", 0) or 0),
                        int(s.get("survived_battles", 0) or 0),
                    )
                    for s in ship_stats
                    if int(s.get("ship_id", 0) or 0) > 0
                ],
            )
        conn.commit()
    return snapshot_id


def load_snapshots(
    region: str,
    account_id: int,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT * FROM snapshots
            WHERE region = ? AND account_id = ?
            ORDER BY captured_at ASC
            """,
            (region, int(account_id)),
        )
        return [dict(row) for row in cur.fetchall()]


def load_latest_ship_snapshot(
    region: str,
    account_id: int,
    db_path: Path = DEFAULT_DB_PATH,
) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    """艦艇別データを持つ最新のスナップショットと、その艦艇別行を返す。"""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT s.* FROM snapshots s
            WHERE s.region = ? AND s.account_id = ?
              AND EXISTS (SELECT 1 FROM snapshot_ships ss WHERE ss.snapshot_id = s.id)
            ORDER BY s.captured_at DESC, s.id DESC
            LIMIT 1
            """,
            (region, int(account_id)),
        )
        snap = cur.fetchone()
        if snap is None:
            return None
        snap_dict = dict(snap)
        cur = conn.execute(
            "SELECT * FROM snapshot_ships WHERE snapshot_id = ? ORDER BY battles DESC",
            (snap_dict["id"],),
        )
        return snap_dict, [dict(row) for row in cur.fetchall()]


def record_xvm_match(
    region: str,
    map_name: str,
    match_group: str,
    match_datetime: str,
    ally_avg_wr: float,
    enemy_avg_wr: float,
    db_path: Path = DEFAULT_DB_PATH,
    player_account_id: int = 0,
    player_battles_before: int = 0,
    player_wins_before: int = 0,
    division_members: Optional[List[str]] = None,
    player_solo_battles_before: int = -1,
    player_div2_battles_before: int = -1,
    player_div3_battles_before: int = -1,
    ally_avg_r: Optional[float] = None,
    ally_avg_power: Optional[float] = None,
    enemy_avg_power: Optional[float] = None,
    enemy_avg_r: Optional[float] = None,
    ally_avg_r_weighted: Optional[float] = None,
    enemy_avg_r_weighted: Optional[float] = None,
    player_r_rows: Optional[List[Dict[str, Any]]] = None,
) -> bool:
    """XVM実マッチのチーム平均勝率を記録する。重複時は False を返す。

    division_members は自分と同じ分艦隊のメンバー名（自分を除く）。
    既に記録済みのマッチでメンバーが未記録の場合は、後から補完する。
    player_*_battles_before は記録時点のソロ/2人/3人分艦隊の戦闘数
    （-1 は未取得）。勝敗解決時の増分からソロ/プラを判定するために保持し、
    既存記録で未取得（-1）なら後から補完する（現行版が先に記録した場合）。
    ally/enemy_avg_r は味方/敵の平均r。player_r_rows は全ユーザーのr記録行
    （xvm_player_r へ INSERT OR IGNORE で入れ、再記録では増えない。
    現行版が先にマッチを記録していた場合の補完も兼ねる）。
    """
    init_db(db_path)
    now = datetime.now()
    if match_datetime:
        match_key = f"{region}|{match_datetime}|{map_name}|{match_group}"
    else:
        match_key = (
            f"{region}|{now.strftime('%Y-%m-%d')}|{map_name}|{match_group}"
            f"|{ally_avg_wr:.1f}|{enemy_avg_wr:.1f}"
        )
    members = [str(m).strip() for m in (division_members or []) if str(m).strip()]
    members_json = json.dumps(members, ensure_ascii=False) if members else ""
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO xvm_matches (
                match_key, region, map_name, match_group, match_datetime,
                captured_at, ally_avg_wr, enemy_avg_wr, diff_wr,
                result, player_account_id, player_battles_before, player_wins_before, result_source,
                division_members,
                player_solo_battles_before, player_div2_battles_before,
                player_div3_battles_before,
                ally_avg_r, enemy_avg_r, ally_avg_r_weighted, enemy_avg_r_weighted,
                ally_avg_power, enemy_avg_power
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match_key,
                region,
                map_name or "",
                match_group or "",
                match_datetime or "",
                now.strftime("%Y-%m-%d %H:%M:%S"),
                float(ally_avg_wr),
                float(enemy_avg_wr),
                float(ally_avg_wr) - float(enemy_avg_wr),
                int(player_account_id or 0),
                int(player_battles_before or 0),
                int(player_wins_before or 0),
                # ランダム戦以外は pvp 戦闘数の差分では判定できないため手動記録のみ
                "" if (match_group or "") == "pvp" else "manual_only",
                members_json,
                int(player_solo_battles_before),
                int(player_div2_battles_before),
                int(player_div3_battles_before),
                ally_avg_r,
                enemy_avg_r,
                ally_avg_r_weighted,
                enemy_avg_r_weighted,
                ally_avg_power,
                enemy_avg_power,
            ),
        )
        inserted = cur.rowcount > 0
        if not inserted and members_json and members_json != "[]":
            # 記録済みマッチへの補完・手動選択の修正反映
            conn.execute(
                "UPDATE xvm_matches SET division_members = ? WHERE match_key = ?",
                (members_json, match_key),
            )
        if not inserted:
            # 内訳スナップショットの補完（現行版が先に記録して未取得の場合）。
            # 既に取得済みの値は上書きしない。
            for col, value in (
                ("player_solo_battles_before", player_solo_battles_before),
                ("player_div2_battles_before", player_div2_battles_before),
                ("player_div3_battles_before", player_div3_battles_before),
            ):
                if int(value) >= 0:
                    conn.execute(
                        f"UPDATE xvm_matches SET {col} = ?"
                        f" WHERE match_key = ? AND {col} < 0",
                        (int(value), match_key),
                    )
            # 平均rの補完（現行版が先に記録してNULLの場合）。既存値は上書きしない。
            for col, value in (
                ("ally_avg_r", ally_avg_r),
                ("ally_avg_power", ally_avg_power),
                ("enemy_avg_power", enemy_avg_power),
                ("enemy_avg_r", enemy_avg_r),
                ("ally_avg_r_weighted", ally_avg_r_weighted),
                ("enemy_avg_r_weighted", enemy_avg_r_weighted),
            ):
                if value is not None:
                    conn.execute(
                        f"UPDATE xvm_matches SET {col} = ?"
                        f" WHERE match_key = ? AND {col} IS NULL",
                        (float(value), match_key),
                    )
        if player_r_rows:
            captured_at = now.strftime("%Y-%m-%d %H:%M:%S")
            conn.executemany(
                """
                INSERT OR IGNORE INTO xvm_player_r (
                    match_key, region, account_id, nickname, side,
                    overall_wr, overall_pr, overall_battles, avg_tier,
                    corr_r, corr_r_weighted, corr_ship_count,
                    corr_slope, corr_intercept, corr_x_intercept, captured_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        match_key,
                        region,
                        int(r.get("account_id") or 0),
                        str(r.get("nickname", "") or ""),
                        str(r.get("side", "") or ""),
                        r.get("overall_wr"),
                        r.get("overall_pr"),
                        r.get("overall_battles"),
                        r.get("avg_tier"),
                        r.get("corr_r"),
                        r.get("corr_r_weighted"),
                        int(r.get("corr_ship_count", 0) or 0),
                        r.get("corr_slope"),
                        r.get("corr_intercept"),
                        r.get("corr_x_intercept"),
                        captured_at,
                    )
                    for r in player_r_rows
                ],
            )
        conn.commit()
        return inserted


def update_xvm_match_result(
    match_id: int,
    result: str,
    result_source: str = "manual",
    db_path: Path = DEFAULT_DB_PATH,
) -> bool:
    """指定した XVM マッチの勝敗 ('win' / 'loss' / 'draw' / '') を更新する。"""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE xvm_matches SET result = ?, result_source = ? WHERE id = ?",
            (result, result_source, int(match_id)),
        )
        conn.commit()
        return cur.rowcount > 0


def update_xvm_match_play_mode(
    match_id: int,
    play_mode: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> bool:
    """指定した XVM マッチのソロ/プラ区分を手動修正する。

    play_mode は 'solo' / 'div2' / 'div3' / ''（不明に戻す）。
    """
    if play_mode not in ("solo", "div2", "div3", ""):
        return False
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE xvm_matches SET play_mode = ? WHERE id = ?",
            (play_mode, int(match_id)),
        )
        conn.commit()
        return cur.rowcount > 0


def classify_play_mode(
    solo_before: int, div2_before: int, div3_before: int,
    solo_now: int, div2_now: int, div3_now: int,
) -> str:
    """内訳戦闘数の増分からソロ/プラを判定する。

    ちょうど1区分だけ +1 で他が ±0 のときだけ 'solo' / 'div2' / 'div3'。
    未取得（-1）・複数区分の増減・増分なし等は ''（不明）。
    """
    befores = (solo_before, div2_before, div3_before)
    nows = (solo_now, div2_now, div3_now)
    if any(v < 0 for v in befores + nows):
        return ""
    deltas = tuple(now - before for before, now in zip(befores, nows))
    modes = ("solo", "div2", "div3")
    hits = [modes[i] for i, d in enumerate(deltas) if d == 1]
    if len(hits) == 1 and all(d in (0, 1) for d in deltas):
        return hits[0]
    return ""


def resolve_pending_xvm_results_by_api(
    region: str,
    account_id: int,
    current_battles: int,
    current_wins: int,
    db_path: Path = DEFAULT_DB_PATH,
    current_solo_battles: int = -1,
    current_div2_battles: int = -1,
    current_div3_battles: int = -1,
) -> Optional[str]:
    """勝敗未確定のランダム戦XVMマッチを、APIの戦闘数・勝利数差分から自動判定する。

    - 対象は match_group == 'pvp'（ランダム戦）のみ。ランク戦等は pvp 戦闘数に
      反映されないため、誤って次のランダム戦の結果を紐付けないよう除外する。
    - 古い未確定マッチから順に処理する。
    - 戦闘数がちょうど +1 なら勝敗を一意に判定する。
    - +2 以上進んでいたら、どの戦闘の結果か特定できないため
      result_source='api_diff_unresolvable' と印を付けて手動記録を促す
      （result は '' のまま。再処理はしない）。
    - まだ戦闘数が進んでいない（+0）マッチは未確定のまま残す。
    - 勝敗が判定できたマッチは、記録時点と現在のソロ/2人/3人分艦隊の
      戦闘数増分から play_mode（'solo'/'div2'/'div3'）も同時に判定する。
      内訳が未取得（-1）や増分が一意でない場合は ''（不明）のまま。

    戻り値: 判定できた場合は 'win'/'loss'、判定不能として印を付けた場合は
    'unresolvable'、何もしなかった場合は None。
    """
    if account_id <= 0 or current_battles <= 0:
        return None
    init_db(db_path)
    outcome: Optional[str] = None
    marked_unresolvable = False
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT id, player_battles_before, player_wins_before,
                   player_solo_battles_before, player_div2_battles_before,
                   player_div3_battles_before
            FROM xvm_matches
            WHERE region = ? AND player_account_id = ? AND result = ''
              AND player_battles_before > 0
              AND match_group = 'pvp'
              AND result_source != 'api_diff_unresolvable'
            ORDER BY captured_at ASC, id ASC
            """,
            (region, int(account_id)),
        )
        resolved_b_before: set = set()
        for row in cur.fetchall():
            b_before = int(row["player_battles_before"])
            w_before = int(row["player_wins_before"])
            gap = current_battles - b_before
            if gap <= 0:
                # まだこのマッチの結果がAPIに反映されていない（または不整合）
                continue
            if gap == 1 and b_before not in resolved_b_before:
                if current_wins == w_before + 1:
                    result = "win"
                elif current_wins == w_before:
                    result = "loss"
                else:
                    continue
                play_mode = classify_play_mode(
                    int(row["player_solo_battles_before"]),
                    int(row["player_div2_battles_before"]),
                    int(row["player_div3_battles_before"]),
                    int(current_solo_battles),
                    int(current_div2_battles),
                    int(current_div3_battles),
                )
                # 手動分類済みの区分は自動判定で上書きしない
                conn.execute(
                    "UPDATE xvm_matches SET result = ?, result_source = 'api_diff',"
                    " play_mode = CASE WHEN play_mode != '' THEN play_mode"
                    " ELSE ? END WHERE id = ?",
                    (result, play_mode, int(row["id"])),
                )
                outcome = result
                resolved_b_before.add(b_before)
            else:  # gap >= 2、または同じ戦闘数基準のマッチが複数あるため特定できない
                conn.execute(
                    "UPDATE xvm_matches SET result_source = 'api_diff_unresolvable' WHERE id = ?",
                    (int(row["id"]),),
                )
                marked_unresolvable = True
        conn.commit()
    if outcome is not None:
        return outcome
    return "unresolvable" if marked_unresolvable else None

def load_xvm_matches(
    region: Optional[str] = None,
    limit: int = 500,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """記録済みXVMマッチを古い順に返す（直近 limit 件まで）。"""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if region:
            cur = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM xvm_matches WHERE region = ?
                    ORDER BY captured_at DESC, id DESC LIMIT ?
                ) ORDER BY captured_at ASC, id ASC
                """,
                (region, int(limit)),
            )
        else:
            cur = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM xvm_matches
                    ORDER BY captured_at DESC, id DESC LIMIT ?
                ) ORDER BY captured_at ASC, id ASC
                """,
                (int(limit),),
            )
        return [dict(row) for row in cur.fetchall()]


def load_xvm_player_r(
    region: Optional[str] = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Dict[str, Any]]:
    """収集済みプレイヤーr記録を古い順にすべて返す（集計用）。"""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if region:
            cur = conn.execute(
                "SELECT * FROM xvm_player_r WHERE region = ?"
                " ORDER BY captured_at ASC, id ASC",
                (region,),
            )
        else:
            cur = conn.execute(
                "SELECT * FROM xvm_player_r ORDER BY captured_at ASC, id ASC"
            )
        return [dict(row) for row in cur.fetchall()]


def save_xvm_last_state(
    region: str,
    match_meta: Dict[str, Any],
    ally_rows: List[Dict[str, Any]],
    enemy_rows: List[Dict[str, Any]],
    db_path: Path = DEFAULT_DB_PATH,
) -> None:
    """直近のXVMマッチ表示データをSQLiteに永続化する。"""
    init_db(db_path)
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO xvm_last_state (
                region, match_meta_json, ally_json, enemy_json, updated_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                region,
                json.dumps(_json_safe(match_meta or {}), ensure_ascii=False, allow_nan=False),
                json.dumps(_json_safe(ally_rows or []), ensure_ascii=False, allow_nan=False),
                json.dumps(_json_safe(enemy_rows or []), ensure_ascii=False, allow_nan=False),
                now_iso,
            ),
        )
        conn.commit()


def load_xvm_last_state(
    region: str,
    db_path: Path = DEFAULT_DB_PATH,
) -> Optional[Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]]:
    """保存された直近のXVMマッチ表示データを読み込む。"""
    init_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "SELECT * FROM xvm_last_state WHERE region = ?",
            (region,),
        )
        row = cur.fetchone()
        if row is None:
            return None
        try:
            meta = json.loads(row["match_meta_json"])
            ally = json.loads(row["ally_json"])
            enemy = json.loads(row["enemy_json"])
            return meta, ally, enemy
        except (ValueError, TypeError):
            return None


def load_recent_ship_snapshots(
    region: str,
    account_id: int,
    limit: int = 5,
    db_path: Path = DEFAULT_DB_PATH,
) -> List[Tuple[Dict[str, Any], List[Dict[str, Any]]]]:
    """艦艇別データを持つスナップショットを新しい順に最大 limit 件返す。"""
    init_db(db_path)
    results: List[Tuple[Dict[str, Any], List[Dict[str, Any]]]] = []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT s.* FROM snapshots s
            WHERE s.region = ? AND s.account_id = ?
              AND EXISTS (SELECT 1 FROM snapshot_ships ss WHERE ss.snapshot_id = s.id)
            ORDER BY s.captured_at DESC, s.id DESC
            LIMIT ?
            """,
            (region, int(account_id), int(limit)),
        )
        snaps = [dict(row) for row in cur.fetchall()]
        for snap in snaps:
            cur = conn.execute(
                "SELECT * FROM snapshot_ships WHERE snapshot_id = ? ORDER BY battles DESC",
                (snap["id"],),
            )
            results.append((snap, [dict(row) for row in cur.fetchall()]))
    return results


def load_ship_snapshots_by_id(
    region: str,
    account_id: int,
    db_path: Path = DEFAULT_DB_PATH,
) -> Dict[int, List[Dict[str, Any]]]:
    """対象プレイヤーの艦艇別スナップショット行を snapshot_id ごとに返す。"""
    init_db(db_path)
    result: Dict[int, List[Dict[str, Any]]] = {}
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT ss.* FROM snapshot_ships ss
            JOIN snapshots s ON s.id = ss.snapshot_id
            WHERE s.region = ? AND s.account_id = ?
            ORDER BY ss.snapshot_id ASC, ss.battles DESC
            """,
            (region, int(account_id)),
        )
        for row in cur.fetchall():
            row_dict = dict(row)
            result.setdefault(int(row_dict["snapshot_id"]), []).append(row_dict)
    return result
