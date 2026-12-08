"""Tests for Narrative Timeline spike detection (streamgraph2.logic.spikes)."""

import math
import os
import sys
from datetime import date, timedelta

import pandas as pd
import pytest

_BACKEND = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

from streamgraph2.logic.spikes import score_daily_volume, top_headline  # noqa: E402

START = date(2024, 1, 1)


def daily(counts):
    """Consecutive daily counts starting at START."""
    return pd.Series(counts, index=[START + timedelta(days=i) for i in range(len(counts))])


def spike_days(scored):
    return [d for d, row in scored.iterrows() if row["is_spike"]]


# ── Baseline excludes the day being scored ───────────────────


def test_large_spike_is_not_hidden_by_its_own_day():
    scored = score_daily_volume(daily([10, 12, 9, 11, 10, 10, 11, 1000]))

    last = scored.iloc[-1]
    # Old logic capped z at 6 / sqrt(7) = 2.268 because the spike was in its own window.
    assert last["z"] > 100
    assert spike_days(scored) == [START + timedelta(days=7)]


def test_ordinary_day_is_not_a_spike():
    scored = score_daily_volume(daily([10, 12, 9, 11, 10, 10, 11, 11]))

    assert spike_days(scored) == []


# ── Insufficient history ─────────────────────────────────────


def test_days_with_under_three_days_of_history_are_not_scored():
    scored = score_daily_volume(daily([10, 10, 5000]))

    assert scored["z"].isna().all()
    assert spike_days(scored) == []


def test_three_days_of_history_is_enough():
    scored = score_daily_volume(daily([10, 11, 9, 5000]))

    assert spike_days(scored) == [START + timedelta(days=3)]


# ── Missing calendar days ────────────────────────────────────


def test_missing_calendar_days_count_as_zero_posts():
    counts = pd.Series(
        [10, 10, 10, 10],
        index=[START, START + timedelta(days=1), START + timedelta(days=2), START + timedelta(days=7)],
    )

    scored = score_daily_volume(counts)

    assert list(scored.index) == [START + timedelta(days=i) for i in range(8)]
    assert scored.loc[START + timedelta(days=4), "count"] == 0
    # Baseline for day 8 is the previous 7 calendar days: 10, 10, 10, 0, 0, 0, 0.
    assert scored.loc[START + timedelta(days=7), "baseline_mean"] == pytest.approx(30 / 7)


# ── Zero standard deviation ──────────────────────────────────


def test_jump_after_a_perfectly_flat_week_is_flagged():
    scored = score_daily_volume(daily([10] * 7 + [30]))

    last = scored.iloc[-1]
    assert last["baseline_std"] == 0
    assert math.isfinite(last["z"])
    assert last["is_spike"]


def test_small_change_after_a_flat_week_is_not_flagged():
    scored = score_daily_volume(daily([10] * 7 + [11]))

    assert math.isfinite(scored.iloc[-1]["z"])
    assert spike_days(scored) == []


# ── Empty dataset ────────────────────────────────────────────


def test_empty_volume_returns_no_rows():
    scored = score_daily_volume(pd.Series([], dtype="int64"))

    assert scored.empty
    assert spike_days(scored) == []


# ── Missing values in headlines ──────────────────────────────


def test_top_headline_picks_the_highest_score():
    posts = pd.DataFrame({"title": ["low", "high", "none"], "score": [1, 50, float("nan")]})

    assert top_headline(posts) == "high"


def test_top_headline_survives_all_missing_scores():
    posts = pd.DataFrame({"title": ["first", "second"], "score": [float("nan"), float("nan")]})

    assert top_headline(posts) == "first"


def test_top_headline_of_no_posts_is_empty():
    assert top_headline(pd.DataFrame({"title": [], "score": []})) == ""
