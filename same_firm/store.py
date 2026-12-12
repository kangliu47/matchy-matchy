"""SQLite persistence with one accepted event per participant/pair."""

from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import sqlite3

from same_firm.benchmark import DeckExhausted, draw_round, load_benchmark
from same_firm.catalog import CATALOG_VERSION, DECISIONS, PAIRS, REASONS


DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "same-firm.sqlite3"


def database_path():
    return Path(os.environ.get("SAME_FIRM_DB", str(DEFAULT_DB)))


SCHEMA = """
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS participants (
    participant_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS tutorial_completions (
    participant_id TEXT PRIMARY KEY REFERENCES participants(participant_id),
    completed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE TABLE IF NOT EXISTS assignments (
    participant_id TEXT NOT NULL REFERENCES participants(participant_id),
    pair_id TEXT NOT NULL,
    position INTEGER NOT NULL CHECK(position >= 0),
    PRIMARY KEY(participant_id, pair_id),
    UNIQUE(participant_id, position)
);
CREATE TABLE IF NOT EXISTS exposures (
    participant_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    shown_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY(participant_id, pair_id),
    FOREIGN KEY(participant_id, pair_id) REFERENCES assignments(participant_id, pair_id)
);
CREATE TABLE IF NOT EXISTS vote_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    participant_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('same', 'separate', 'abstain')),
    reason TEXT CHECK(reason IS NULL OR reason IN (
        'Matching legal identifier', 'Distinct legal identifiers',
        'Related but distinct entities', 'Evidence missing or conflicting',
        'Documented name change'
    )),
    accepted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE(participant_id, pair_id),
    FOREIGN KEY(participant_id, pair_id) REFERENCES exposures(participant_id, pair_id)
);
CREATE TABLE IF NOT EXISTS rounds (
    participant_id TEXT NOT NULL REFERENCES participants(participant_id),
    round_number INTEGER NOT NULL CHECK(round_number > 0),
    start_position INTEGER NOT NULL CHECK(start_position >= 0),
    card_count INTEGER NOT NULL CHECK(card_count > 0),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    PRIMARY KEY(participant_id, round_number),
    UNIQUE(participant_id, start_position)
);
"""


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            for table in ("participants", "tutorial_completions", "assignments", "exposures", "vote_events", "metadata", "rounds"):
                for action in ("UPDATE", "DELETE"):
                    connection.execute(
                        f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} "
                        f"BEFORE {action} ON {table} BEGIN "
                        "SELECT RAISE(ABORT, 'append-only table'); END"
                    )
            connection.execute(
                "INSERT OR IGNORE INTO metadata(key, value) VALUES ('catalog_version', ?)",
                (CATALOG_VERSION,),
            )
            version = connection.execute("SELECT value FROM metadata WHERE key='catalog_version'").fetchone()[0]
            if version != CATALOG_VERSION:
                raise ValueError("Catalog version changed; use a new demo database")
            connection.execute(
                "INSERT OR IGNORE INTO rounds(participant_id, round_number, start_position, card_count) "
                "SELECT participant_id, 1, MIN(position), COUNT(*) FROM assignments "
                "WHERE participant_id NOT IN (SELECT participant_id FROM rounds) GROUP BY participant_id"
            )

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def create_participant(self):
        participant_id = secrets.token_hex(12)
        pair_ids = draw_round()
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("INSERT INTO participants(participant_id) VALUES (?)", (participant_id,))
            connection.executemany(
                "INSERT INTO assignments(participant_id, pair_id, position) VALUES (?, ?, ?)",
                [(participant_id, pair_id, position) for position, pair_id in enumerate(pair_ids)],
            )
            connection.execute(
                "INSERT INTO rounds(participant_id, round_number, start_position, card_count) VALUES (?, 1, 0, ?)",
                (participant_id, len(pair_ids)),
            )
        return participant_id

    def current_round(self, participant_id):
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM rounds WHERE participant_id=? ORDER BY round_number DESC LIMIT 1", (participant_id,)
            ).fetchone()
        return dict(row) if row else None

    def _draw_next(self, connection, participant_id, current):
        previous = [dict(row) for row in connection.execute(
            "SELECT pair_id, position FROM assignments WHERE participant_id=? ORDER BY position", (participant_id,)
        )]
        anchors = load_benchmark()["anchors"]
        last_anchors = [row["pair_id"] for row in previous if row["position"] >= current["start_position"] and row["pair_id"] in anchors]
        return draw_round(
            [row["pair_id"] for row in previous],
            last_anchors[0] if len(last_anchors) == 1 else None,
        )

    def has_more_cards(self, participant_id):
        current = self.current_round(participant_id)
        if current is None:
            return False
        with self.connect() as connection:
            try:
                self._draw_next(connection, participant_id, current)
            except DeckExhausted:
                return False
        return True

    def start_next_round(self, participant_id, expected_round_number):
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT * FROM rounds WHERE participant_id=? ORDER BY round_number DESC LIMIT 1", (participant_id,)
            ).fetchone()
            if current is None:
                raise ValueError("Resume a valid participant first")
            if current["round_number"] > expected_round_number:
                return current["round_number"]
            if current["round_number"] != expected_round_number:
                raise ValueError("Resume the current round first")
            pending = connection.execute(
                "SELECT 1 FROM assignments a LEFT JOIN vote_events v USING(participant_id, pair_id) "
                "WHERE a.participant_id=? AND v.event_id IS NULL LIMIT 1", (participant_id,)
            ).fetchone()
            if pending is not None:
                raise ValueError("Finish the current round before starting another")
            pair_ids = self._draw_next(connection, participant_id, current)
            start_position = current["start_position"] + current["card_count"]
            next_number = current["round_number"] + 1
            connection.executemany(
                "INSERT INTO assignments(participant_id, pair_id, position) VALUES (?, ?, ?)",
                [(participant_id, pair_id, start_position + offset) for offset, pair_id in enumerate(pair_ids)],
            )
            connection.execute(
                "INSERT INTO rounds(participant_id, round_number, start_position, card_count) VALUES (?, ?, ?, ?)",
                (participant_id, next_number, start_position, len(pair_ids)),
            )
        return next_number

    def exists(self, participant_id):
        with self.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM participants WHERE participant_id=?", (participant_id,)
            ).fetchone() is not None

    def tutorial_done(self, participant_id):
        with self.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM tutorial_completions WHERE participant_id=?", (participant_id,)
            ).fetchone() is not None

    def complete_tutorial(self, participant_id):
        with self.connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO tutorial_completions(participant_id) VALUES (?)", (participant_id,)
            )

    def assignments(self, participant_id):
        with self.connect() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT a.pair_id, a.position, v.decision FROM assignments a "
                "LEFT JOIN vote_events v USING(participant_id, pair_id) "
                "WHERE a.participant_id=? ORDER BY a.position", (participant_id,)
            )]

    def next_pair(self, participant_id):
        return next((row["pair_id"] for row in self.assignments(participant_id) if row["decision"] is None), None)

    def mark_shown(self, participant_id, pair_id):
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._require_current(connection, participant_id, pair_id)
            connection.execute(
                "INSERT OR IGNORE INTO exposures(participant_id, pair_id) VALUES (?, ?)",
                (participant_id, pair_id),
            )

    def _require_current(self, connection, participant_id, pair_id):
        if not connection.execute(
            "SELECT 1 FROM tutorial_completions WHERE participant_id=?", (participant_id,)
        ).fetchone():
            raise ValueError("Complete the practice pair first")
        current = connection.execute(
            "SELECT a.pair_id FROM assignments a LEFT JOIN vote_events v USING(participant_id, pair_id) "
            "WHERE a.participant_id=? AND v.event_id IS NULL ORDER BY a.position LIMIT 1", (participant_id,)
        ).fetchone()
        if current is None or current["pair_id"] != pair_id or pair_id not in PAIRS:
            raise ValueError("This pair is no longer current; resume your round")

    def submit(self, participant_id, pair_id, decision, reason=None):
        if decision not in DECISIONS or (reason is not None and reason not in REASONS):
            raise ValueError("Choose a valid decision and optional reason")
        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            previous = connection.execute(
                "SELECT decision, reason FROM vote_events WHERE participant_id=? AND pair_id=?",
                (participant_id, pair_id),
            ).fetchone()
            if previous is not None:
                if previous["decision"] != decision or previous["reason"] != reason:
                    raise ValueError("A different decision was already saved for this pair")
                return False
            self._require_current(connection, participant_id, pair_id)
            if not connection.execute(
                "SELECT 1 FROM exposures WHERE participant_id=? AND pair_id=?", (participant_id, pair_id)
            ).fetchone():
                raise ValueError("View the pair before submitting a decision")
            connection.execute(
                "INSERT INTO vote_events(participant_id, pair_id, decision, reason) VALUES (?, ?, ?, ?)",
                (participant_id, pair_id, decision, reason),
            )
        return True
