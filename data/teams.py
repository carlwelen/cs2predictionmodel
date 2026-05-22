"""
Team and player priors for IEM Cologne Major 2026.

Ratings are derived from HLTV 2.0 priors, VRS standings as of the April 2026
seeding cutoff, recent LAN results (BLAST, IEM Rio 2026, ESL Pro League S21),
and known roster moves leading into the event.

Schema
------
TEAMS[team_name] = {
    "tier": "S1" | "S2" | "S3",   # seeded into Stage 1 / 2 / 3
    "elo":  float,                # composite team rating, 1500 baseline
    "players": {
        player_handle: {
            "rating": float,          # HLTV 2.0 prior (last 3 months)
            "impact": float,          # impact rating prior
            "kast": float,            # 0-1
            "adr":  float,
            "role": "awp"|"rifle"|"igl"|"support"|"entry"|"lurk",
        }, ...
    },
    "map_pool": {map_name: relative_strength},  # 0.85 - 1.15
    "form": float,                # multiplier 0.92 - 1.10 (recent 30d momentum)
    "coach": str,
}
"""

MAPS = ["Mirage", "Inferno", "Nuke", "Ancient", "Anubis", "Dust2", "Train"]


def _flat_map_pool(default=1.0, **overrides):
    pool = {m: default for m in MAPS}
    pool.update(overrides)
    return pool


# ---------------------------------------------------------------------------
# Stage 3 direct invites (top 8 by VRS, 2026-04-06 cutoff)
# ---------------------------------------------------------------------------

TEAMS = {
    "Vitality": {
        "tier": "S3", "elo": 1880, "form": 1.10, "coach": "XTQZZZ",
        "players": {
            "ZywOo":  {"rating": 1.30, "impact": 1.35, "kast": 0.76, "adr": 87.0, "role": "awp"},
            "apEX":   {"rating": 0.95, "impact": 0.90, "kast": 0.71, "adr": 65.0, "role": "igl"},
            "flameZ": {"rating": 1.14, "impact": 1.20, "kast": 0.74, "adr": 80.0, "role": "entry"},
            "mezii":  {"rating": 1.06, "impact": 1.00, "kast": 0.75, "adr": 73.0, "role": "support"},
            "ropz":   {"rating": 1.18, "impact": 1.10, "kast": 0.77, "adr": 81.0, "role": "lurk"},
        },
        "map_pool": _flat_map_pool(1.05, Inferno=1.12, Nuke=1.10, Mirage=1.08, Ancient=1.06),
    },
    "Falcons": {
        "tier": "S3", "elo": 1790, "form": 1.02, "coach": "zonic",
        "players": {
            "NiKo":     {"rating": 1.18, "impact": 1.15, "kast": 0.75, "adr": 83.0, "role": "rifle"},
            "m0NESY":   {"rating": 1.20, "impact": 1.25, "kast": 0.74, "adr": 84.0, "role": "awp"},
            "TeSeS":    {"rating": 1.08, "impact": 1.00, "kast": 0.74, "adr": 76.0, "role": "rifle"},
            "kyousuke": {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 74.0, "role": "entry"},
            "karrigan": {"rating": 0.92, "impact": 0.88, "kast": 0.70, "adr": 63.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(1.03, Mirage=1.10, Nuke=1.08, Anubis=1.06),
    },
    "Spirit": {
        "tier": "S3", "elo": 1790, "form": 1.03, "coach": "hally",
        "players": {
            "donk":   {"rating": 1.28, "impact": 1.40, "kast": 0.74, "adr": 88.0, "role": "entry"},
            "sh1ro":  {"rating": 1.16, "impact": 1.05, "kast": 0.77, "adr": 78.0, "role": "awp"},
            "magixx": {"rating": 1.07, "impact": 1.00, "kast": 0.75, "adr": 74.0, "role": "support"},
            "zont1x": {"rating": 1.08, "impact": 1.05, "kast": 0.74, "adr": 76.0, "role": "rifle"},
            "tN1R":   {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 71.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(1.04, Ancient=1.10, Inferno=1.08, Mirage=1.06, Nuke=1.05),
    },
    "MOUZ": {
        "tier": "S3", "elo": 1730, "form": 0.98, "coach": "sycrone",
        "players": {
            "torzsi":   {"rating": 1.14, "impact": 1.10, "kast": 0.74, "adr": 78.0, "role": "awp"},
            "xertioN":  {"rating": 1.10, "impact": 1.12, "kast": 0.73, "adr": 77.0, "role": "entry"},
            "Jimpphat": {"rating": 1.08, "impact": 1.10, "kast": 0.73, "adr": 76.0, "role": "rifle"},
            "Brollan":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "Spinx":    {"rating": 1.06, "impact": 1.05, "kast": 0.74, "adr": 74.0, "role": "rifle"},
        },
        "map_pool": _flat_map_pool(1.02, Mirage=1.06, Inferno=1.06, Nuke=1.04),
    },
    "The MongolZ": {
        "tier": "S3", "elo": 1720, "form": 1.04, "coach": "maaRaa",
        "players": {
            "bLitz":     {"rating": 1.12, "impact": 1.15, "kast": 0.74, "adr": 78.0, "role": "rifle"},
            "Techno4K":  {"rating": 1.10, "impact": 1.12, "kast": 0.73, "adr": 76.0, "role": "rifle"},
            "910":       {"rating": 1.08, "impact": 1.10, "kast": 0.74, "adr": 75.0, "role": "awp"},
            "mzinho":    {"rating": 1.05, "impact": 1.00, "kast": 0.73, "adr": 73.0, "role": "support"},
            "cobrazera": {"rating": 1.04, "impact": 1.00, "kast": 0.72, "adr": 72.0, "role": "rifle"},
        },
        "map_pool": _flat_map_pool(1.03, Nuke=1.10, Mirage=1.07, Train=1.06),
    },
    "Natus Vincere": {
        "tier": "S3", "elo": 1715, "form": 1.00, "coach": "B1ad3",
        "players": {
            "b1t":         {"rating": 1.14, "impact": 1.10, "kast": 0.75, "adr": 78.0, "role": "rifle"},
            "Aleksib":     {"rating": 0.98, "impact": 0.95, "kast": 0.71, "adr": 67.0, "role": "igl"},
            "iM":          {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "w0nderful":   {"rating": 1.12, "impact": 1.10, "kast": 0.74, "adr": 77.0, "role": "awp"},
            "makazze":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 73.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(1.02, Inferno=1.08, Mirage=1.06, Ancient=1.05),
    },
    "FURIA": {
        "tier": "S3", "elo": 1680, "form": 1.05, "coach": "—",
        "players": {
            "yuurih":   {"rating": 1.10, "impact": 1.10, "kast": 0.74, "adr": 76.0, "role": "rifle"},
            "KSCERATO": {"rating": 1.16, "impact": 1.15, "kast": 0.75, "adr": 80.0, "role": "rifle"},
            "FalleN":   {"rating": 0.98, "impact": 0.95, "kast": 0.72, "adr": 68.0, "role": "awp"},
            "molodoy":  {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "YEKINDAR": {"rating": 1.08, "impact": 1.20, "kast": 0.71, "adr": 78.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(1.01, Ancient=1.08, Inferno=1.05, Mirage=1.04),
    },
    "Aurora": {
        "tier": "S3", "elo": 1660, "form": 1.03, "coach": "Fabre",
        "players": {
            "XANTARES": {"rating": 1.12, "impact": 1.15, "kast": 0.73, "adr": 78.0, "role": "entry"},
            "MAJ3R":    {"rating": 0.96, "impact": 0.95, "kast": 0.71, "adr": 66.0, "role": "igl"},
            "Wicadia":  {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "woxic":    {"rating": 1.10, "impact": 1.10, "kast": 0.73, "adr": 76.0, "role": "awp"},
            "soulfly":  {"rating": 1.04, "impact": 1.00, "kast": 0.72, "adr": 72.0, "role": "rifle"},
        },
        "map_pool": _flat_map_pool(1.00, Mirage=1.07, Anubis=1.06, Nuke=1.04),
    },
    "PARIVISION": {
        "tier": "S2", "elo": 1640, "form": 1.00, "coach": "—",
        "players": {
            "BELCHONOKK": {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 74.0, "role": "rifle"},
            "Jame":       {"rating": 1.08, "impact": 1.00, "kast": 0.75, "adr": 72.0, "role": "awp"},
            "nota":       {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 71.0, "role": "igl"},
            "xiELO":      {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "zweih":      {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(1.00, Train=1.08, Nuke=1.06, Inferno=1.04),
    },

    # ----- Stage 2 invites -----
    "G2": {
        "tier": "S2", "elo": 1635, "form": 0.99, "coach": "sAw",
        "players": {
            "huNter-":   {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 74.0, "role": "rifle"},
            "HeavyGod":  {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "entry"},
            "SunPayus":  {"rating": 1.08, "impact": 1.05, "kast": 0.74, "adr": 75.0, "role": "awp"},
            "matys":     {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "NertZ":     {"rating": 1.06, "impact": 1.08, "kast": 0.73, "adr": 74.0, "role": "rifle"},
        },
        "map_pool": _flat_map_pool(1.00, Inferno=1.05, Mirage=1.04),
    },
    "Astralis": {
        "tier": "S2", "elo": 1615, "form": 0.97, "coach": "ruggah",
        "players": {
            "Staehr":  {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "jabbi":   {"rating": 1.05, "impact": 1.05, "kast": 0.72, "adr": 73.0, "role": "rifle"},
            "HooXi":   {"rating": 0.92, "impact": 0.90, "kast": 0.70, "adr": 62.0, "role": "igl"},
            "phzy":    {"rating": 1.08, "impact": 1.10, "kast": 0.73, "adr": 75.0, "role": "awp"},
            "ryu":     {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "support"},
        },
        "map_pool": _flat_map_pool(0.99, Nuke=1.05, Inferno=1.04),
    },
    "FUT Esports": {
        "tier": "S2", "elo": 1600, "form": 1.02, "coach": "—",
        "players": {
            "dem0n":   {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "Krabeni": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "cmtry":   {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "igl"},
            "dziugss": {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "awp"},
            "lauNX":   {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.99, Anubis=1.05, Mirage=1.03),
    },
    "paiN": {
        "tier": "S2", "elo": 1580, "form": 1.00, "coach": "rikz",
        "players": {
            "biguzera":  {"rating": 1.08, "impact": 1.10, "kast": 0.73, "adr": 75.0, "role": "rifle"},
            "nqz":       {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "entry"},
            "snow":      {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "piriajr":   {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "awp"},
            "v$m":       {"rating": 0.96, "impact": 0.95, "kast": 0.71, "adr": 66.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.99, Ancient=1.05, Mirage=1.03),
    },
    "Legacy": {
        "tier": "S2", "elo": 1565, "form": 1.04, "coach": "—",
        "players": {
            "latto":      {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "dumau":      {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "saadzin":    {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "n1ssim":     {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "arT":        {"rating": 1.04, "impact": 1.15, "kast": 0.70, "adr": 74.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.99, Mirage=1.04, Inferno=1.03),
    },
    "Monte": {
        "tier": "S2", "elo": 1540, "form": 0.98, "coach": "—",
        "players": {
            "Gizmy":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "afro":      {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "AZUWU":     {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "awp"},
            "Bymas":     {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 74.0, "role": "entry"},
            "Rainwaker": {"rating": 0.95, "impact": 0.95, "kast": 0.70, "adr": 65.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.98),
    },
    "9z": {
        "tier": "S2", "elo": 1530, "form": 1.00, "coach": "—",
        "players": {
            "max":        {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "HUASOPEEK":  {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 74.0, "role": "entry"},
            "luchov":     {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "meyern":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "dgt":        {"rating": 0.95, "impact": 0.95, "kast": 0.71, "adr": 65.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.98),
    },

    # ----- Stage 1 invites -----
    "Liquid": {
        "tier": "S1", "elo": 1545, "form": 1.02, "coach": "flashie",
        "players": {
            "NAF":       {"rating": 1.06, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "ultimate":  {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "siuhy":     {"rating": 0.98, "impact": 0.95, "kast": 0.72, "adr": 68.0, "role": "igl"},
            "EliGE":     {"rating": 1.10, "impact": 1.15, "kast": 0.74, "adr": 77.0, "role": "rifle"},
            "malbsMd":   {"rating": 1.05, "impact": 1.10, "kast": 0.72, "adr": 73.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.99, Mirage=1.04, Anubis=1.04),
    },
    "GamerLegion": {
        "tier": "S1", "elo": 1520, "form": 1.03, "coach": "imd",
        "players": {
            "Tauson": {"rating": 1.08, "impact": 1.10, "kast": 0.73, "adr": 75.0, "role": "rifle"},
            "PR":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "REZ":    {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "awp"},
            "hypex":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "Snax":   {"rating": 0.96, "impact": 0.95, "kast": 0.71, "adr": 66.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.98),
    },
    "BIG": {
        "tier": "S1", "elo": 1510, "form": 0.97, "coach": "xenn",
        "players": {
            "tabseN":  {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "JDC":     {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "gr1ks":   {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "blameF":  {"rating": 1.10, "impact": 1.10, "kast": 0.74, "adr": 77.0, "role": "rifle"},
            "faveN":   {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 74.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.99, Inferno=1.04),
    },
    "HEROIC": {
        "tier": "S1", "elo": 1490, "form": 0.96, "coach": "TOBIZ",
        "players": {
            "yxngstxr": {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "xfl0ud":   {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "nilo":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "Chr1zN":   {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "susp":     {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.97),
    },
    "NRG": {
        "tier": "S1", "elo": 1480, "form": 1.00, "coach": "daps",
        "players": {
            "oSee":  {"rating": 1.08, "impact": 1.05, "kast": 0.73, "adr": 75.0, "role": "awp"},
            "nitr0": {"rating": 1.00, "impact": 0.95, "kast": 0.72, "adr": 68.0, "role": "igl"},
            "br0":   {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "Sonic": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "Grim":  {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.97),
    },
    "M80": {
        "tier": "S1", "elo": 1470, "form": 1.01, "coach": "dephh",
        "players": {
            "Swisher": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "slaxz-":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "s1n":     {"rating": 1.05, "impact": 1.10, "kast": 0.72, "adr": 73.0, "role": "entry"},
            "Lake":    {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "JBa":     {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.97),
    },
    "B8": {
        "tier": "S1", "elo": 1460, "form": 1.00, "coach": "Maddened",
        "players": {
            "npl":         {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "esenthial":   {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "alex666":     {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "kensizor":    {"rating": 1.06, "impact": 1.10, "kast": 0.73, "adr": 74.0, "role": "awp"},
            "s1zzi":       {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.97),
    },
    "BetBoom": {
        "tier": "S1", "elo": 1450, "form": 0.98, "coach": "Fierce",
        "players": {
            "s1ren":    {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "zorte":    {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "Magnojez": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "Boombl4":  {"rating": 0.95, "impact": 0.90, "kast": 0.71, "adr": 65.0, "role": "igl"},
            "FL4MUS":   {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.96),
    },
    "MIBR": {
        "tier": "S1", "elo": 1440, "form": 0.99, "coach": "LETN1",
        "players": {
            "brnz4n":    {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "insani":    {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "kl1m":      {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "awp"},
            "LNZ":       {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
            "venomzera": {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "rifle"},
        },
        "map_pool": _flat_map_pool(0.96),
    },
    "SINNERS": {
        "tier": "S1", "elo": 1430, "form": 1.01, "coach": "bfull",
        "players": {
            "beastik":   {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "SHOCK":     {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "kisserek":  {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "stressarN": {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
            "MoDo":      {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.96),
    },
    "TYLOO": {
        "tier": "S1", "elo": 1420, "form": 0.97, "coach": "zhokiNg",
        "players": {
            "JamYoung": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "rifle"},
            "Moseyuh":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "Mercury":  {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "awp"},
            "Jee":      {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
            "zero":     {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.96),
    },
    "FlyQuest": {
        "tier": "S1", "elo": 1410, "form": 1.02, "coach": "AZR",
        "players": {
            "INS":    {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "Vexite": {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "nettik": {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "jks":    {"rating": 1.05, "impact": 1.05, "kast": 0.73, "adr": 73.0, "role": "rifle"},
            "story":  {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.96),
    },
    "Lynn Vision": {
        "tier": "S1", "elo": 1400, "form": 0.99, "coach": "GUM",
        "players": {
            "westmelon":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "z4kr":       {"rating": 1.01, "impact": 1.00, "kast": 0.71, "adr": 69.0, "role": "rifle"},
            "EmiliaQAQ":  {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "Starry":     {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
            "C4LLM3SU3":  {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
        },
        "map_pool": _flat_map_pool(0.95),
    },
    "Gaimin Gladiators": {
        "tier": "S1", "elo": 1390, "form": 0.98, "coach": "horvy",
        "players": {
            "JOTA":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "NEKIZ": {"rating": 1.01, "impact": 1.00, "kast": 0.71, "adr": 69.0, "role": "rifle"},
            "felps": {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "rifle"},
            "HEN1":  {"rating": 1.04, "impact": 1.05, "kast": 0.72, "adr": 72.0, "role": "awp"},
            "Luken": {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.95),
    },
    "Sharks": {
        "tier": "S1", "elo": 1380, "form": 1.00, "coach": "coachi",
        "players": {
            "gafolo":  {"rating": 1.01, "impact": 1.00, "kast": 0.71, "adr": 69.0, "role": "rifle"},
            "rdnzao":  {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "doc":     {"rating": 1.00, "impact": 1.00, "kast": 0.71, "adr": 68.0, "role": "igl"},
            "koala":   {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "awp"},
            "maxxkor": {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.95),
    },
    "THUNDERdOWNUNDER": {
        "tier": "S1", "elo": 1370, "form": 1.00, "coach": "—",
        "players": {
            "asap":      {"rating": 1.01, "impact": 1.00, "kast": 0.71, "adr": 69.0, "role": "rifle"},
            "TjP":       {"rating": 1.02, "impact": 1.00, "kast": 0.72, "adr": 70.0, "role": "rifle"},
            "aliStair":  {"rating": 1.03, "impact": 1.05, "kast": 0.72, "adr": 71.0, "role": "awp"},
            "dexter":    {"rating": 0.96, "impact": 0.95, "kast": 0.71, "adr": 66.0, "role": "igl"},
            "Liazz":     {"rating": 1.02, "impact": 1.05, "kast": 0.72, "adr": 70.0, "role": "entry"},
        },
        "map_pool": _flat_map_pool(0.95),
    },
}


def stage_pool(stage: str):
    """Return the list of teams seeded directly into the given stage."""
    return sorted([name for name, t in TEAMS.items() if t["tier"] == stage],
                  key=lambda n: -TEAMS[n]["elo"])


# Confirmed opening Bo1 matchups for Stage 1 (per HLTV news, 2026-05-xx)
STAGE1_OPENING = [
    ("GamerLegion", "NRG"),
    ("B8", "TYLOO"),
    ("HEROIC", "Sharks"),
    ("BetBoom", "Gaimin Gladiators"),
    ("BIG", "Liquid"),
    ("M80", "Lynn Vision"),
    ("MIBR", "THUNDERdOWNUNDER"),
    ("SINNERS", "FlyQuest"),
]
