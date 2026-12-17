"""DB記録・マイグレーション・設定保存のテスト（一時DBのみ使用）。"""

import sqlite3

import core
import db


def _record(db_path, dt="2026-12-16 20:00:00", **kw):
    defaults = dict(
        region="ASIA", map_name="海峡", match_group="pvp",
        match_datetime=dt, ally_avg_wr=52.0, enemy_avg_wr=50.0,
        db_path=db_path, player_account_id=123,
        player_battles_before=1000, player_wins_before=540,
        player_solo_battles_before=500, player_div2_battles_before=300,
        player_div3_battles_before=200,
    )
    defaults.update(kw)
    return db.record_xvm_match(**defaults)


def test_record_xvm_match_deduplicates(tmp_path):
    path = tmp_path / "t.db"
    assert _record(path) is True
    assert _record(path) is False  # 同じmatch_keyは重複記録しない
    assert len(db.load_xvm_matches("ASIA", db_path=path)) == 1


def test_resolve_win_and_solo(tmp_path):
    path = tmp_path / "t.db"
    _record(path)
    outcome = db.resolve_pending_xvm_results_by_api(
        "ASIA", 123, current_battles=1001, current_wins=541,
        db_path=path, current_solo_battles=501,
        current_div2_battles=300, current_div3_battles=200,
    )
    assert outcome == "win"
    match = db.load_xvm_matches("ASIA", db_path=path)[0]
    assert match["result"] == "win"
    assert match["play_mode"] == "solo"


def test_resolve_loss_and_div2(tmp_path):
    path = tmp_path / "t.db"
    _record(path)
    outcome = db.resolve_pending_xvm_results_by_api(
        "ASIA", 123, current_battles=1001, current_wins=540,
        db_path=path, current_solo_battles=500,
        current_div2_battles=301, current_div3_battles=200,
    )
    assert outcome == "loss"
    assert db.load_xvm_matches("ASIA", db_path=path)[0]["play_mode"] == "div2"


def test_resolve_gap_two_is_unresolvable(tmp_path):
    path = tmp_path / "t.db"
    _record(path)
    outcome = db.resolve_pending_xvm_results_by_api(
        "ASIA", 123, current_battles=1002, current_wins=541, db_path=path,
    )
    assert outcome == "unresolvable"
    match = db.load_xvm_matches("ASIA", db_path=path)[0]
    assert match["result"] == ""
    assert match["result_source"] == "api_diff_unresolvable"


def test_migration_adds_columns_to_old_schema(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:
        conn.execute(
            "CREATE TABLE xvm_matches (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " match_key TEXT NOT NULL UNIQUE, region TEXT NOT NULL,"
            " map_name TEXT NOT NULL DEFAULT '', match_group TEXT NOT NULL DEFAULT '',"
            " match_datetime TEXT NOT NULL DEFAULT '', captured_at TEXT NOT NULL,"
            " ally_avg_wr REAL NOT NULL, enemy_avg_wr REAL NOT NULL,"
            " diff_wr REAL NOT NULL)"
        )
        conn.commit()
    db.init_db(path)
    with sqlite3.connect(path) as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(xvm_matches)")}
    assert {"result", "play_mode", "ally_avg_r", "ally_avg_power"} <= cols


def test_snapshot_roundtrip(tmp_path):
    path = tmp_path / "t.db"
    stats = {"battles": 100, "wins": 55, "damage_dealt": 5000000,
             "frags": 90, "survived_battles": 40, "xp": 120000,
             "planes_killed": 10}
    ships = [{"ship_id": 1, "ship_name": "大和", "tier": 10, "battles": 50,
              "wins": 30, "damage_dealt": 3000000, "frags": 50,
              "survived_battles": 20}]
    db.save_snapshot("ASIA", 123, "tester", stats, db_path=path, ship_stats=ships)
    snaps = db.load_snapshots("ASIA", 123, db_path=path)
    assert len(snaps) == 1 and snaps[0]["battles"] == 100
    latest = db.load_latest_ship_snapshot("ASIA", 123, db_path=path)
    assert latest is not None and latest[1][0]["ship_name"] == "大和"


def test_exclude_unknown_in_history_payload():
    def m(play_mode, result="win"):
        return {"match_group": "pvp", "play_mode": play_mode, "result": result,
                "diff_wr": 1.0, "ally_avg_wr": 51.0, "enemy_avg_wr": 50.0,
                "captured_at": "2026-12-16 20:00:00", "map_name": "海峡", "id": 1}
    matches = [m("solo"), m("div2"), m("")]
    payload = core.build_xvm_history_payload(
        matches, "ASIA", play_mode="all", exclude_unknown=True)
    assert payload["summary"]["play_mode_counts"]["unknown"] == 1
    assert payload["summary"]["unknown_excluded"] == 1
    assert len(payload["matches"]) == 2
    payload_all = core.build_xvm_history_payload(matches, "ASIA", play_mode="all")
    assert len(payload_all["matches"]) == 3


def test_config_save_preserves_unknown_keys():
    core.save_config({"demo_mode": True, "unknown_future_key": "keep-me"})
    core.save_config({"demo_mode": False})
    cfg = core.load_config()
    assert cfg["demo_mode"] is False
    assert cfg["unknown_future_key"] == "keep-me"


def test_clamp_helpers():
    assert core.clamp_xvm_font_size(99) == 16.0
    assert core.clamp_xvm_font_size("bad") == 13.0
    assert core.clamp_xvm_height_ratio(1) == 25
    assert core.clamp_xvm_height_ratio(None) == 60
