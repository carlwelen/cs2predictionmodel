"""
Plackett-Luce TrueSkill ("OpenSkill") implementation.

Player has skill ~ N(mu, sigma^2). Team skill is the sum of player skills.
Game result updates all participating players' (mu, sigma) toward the
observed outcome.

Reference: Weng & Lin (2011) "A Bayesian Approximation Method for
Online Ranking", JMLR. The Plackett-Luce variant — eq. 16-18.

This is the *workhorse* fix for roster churn: when Karrigan moves from
FaZe to Falcons, his rating moves with him. Team-name Elo cannot do
this.

Stdlib only.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field

MU0 = 25.0
SIGMA0 = MU0 / 3.0          # 8.333
BETA  = SIGMA0 / 2.0        # 4.167 — perf variance per player
TAU_PL = SIGMA0 / 100.0     # 0.0833 — additive noise per game (fits faster)


@dataclass
class Player:
    mu: float = MU0
    sigma: float = SIGMA0

    def ordinal(self) -> float:
        """Conservative skill estimate (Microsoft's leaderboard formula)."""
        return self.mu - 3.0 * self.sigma


def _erf_approx(x):
    # Abramowitz & Stegun 7.1.26 — sufficient for our purposes
    return math.erf(x)


def expected_team(team_a_mus: list[float], team_b_mus: list[float],
                  team_a_sigmas: list[float], team_b_sigmas: list[float],
                  beta: float = BETA) -> float:
    """P(team A beats team B). Sum of skills, performance variance per player."""
    mu_a = sum(team_a_mus)
    mu_b = sum(team_b_mus)
    var = (sum(s ** 2 for s in team_a_sigmas)
           + sum(s ** 2 for s in team_b_sigmas)
           + (len(team_a_mus) + len(team_b_mus)) * beta ** 2)
    return 0.5 * (1.0 + math.erf((mu_a - mu_b) / math.sqrt(2.0 * var)))


def update_match(team_a: list[Player], team_b: list[Player],
                 a_won: bool, *,
                 beta: float = BETA, tau: float = TAU_PL) -> None:
    """In-place Plackett-Luce update. a_won True => team A beat team B."""
    # Augment sigmas with per-game noise (dynamic-skill term)
    for p in team_a + team_b:
        p.sigma = math.sqrt(p.sigma ** 2 + tau ** 2)

    mu_a = sum(p.mu for p in team_a)
    mu_b = sum(p.mu for p in team_b)
    var_a = sum(p.sigma ** 2 for p in team_a)
    var_b = sum(p.sigma ** 2 for p in team_b)
    c2 = var_a + var_b + (len(team_a) + len(team_b)) * beta ** 2
    c = math.sqrt(c2)

    # P(team_a > team_b) per the underlying logistic-ish model
    # Use logistic approximation: p_a = exp(mu_a/c) / (exp(mu_a/c) + exp(mu_b/c))
    e_a = math.exp(mu_a / c)
    e_b = math.exp(mu_b / c)
    Z = e_a + e_b
    p_a = e_a / Z
    p_b = e_b / Z

    # Indicator
    s_a = 1.0 if a_won else 0.0
    s_b = 1.0 - s_a

    # Per-player update (Weng & Lin Eq. 16-17)
    for p in team_a:
        delta_mu = (p.sigma ** 2 / c) * (s_a - p_a)
        eta = (p.sigma ** 2 / c2) * p_a * p_b
        p.mu = p.mu + delta_mu
        p.sigma = p.sigma * math.sqrt(max(1.0 - eta, 1e-4))
    for p in team_b:
        delta_mu = (p.sigma ** 2 / c) * (s_b - p_b)
        eta = (p.sigma ** 2 / c2) * p_a * p_b
        p.mu = p.mu + delta_mu
        p.sigma = p.sigma * math.sqrt(max(1.0 - eta, 1e-4))


@dataclass
class OpenSkill:
    """Manage a population of player ratings."""
    players: dict = field(default_factory=dict)
    beta: float = BETA
    tau: float = TAU_PL

    def get(self, name: str) -> Player:
        if name not in self.players:
            self.players[name] = Player()
        return self.players[name]

    def update(self, roster_a: list[str], roster_b: list[str],
               a_won: bool) -> None:
        ta = [self.get(p) for p in roster_a]
        tb = [self.get(p) for p in roster_b]
        update_match(ta, tb, a_won, beta=self.beta, tau=self.tau)

    def team_rating(self, roster: list[str]) -> tuple[float, float]:
        """Return (sum_mu, sum_sigma_sq) for a roster."""
        mus = []
        sigs = []
        for p in roster:
            r = self.get(p)
            mus.append(r.mu)
            sigs.append(r.sigma)
        return sum(mus), sum(s ** 2 for s in sigs)

    def predict(self, roster_a: list[str], roster_b: list[str]) -> float:
        ta = [self.get(p) for p in roster_a]
        tb = [self.get(p) for p in roster_b]
        return expected_team([p.mu for p in ta], [p.mu for p in tb],
                              [p.sigma for p in ta], [p.sigma for p in tb],
                              beta=self.beta)
