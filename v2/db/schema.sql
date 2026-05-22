-- v2 schema. SQLite. Append-only where possible; refresh jobs upsert.

CREATE TABLE IF NOT EXISTS teams (
    team_id      INTEGER PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,
    region       TEXT,
    hltv_id      INTEGER,
    liquipedia_slug TEXT
);

CREATE TABLE IF NOT EXISTS players (
    player_id    INTEGER PRIMARY KEY,
    handle       TEXT NOT NULL UNIQUE,
    real_name    TEXT,
    country      TEXT,
    hltv_id      INTEGER
);

CREATE TABLE IF NOT EXISTS roster (
    team_id      INTEGER NOT NULL,
    player_id    INTEGER NOT NULL,
    start_date   TEXT NOT NULL,
    end_date     TEXT,          -- NULL = current
    role         TEXT,
    PRIMARY KEY (team_id, player_id, start_date)
);

CREATE TABLE IF NOT EXISTS events (
    event_id     INTEGER PRIMARY KEY,
    name         TEXT NOT NULL,
    tier         TEXT,
    start_date   TEXT,
    end_date     TEXT,
    prize_pool   INTEGER,
    location     TEXT,
    lan          INTEGER         -- 1=LAN, 0=online
);

CREATE TABLE IF NOT EXISTS matches (
    match_id     INTEGER PRIMARY KEY,
    event_id     INTEGER,
    date         TEXT NOT NULL,    -- ISO 8601
    team_a       INTEGER NOT NULL,
    team_b       INTEGER NOT NULL,
    bo           INTEGER NOT NULL, -- 1, 3, or 5
    winner       INTEGER,          -- team_id, NULL if unplayed
    score_a      INTEGER,          -- maps won
    score_b      INTEGER,
    lan          INTEGER,
    source       TEXT              -- 'hltv'|'liquipedia'|'manual'
);
CREATE INDEX IF NOT EXISTS idx_matches_date ON matches(date);
CREATE INDEX IF NOT EXISTS idx_matches_teams ON matches(team_a, team_b);

CREATE TABLE IF NOT EXISTS maps_played (
    match_id     INTEGER NOT NULL,
    map_order    INTEGER NOT NULL,
    map_name     TEXT,
    winner       INTEGER,
    score_a      INTEGER,
    score_b      INTEGER,
    t_rounds_a   INTEGER,
    ct_rounds_a  INTEGER,
    t_rounds_b   INTEGER,
    ct_rounds_b  INTEGER,
    PRIMARY KEY (match_id, map_order)
);

CREATE TABLE IF NOT EXISTS vetoes (
    match_id     INTEGER NOT NULL,
    step         INTEGER NOT NULL,
    team_id      INTEGER NOT NULL,
    action       TEXT NOT NULL,   -- 'ban'|'pick'|'decider'
    map_name     TEXT NOT NULL,
    PRIMARY KEY (match_id, step)
);

CREATE TABLE IF NOT EXISTS vrs_history (
    snapshot_date TEXT NOT NULL,
    team_id       INTEGER NOT NULL,
    region        TEXT,
    points        REAL,
    rank          INTEGER,
    PRIMARY KEY (snapshot_date, team_id)
);

CREATE TABLE IF NOT EXISTS odds (
    match_id     INTEGER NOT NULL,
    book         TEXT NOT NULL,
    snapshot_at  TEXT NOT NULL,
    p_a          REAL,            -- implied prob, devigged
    p_b          REAL,
    margin       REAL,
    PRIMARY KEY (match_id, book, snapshot_at)
);

CREATE TABLE IF NOT EXISTS outrights (
    event_id     INTEGER NOT NULL,
    book         TEXT NOT NULL,
    snapshot_at  TEXT NOT NULL,
    team_id      INTEGER NOT NULL,
    p_win        REAL,             -- devigged
    PRIMARY KEY (event_id, book, snapshot_at, team_id)
);

-- Cached rating snapshots (computed from matches)
CREATE TABLE IF NOT EXISTS rating_snapshot (
    snapshot_date TEXT NOT NULL,
    entity_kind  TEXT NOT NULL,    -- 'team'|'player'
    entity_id    INTEGER NOT NULL,
    system       TEXT NOT NULL,    -- 'openskill'|'glicko2-global'|'glicko2-<map>'
    mu           REAL,
    sigma        REAL,
    PRIMARY KEY (snapshot_date, entity_kind, entity_id, system)
);
