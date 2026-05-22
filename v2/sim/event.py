"""
IEM Cologne Major 2026 — bracket + seeding.

Schedule + Stage 1 matchups confirmed via HLTV's news / event page;
team seeding per VRS cutoff 2026-04-06.
"""
from __future__ import annotations
from datetime import date


EVENT_START = date(2026, 6, 2)
EVENT_END   = date(2026, 6, 21)
EVENT_NAME  = "IEM Cologne Major 2026"

# Sourced from the research agent + VRS data ingested 2026-05-04.
# Stage 3 = top-8 VRS direct invites. Stage 2 = next 8. Stage 1 = next 16.

STAGE3_INVITES = [
    "Vitality", "Natus Vincere", "Falcons", "Spirit",
    "The MongolZ", "PARIVISION", "Aurora", "FURIA",
]
STAGE2_INVITES = [
    "MOUZ", "G2", "Astralis", "FUT", "paiN",
    "Legacy", "Monte", "9z",
]
STAGE1_INVITES = [
    "GamerLegion", "NRG", "B8", "TYLOO",
    "HEROIC", "Sharks", "BetBoom", "Gaimin Gladiators",
    "BIG", "Liquid", "M80", "Lynn Vision",
    "MIBR", "THUNDERdOWNUNDER", "SINNERS", "FlyQuest",
]

# Confirmed Stage-1 opening Bo1 matchups, per HLTV news.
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

# Display-name aliases — some VRS feeds use full names, others short.
NAME_ALIASES = {
    "Natus Vincere": ["NAVI", "Na'Vi"],
    "FUT": ["FUT Esports"],
    "Falcons": ["Team Falcons"],
    "Vitality": ["Team Vitality"],
    "Spirit": ["Team Spirit"],
    "Liquid": ["Team Liquid"],
    "Aurora": ["Aurora Gaming"],
    "Gaimin Gladiators": ["Gaimin"],
    "THUNDERdOWNUNDER": ["THUNDER", "ThunderdownUnder"],
}


def canonical_name(name: str) -> str:
    for canon, aliases in NAME_ALIASES.items():
        if name == canon or name in aliases:
            return canon
    return name
