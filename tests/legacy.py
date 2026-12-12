import sqlite3

from same_firm.catalog import CATALOG_VERSION, SAME
from same_firm.store import SCHEMA


def create_legacy_database(path):
    participant = "legacy-participant"
    pair_ids = ["p-7c12", "p-a834", "p-4de1", "p-b608", "p-e731", "p-086a", "p-5bd2", "p-c94f"]
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA.split("CREATE TABLE IF NOT EXISTS rounds")[0])
        connection.execute("INSERT INTO metadata VALUES ('catalog_version', ?)", (CATALOG_VERSION,))
        connection.execute("INSERT INTO participants(participant_id) VALUES (?)", (participant,))
        connection.execute("INSERT INTO tutorial_completions(participant_id) VALUES (?)", (participant,))
        connection.executemany(
            "INSERT INTO assignments VALUES (?, ?, ?)",
            [(participant, pair_id, position) for position, pair_id in enumerate(pair_ids)],
        )
        connection.execute("INSERT INTO exposures(participant_id, pair_id) VALUES (?, ?)", (participant, pair_ids[0]))
        connection.execute("INSERT INTO vote_events(participant_id, pair_id, decision) VALUES (?, ?, ?)", (participant, pair_ids[0], SAME))
    return participant
