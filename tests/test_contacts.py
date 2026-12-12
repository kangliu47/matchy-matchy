import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from same_firm.contacts import ContactStore, ContactService, DECK, PAIRS
from same_firm.desktop import DesktopHandler, DIST
from same_firm.store import Store


class ContactsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'contacts.sqlite3'
        self.store = ContactStore(self.path)
        self.service = ContactService(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ten_practice_resume_and_idempotent_votes(self):
        state = self.service.dispatch('/api/start',{})
        participant = state['participant']
        self.assertEqual((state['stage'],state['submitted'],state['total']),('practice',0,10))
        self.assertEqual(len(set(r['pair_id'] for r in self.store.assignments(participant))),10)
        for decision in ('same','separate','abstain'):
            self.service.dispatch('/api/practice/explain',dict(participant=participant,decision=decision))
        self.assertEqual(self.store.assignments(participant)[0]['decision'],None)
        state = self.service.dispatch('/api/practice/complete',dict(participant=participant))
        for index in range(10):
            decision = ('same','separate','abstain')[index%3]
            body = dict(participant=participant,token=state['token'],decision=decision)
            state = self.service.dispatch('/api/vote',body)
            self.assertEqual(state,self.service.dispatch('/api/vote',body))
            with self.assertRaises(ValueError):
                self.service.dispatch('/api/vote',dict(body,decision='separate' if decision=='same' else 'same'))
            restarted = ContactService(ContactStore(self.path))
            self.assertEqual(state,restarted.dispatch('/api/resume',dict(participant=participant)))
            self.assertEqual(state['submitted'],index+1)
        self.assertEqual((state['stage'],state['same'],state['separate'],state['uncertain']),('complete',4,3,3))
        with self.store.connect() as connection:
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM vote_events').fetchone()[0],10)

    def test_original_db_rejected_without_changes(self):
        path = Path(self.tmp.name)/'old.sqlite3'
        old = Store(path)
        participant = old.create_participant()
        before = path.read_bytes()
        with self.assertRaises(ValueError): ContactStore(path)
        self.assertEqual(path.read_bytes(),before)
        self.assertTrue(old.exists(participant))

    def test_exposure_and_practice_gates(self):
        participant = self.store.create_participant()
        first = self.store.assignments(participant)[0]['pair_id']
        with self.assertRaises(ValueError): self.store.submit(participant,first,'same')
        self.store.complete_tutorial(participant)
        with self.assertRaises(ValueError): self.store.submit(participant,first,'same')
        with self.assertRaises(ValueError): self.store.mark_shown(participant,self.store.assignments(participant)[1]['pair_id'])
        self.store.mark_shown(participant,first)
        self.assertTrue(self.store.submit(participant,first,'abstain'))

    def test_public_projection_and_fixture_contract(self):
        self.assertEqual(len(PAIRS),10)
        allowed = {'first_name','last_name','employer','occupation','location','profile','source'}
        for pair in [DECK['practice'],*PAIRS.values()]:
            self.assertEqual(set(pair),{'left','right','evidence'})
            for record in (pair['left'],pair['right']):
                self.assertEqual(set(record),allowed)
                for field in ('source','profile'):
                    if record[field]: self.assertTrue(record[field].split('/')[0].endswith('.example'))
        collision = PAIRS['contact-v1-02']
        self.assertEqual(collision['left']['first_name'],collision['right']['first_name'])
        self.assertEqual(collision['left']['last_name'],collision['right']['last_name'])
        self.assertNotEqual(collision['left']['profile'],collision['right']['profile'])
        self.assertEqual(PAIRS['contact-v1-09']['right']['first_name'],'')
        if (DIST/'index.html').exists():
            bundle = '\n'.join(p.read_text() for p in DIST.rglob('*') if p.is_file())
            for key,pair in PAIRS.items():
                self.assertNotIn(key,bundle)
                self.assertNotIn(pair['left']['last_name'],bundle)
            self.assertNotIn('contacts_v1_labels',bundle)

    def test_actual_http_handler_round_without_socket(self):
        def post(route,body):
            data=json.dumps(body).encode()
            raw=(f'POST /api/{route} HTTP/1.0\r\nHost: 127.0.0.1:8799\r\nOrigin: http://127.0.0.1:8799\r\nX-Same-Firm: desktop\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n').encode()+data
            class Connection:
                output=b''
                def makefile(self,*args): return io.BytesIO(raw)
                def sendall(self,data): self.output+=data
            connection=Connection()
            DesktopHandler(connection,('127.0.0.1',1234),SimpleNamespace(server_port=8799),service=self.service,dist=DIST)
            head,body=connection.output.split(b'\r\n\r\n',1)
            self.assertEqual(int(head.split()[1]),200)
            return json.loads(body)
        state=post('start',{})
        participant=state['participant']
        post('practice/explain',dict(participant=participant,decision='same'))
        state=post('practice/complete',dict(participant=participant))
        for _ in range(10):
            state=post('vote',dict(participant=participant,token=state['token'],decision='abstain'))
        self.assertEqual(state['uncertain'],10)
        self.assertEqual(state,post('resume',dict(participant=participant)))
