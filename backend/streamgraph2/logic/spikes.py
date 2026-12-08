"""Spike detection for the Narrative Timeline daily post volume."""

from __future__ import annotations

import pandas as pd

WINDOW_DAYS = 7
MIN_HISTORY_DAYS = 3
SPIKE_Z = 2.0
# A flat baseline has zero spread; treat it as one post so z stays finite.
MIN_STD = 1.0

COLUMNS = ["count", "baseline_mean", "baseline_std", "z", "is_spike"]


def score_daily_volume(counts: pd.Series) -> pd.DataFrame:
    """Score each day's post count against the previous WINDOW_DAYS calendar days.

    counts is indexed by date. Missing calendar days count as zero posts.
    Days with fewer than MIN_HISTORY_DAYS earlier days get no z-score and are
    never spikes. The scored day is never part of its own baseline.
    """
    if counts.empty:
        return pd.DataFrame(columns=COLUMNS)

    counts = counts.groupby(pd.to_datetime(counts.index)).sum().sort_index()
    days = pd.date_range(counts.index.min(), counts.index.max(), freq="D")
    counts = counts.reindex(days, fill_value=0)

    history = counts.shift(1).rolling(WINDOW_DAYS, min_periods=MIN_HISTORY_DAYS)
    mean = history.mean()
    std = history.std()
    z = (counts - mean) / std.clip(lower=MIN_STD)

    scored = pd.DataFrame(
        {
            "count": counts.astype(int),
            "baseline_mean": mean,
            "baseline_std": std,
            "z": z,
            "is_spike": z >= SPIKE_Z,
        }
    )
    scored.index = days.date
    return scored


def top_headline(posts: pd.DataFrame) -> str:
    """Title of the highest-scoring post; the first title if no post has a score."""
    if posts.empty:
        return ""
    scores = posts["score"]
    best = scores.idxmax() if scores.notna().any() else posts.index[0]
    return str(posts.loc[best, "title"])
