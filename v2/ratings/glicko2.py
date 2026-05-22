"""
Glicko-2 implementation (Mark Glickman 2012).

Identical math to Valve's open-source VRS implementation
(github.com/ValveSoftware/counter-strike_regional_standings/blob/main/model/glicko.js).
Stdlib only.

Conventions
-----------
mu       : rating, public scale (1500 baseline)
phi      : rating deviation, public scale (350 default for unrated)
sigma    : volatility, default 0.06
tau      : system constant, controls volatility change (we use 0.5)
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field

TAU = 0.5
DEFAULT_MU = 1500.0
DEFAULT_PHI = 350.0
DEFAULT_SIGMA = 0.06
EPSILON = 1e-6


@dataclass
class Rating:
    mu: float = DEFAULT_MU
    phi: float = DEFAULT_PHI
    sigma: float = DEFAULT_SIGMA

    # Glicko-2 internal scale
    def to_internal(self) -> tuple[float, float]:
        return ((self.mu - 1500.0) / 173.7178,
                self.phi / 173.7178)

    @classmethod
    def from_internal(cls, mu2: float, phi2: float, sigma: float) -> "Rating":
        return cls(mu=mu2 * 173.7178 + 1500.0,
                   phi=phi2 * 173.7178,
                   sigma=sigma)

    def copy(self) -> "Rating":
        return Rating(self.mu, self.phi, self.sigma)


def _g(phi: float) -> float:
    return 1.0 / math.sqrt(1.0 + 3.0 * phi ** 2 / math.pi ** 2)


def _E(mu: float, mu_j: float, phi_j: float) -> float:
    return 1.0 / (1.0 + math.exp(-_g(phi_j) * (mu - mu_j)))


def expected_score(a: Rating, b: Rating) -> float:
    """P(a wins | a.rating, b.rating). Combines both deviations."""
    mu_a, phi_a = a.to_internal()
    mu_b, phi_b = b.to_internal()
    return _E(mu_a, mu_b, math.sqrt(phi_a ** 2 + phi_b ** 2))


def _new_sigma(sigma: float, phi: float, v: float, delta: float,
               tau: float = TAU) -> float:
    a = math.log(sigma ** 2)

    def f(x):
        ex = math.exp(x)
        num = ex * (delta ** 2 - phi ** 2 - v - ex)
        den = 2.0 * (phi ** 2 + v + ex) ** 2
        return num / den - (x - a) / (tau ** 2)

    # Illinois algorithm to find root
    A = a
    if delta ** 2 > phi ** 2 + v:
        B = math.log(delta ** 2 - phi ** 2 - v)
    else:
        k = 1
        while f(a - k * tau) < 0:
            k += 1
        B = a - k * tau

    fA, fB = f(A), f(B)
    while abs(B - A) > EPSILON:
        C = A + (A - B) * fA / (fB - fA)
        fC = f(C)
        if fC * fB <= 0:
            A, fA = B, fB
        else:
            fA = fA / 2.0
        B, fB = C, fC
    return math.exp(A / 2.0)


def update(player: Rating, games: list[tuple[Rating, float]],
           tau: float = TAU) -> Rating:
    """
    Update one rating given a list of (opponent_rating, score) pairs
    in this rating period. score = 1 (win) / 0.5 (draw) / 0 (loss).
    """
    if not games:
        # Inactivity: only phi grows
        mu, phi = player.to_internal()
        phi_star = math.sqrt(phi ** 2 + player.sigma ** 2)
        return Rating.from_internal(mu, phi_star, player.sigma)

    mu, phi = player.to_internal()
    # v = inverse of variance estimate
    v_inv = 0.0
    delta_sum = 0.0
    for opp, s in games:
        mu_j, phi_j = opp.to_internal()
        g_j = _g(phi_j)
        E_j = _E(mu, mu_j, phi_j)
        v_inv += (g_j ** 2) * E_j * (1 - E_j)
        delta_sum += g_j * (s - E_j)
    v = 1.0 / v_inv
    delta = v * delta_sum

    new_sigma = _new_sigma(player.sigma, phi, v, delta, tau=tau)
    phi_star = math.sqrt(phi ** 2 + new_sigma ** 2)
    phi_new = 1.0 / math.sqrt(1.0 / (phi_star ** 2) + 1.0 / v)
    mu_new = mu + (phi_new ** 2) * delta_sum
    return Rating.from_internal(mu_new, phi_new, new_sigma)


@dataclass
class Glicko2:
    """Manage a population of ratings."""
    ratings: dict = field(default_factory=dict)
    tau: float = TAU
    default_mu: float = DEFAULT_MU
    default_phi: float = DEFAULT_PHI
    default_sigma: float = DEFAULT_SIGMA

    def get(self, name: str) -> Rating:
        if name not in self.ratings:
            self.ratings[name] = Rating(self.default_mu,
                                        self.default_phi,
                                        self.default_sigma)
        return self.ratings[name]

    def expected(self, a: str, b: str) -> float:
        return expected_score(self.get(a), self.get(b))

    def update_period(self, games_by_player: dict, *,
                       age_inactive: bool = False):
        """games_by_player[name] = [(opp_name, score), ...] for one period.

        If age_inactive=True, applies the no-games update to all other
        teams (inflating their phi). For per-match calling, leave False
        and age teams in periodic batches via age_all() instead.
        """
        new = {}
        for name, games in games_by_player.items():
            opp_games = [(self.get(o), s) for o, s in games]
            new[name] = update(self.get(name), opp_games, tau=self.tau)
        if age_inactive:
            for name in list(self.ratings.keys()):
                if name not in games_by_player:
                    new[name] = update(self.get(name), [], tau=self.tau)
        self.ratings.update(new)

    def age_all(self, n_periods: float = 1.0):
        """Apply n empty rating periods to every team — phi inflates."""
        for name in list(self.ratings.keys()):
            r = self.get(name)
            mu, phi = r.to_internal()
            phi_star = math.sqrt(phi ** 2 + (r.sigma ** 2) * n_periods)
            self.ratings[name] = Rating.from_internal(mu, phi_star, r.sigma)
