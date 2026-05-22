"""
Recent-form tracker: EWMA of win/loss + per-map win-rate.

Half-life is configurable (default 45 days). Form weight at age d is
0.5 ** (d / half_life). LAN matches are weighted 1.5x.
"""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from math import log, exp


@dataclass
class FormState:
    weighted_wins: float = 0.0
    weighted_losses: float = 0.0
    last_match_date: datetime | None = None

    @property
    def win_rate(self) -> float:
        tot = self.weighted_wins + self.weighted_losses
        if tot < 1e-9:
            return 0.5
        return self.weighted_wins / tot

    @property
    def n_weighted(self) -> float:
        return self.weighted_wins + self.weighted_losses


@dataclass
class FormTracker:
    half_life_days: float = 45.0
    lan_multiplier: float = 1.5

    # Global form per team
    global_: dict = field(default_factory=dict)
    # Per-map form per team: {team: {map_name: FormState}}
    per_map: dict = field(default_factory=dict)
    # Match log per team for H2H + recent streaks: {team: list[dict]}
    recent: dict = field(default_factory=dict)

    def _decay(self, st: FormState, now: datetime):
        if st.last_match_date is None:
            return
        dt = (now - st.last_match_date).total_seconds() / 86400.0
        k = 0.5 ** (dt / self.half_life_days)
        st.weighted_wins *= k
        st.weighted_losses *= k
        st.last_match_date = now

    def record(self, team: str, opp: str, won: bool,
               date: datetime, *,
               map_name: str | None = None, lan: bool = True):
        weight = self.lan_multiplier if lan else 1.0
        if team not in self.global_:
            self.global_[team] = FormState()
        st = self.global_[team]
        self._decay(st, date)
        if won:
            st.weighted_wins += weight
        else:
            st.weighted_losses += weight
        if map_name:
            if team not in self.per_map:
                self.per_map[team] = {}
            if map_name not in self.per_map[team]:
                self.per_map[team][map_name] = FormState()
            mst = self.per_map[team][map_name]
            self._decay(mst, date)
            if won:
                mst.weighted_wins += weight
            else:
                mst.weighted_losses += weight
        if team not in self.recent:
            self.recent[team] = deque(maxlen=30)
        self.recent[team].append({"date": date, "opp": opp, "won": won,
                                   "map": map_name})

    def global_form(self, team: str, at: datetime) -> tuple[float, float]:
        """Returns (win_rate, n_weighted_matches) decayed to `at`."""
        st = self.global_.get(team)
        if not st:
            return (0.5, 0.0)
        self._decay(st, at)
        return (st.win_rate, st.n_weighted)

    def map_form(self, team: str, map_name: str,
                 at: datetime) -> tuple[float, float]:
        st = self.per_map.get(team, {}).get(map_name)
        if not st:
            return (0.5, 0.0)
        self._decay(st, at)
        return (st.win_rate, st.n_weighted)

    def h2h(self, team: str, opp: str,
            since: datetime | None = None) -> tuple[int, int]:
        wins = losses = 0
        for r in self.recent.get(team, []):
            if r["opp"] != opp:
                continue
            if since and r["date"] < since:
                continue
            if r["won"]:
                wins += 1
            else:
                losses += 1
        return (wins, losses)
