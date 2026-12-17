"""計算ロジック（純関数）のテスト。"""

import pytest

import core
import db
from wows_api import calculate_pr, get_pr_rating_label


def test_calculate_pr_average_is_1150():
    # 全てサーバー平均ちょうどなら 700+300+150=1150
    assert calculate_pr(50000, 1.0, 50.0, 50000, 1.0, 50.0) == 1150


def test_calculate_pr_zero_expected_returns_zero():
    assert calculate_pr(50000, 1.0, 50.0, 0, 1.0, 50.0) == 0


def test_pr_rating_label_boundaries():
    assert get_pr_rating_label(2450)[0] == "Super Unicum"
    assert get_pr_rating_label(1100)[0] == "Average"
    assert get_pr_rating_label(100)[0] == "Bad"


def test_adjusted_pr_shrinks_toward_overall():
    # 戦闘数が少ないほど全体PRへ寄る
    few = core.adjusted_pr(battles=10, pr=2000, overall_pr=1200, k=30)
    many = core.adjusted_pr(battles=1000, pr=2000, overall_pr=1200, k=30)
    assert 1200 < few < many < 2000
    assert core.adjusted_pr(battles=10, pr=2000, overall_pr=1200, k=0) == 2000


def test_player_correlation_perfect_positive():
    points = [(40.0, 800, 100), (50.0, 1200, 100), (60.0, 1600, 100)]
    r, r_weighted, n, slope, intercept, x_intercept = core.player_correlation_r(points)
    assert n == 3
    assert r == pytest.approx(1.0)
    assert r_weighted == pytest.approx(1.0)
    assert slope == pytest.approx(0.025)
    assert intercept == pytest.approx(20.0)


def test_player_correlation_too_few_points():
    r, r_weighted, n, *_ = core.player_correlation_r([(50.0, 1200, 100)])
    assert (r, r_weighted, n) == (None, None, 1)


def test_combat_power_hidden_profile_is_average():
    assert core.combat_power({"hidden_profile": True}) == 5000
    assert core.combat_power({}) == 5000


def test_combat_power_strong_player_above_average():
    row = {
        "overall_wr": 60.0, "overall_pr": 2000, "overall_battles": 5000,
        "ship_wr": 60.0, "ship_pr": 2000, "ship_battles": 500,
    }
    assert core.combat_power(row) > 5000


def test_team_avg_win_rate_ignores_missing():
    rows = [{"overall_wr": 50.0}, {"overall_wr": None}, {"overall_wr": 60.0}, {}]
    assert core.team_avg_win_rate(rows) == 55.0
    assert core.team_avg_win_rate([]) is None


def test_compute_streaks():
    matches = [{"result": r} for r in ("win", "win", "loss", "win", "win", "win", "")]
    streaks = core.compute_streaks(matches)
    assert streaks["longest_win"] == 3
    assert streaks["longest_loss"] == 1
    assert streaks["current_label"] == "3 連勝中"


@pytest.mark.parametrize(
    "before,now,expected",
    [
        ((100, 50, 30), (101, 50, 30), "solo"),
        ((100, 50, 30), (100, 51, 30), "div2"),
        ((100, 50, 30), (100, 50, 31), "div3"),
        ((100, 50, 30), (100, 50, 30), ""),      # 増分なし
        ((100, 50, 30), (101, 51, 30), ""),      # 複数区分が増加
        ((-1, 50, 30), (101, 50, 30), ""),       # 未取得
        ((100, 50, 30), (102, 50, 30), ""),      # +2は一意でない
    ],
)
def test_classify_play_mode(before, now, expected):
    assert db.classify_play_mode(*before, *now) == expected
