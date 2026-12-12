"""Independent, versioned fictional contact preview; never loads private labels."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import sqlite3

from same_firm.desktop import DesktopHandler, DesktopService, DIST, ROOT, card_token
from same_firm.store import SCHEMA, Store

DECK = json.loads(Path(__file__).with_name('contacts_v1.json').read_text())
PAIRS = DECK['pairs']
CONTACT_DB = ROOT / 'data' / 'matchy-contacts-v1.sqlite3'


class ContactStore(Store):
    """Reuse append-only persistence operations, with an isolated schema/version."""
    def __init__(self, path=CONTACT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Refuse any existing unrelated DB before schema writes, including empty DBs.
        if self.path.exists():
            with sqlite3.connect(f'{self.path.resolve().as_uri()}?mode=ro', uri=True) as connection:
                try:
                    row = connection.execute("SELECT value FROM metadata WHERE key='contact_version'").fetchone()
                except sqlite3.Error as error:
                    raise ValueError('Use a new contact database; existing database is unrelated.') from error
                if row is None or row[0] != DECK['version']:
                    raise ValueError('Use a new contact database; version does not match.')
        with self.connect() as connection:
            connection.executescript(SCHEMA)
            connection.execute("INSERT OR IGNORE INTO metadata VALUES ('contact_version', ?)", (DECK['version'],))
            for table in ('metadata','participants','tutorial_completions','assignments','exposures','vote_events','rounds'):
                for action in ('UPDATE','DELETE'):
                    connection.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT, 'append-only table'); END")

    def create_participant(self):
        participant = secrets.token_hex(12)
        ids = list(PAIRS)
        secrets.SystemRandom().shuffle(ids)
        with self.connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            connection.execute('INSERT INTO participants(participant_id) VALUES (?)', (participant,))
            connection.executemany('INSERT INTO assignments VALUES (?, ?, ?)', [(participant, key, i) for i, key in enumerate(ids)])
            connection.execute('INSERT INTO rounds(participant_id,round_number,start_position,card_count) VALUES (?,1,0,10)', (participant,))
        return participant

    def _require_current(self, connection, participant_id, pair_id):
        if not connection.execute('SELECT 1 FROM tutorial_completions WHERE participant_id=?', (participant_id,)).fetchone():
            raise ValueError('Complete the practice pair first')
        current = connection.execute('SELECT a.pair_id FROM assignments a LEFT JOIN vote_events v USING(participant_id,pair_id) WHERE a.participant_id=? AND v.event_id IS NULL ORDER BY a.position LIMIT 1', (participant_id,)).fetchone()
        if current is None or current['pair_id'] != pair_id or pair_id not in PAIRS:
            raise ValueError('This pair is no longer current; resume your round')

    def has_more_cards(self, participant_id):
        return False

    def start_next_round(self, participant_id, expected_round_number):
        raise ValueError('This contact deck has one ten-card round.')


class ContactService(DesktopService):
    def state(self, participant):
        rows = self.store.assignments(participant)
        saved = sum(row['decision'] is not None for row in rows)
        result = dict(participant=participant,total=len(rows),submitted=saved)
        if not self.store.tutorial_done(participant):
            return dict(result,stage='practice',pair=DECK['practice'])
        active = next((row for row in rows if row['decision'] is None), None)
        if active is None:
            return dict(result,stage='complete',uncertain=sum(row['decision']=='abstain' for row in rows),same=sum(row['decision']=='same' for row in rows),separate=sum(row['decision']=='separate' for row in rows))
        self.store.mark_shown(participant, active['pair_id'])
        return dict(result,stage='play',token=card_token(participant,active['pair_id']),pair=PAIRS[active['pair_id']])

    def dispatch(self, route, body):
        if route == '/api/practice/explain':
            self.participant(body.get('participant'))
            if body.get('decision') not in ('same','separate','abstain'):
                raise ValueError('Choose a practice response first.')
            return {'explanation':'The shared individual profile corroborates these names. Shared names alone are not proof. Highlighting only spots equal field text; it does not recommend a decision. Practice is not counted. Nothing is merged.'}
        return super().dispatch(route, body)


def make_server(store, port=0, dist=DIST):
    return ThreadingHTTPServer(('127.0.0.1',port),partial(DesktopHandler,service=ContactService(store),dist=dist))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=0)
    parser.add_argument('--db',type=Path,default=CONTACT_DB)
    args = parser.parse_args()
    if not (DIST/'index.html').is_file():
        parser.exit(2,'Run npm run build --prefix desktop first.\n')
    try:
        server = make_server(ContactStore(args.db),args.port)
    except (OSError,sqlite3.Error,ValueError) as error:
        parser.exit(2,f'Cannot start contact preview: {error}\nNo existing process was stopped.\n')
    print(f'Matchy Matchy: http://127.0.0.1:{server.server_port}',flush=True)
    print(f'Contact database: {args.db.resolve()}',flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
