"""Desktop adapter tests; all persistence is isolated in temporary directories."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import io
import json
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest

from same_firm.benchmark import load_benchmark
from same_firm.catalog import PAIRS, TUTORIAL
from same_firm.desktop import DesktopHandler, DesktopService, card_token, make_server, project_pair
from same_firm.review import build_report
from same_firm.store import Store


class DesktopTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "preview.sqlite3"
        self.store = Store(self.path)
        self.service = DesktopService(self.store)

    def start(self):
        practice = self.service.dispatch("/api/start", {})
        participant = practice["participant"]
        feedback = self.service.dispatch("/api/practice/explain", {"participant": participant, "decision": "abstain"})
        self.assertIn("Same legal entity", feedback["explanation"])
        self.assertEqual(practice["submitted"], 0)
        self.assertEqual(practice["stage"], "practice")
        self.assertEqual(self.count_votes(), 0)
        state = self.service.dispatch("/api/practice/complete", {"participant": participant})
        self.assertEqual(self.count_votes(), 0)
        return participant, state

    def count_votes(self):
        with self.store.connect() as db:
            return db.execute("SELECT COUNT(*) FROM vote_events").fetchone()[0]

    def assert_blind(self, value):
        serialized = json.dumps(value)
        for pair_id in PAIRS:
            self.assertNotIn(pair_id, serialized)
        for forbidden in ("anchor", "benchmark", "consensus", "score", "truth", "posterior", "pair_id", "explanation"):
            self.assertNotIn(forbidden, serialized)

    def test_five_votes_practice_excluded_resume_and_reliability_reused(self):
        participant, state = self.start()
        self.assertEqual(len(self.store.assignments(participant)), 5)
        anchors = load_benchmark()["anchors"]
        self.assertEqual(sum(r["pair_id"] in anchors for r in self.store.assignments(participant)), 1)
        decisions = ("same", "abstain", "separate", "abstain", "same")
        for index, decision in enumerate(decisions):
            self.assertEqual(state["submitted"], index)
            self.assert_blind(state)
            state = self.service.dispatch("/api/vote", {"participant": participant, "token": state["token"], "decision": decision})
            restarted = DesktopService(Store(self.path))
            self.assertEqual(state, restarted.dispatch("/api/resume", {"participant": participant}))
        self.assertEqual(state, {"participant": participant, "total": 5, "submitted": 5, "stage": "complete", "uncertain": 2})
        self.assertEqual(self.count_votes(), 5)
        self.assertEqual(build_report(self.path)["reviewers"][0]["all_pairs"]["abstained"], 2)
        self.assert_blind(state)

    def test_concurrent_identical_retry_does_not_double_write_and_conflict_rejected(self):
        participant, state = self.start()
        request = {"participant": participant, "token": state["token"], "decision": "abstain"}
        with ThreadPoolExecutor(max_workers=4) as workers:
            results = list(workers.map(lambda _: self.service.dispatch("/api/vote", request), range(4)))
        self.assertTrue(all(r["submitted"] == 1 for r in results))
        self.assertEqual(self.count_votes(), 1)
        with self.assertRaisesRegex(ValueError, "different decision"):
            self.service.dispatch("/api/vote", {**request, "decision": "same"})
        self.assertEqual(self.count_votes(), 1)

    def test_future_card_other_participant_and_practice_cannot_vote(self):
        participant, state = self.start()
        future = self.store.assignments(participant)[-1]["pair_id"]
        with self.assertRaises(ValueError):
            self.service.dispatch("/api/vote", {"participant": participant, "token": card_token(participant, future), "decision": "same"})
        second = self.service.dispatch("/api/start", {})["participant"]
        with self.assertRaises(ValueError):
            self.service.dispatch("/api/vote", {"participant": second, "token": state["token"], "decision": "same"})
        with self.assertRaises(ValueError):
            self.service.dispatch("/api/vote", {"participant": participant, "token": card_token(participant, TUTORIAL.pair_id), "decision": "same"})
        self.assertEqual(self.count_votes(), 0)

    def test_all_catalog_projections_are_evidence_only(self):
        for pair in PAIRS.values():
            value = project_pair(pair)
            self.assertEqual(set(value), {"left", "right", "evidence"})
            for side in ("left", "right"):
                self.assertEqual(set(value[side]), {"name", "registry", "domain", "kind"})
            self.assert_blind(value)

    def test_http_handler_flow_and_private_files_denied(self):
        dist = Path(self.temp.name) / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("<!doctype html><title>Fixture</title>")
        (dist / "assets").mkdir()
        (dist / "assets" / "app.js").write_text("// public fixture")
        def request(path, method="GET", body=None, headers=None):
            payload = json.dumps(body).encode() if body is not None else b""
            values = {"Host": "127.0.0.1:8799", "Content-Length": str(len(payload)), **(headers or {})}
            raw = (f"{method} {path} HTTP/1.0\r\n" + "".join(f"{k}: {v}\r\n" for k, v in values.items()) + "\r\n").encode() + payload
            class Connection:
                output = b""
                def makefile(self, *args):
                    return io.BytesIO(raw)
                def sendall(self, data):
                    self.output += data
            connection = Connection()
            DesktopHandler(connection, ("127.0.0.1", 1234), SimpleNamespace(server_port=8799), service=self.service, dist=dist)
            head, content = connection.output.split(b"\r\n\r\n", 1)
            lines = head.decode().split("\r\n")
            return int(lines[0].split()[1]), content, dict(line.split(": ", 1) for line in lines[1:])
        self.assertEqual(request("/")[0], 200)
        self.assertEqual(request("/assets/app.js")[0], 200)
        for path in ("/internal/benchmark.json", "/same_firm/catalog.py", "/data/preview.sqlite3", "/assets/../../internal/benchmark.json", "/assets/app.js.map", "/api/report"):
            self.assertEqual(request(path)[0], 404)
        headers = {"Content-Type": "application/json", "X-Same-Firm": "desktop"}
        self.assertEqual(request("/api/start", "POST", {}, {**headers, "Origin": "https://unrelated.example"})[0], 403)
        self.assertEqual(request("/api/start", "POST", {}, {"Content-Type": "application/json"})[0], 403)
        self.assertEqual(request("/", headers={"Host": "unrelated.example"})[0], 403)
        status, raw, response_headers = request("/api/start", "POST", {}, headers)
        self.assertEqual(status, 200)
        self.assertEqual(response_headers["Cache-Control"], "no-store")
        participant = json.loads(raw)["participant"]
        self.assertEqual(request("/api/state", "POST", {"participant": []}, headers)[0], 409)
        status, raw, _ = request("/api/practice/complete", "POST", {"participant": participant}, headers)
        for index in range(5):
            self.assertEqual(status, 200)
            state = json.loads(raw)
            self.assert_blind(state)
            self.assertEqual(state["submitted"], index)
            status, raw, _ = request("/api/vote", "POST", {"participant": participant, "token": state["token"], "decision": "abstain"}, headers)
        self.assertEqual(json.loads(raw)["uncertain"], 5)
        self.assertEqual(self.count_votes(), 5)

    def test_loopback_transport_when_environment_permits(self):
        try:
            server = make_server(self.store)
        except PermissionError:
            self.skipTest("Sandbox denied loopback listener; handler checks are not transport/browser verification")
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        client = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
        self.addCleanup(client.close)
        client.request("POST", "/api/start", "{}", {"Content-Type": "application/json", "X-Same-Firm": "desktop"})
        response = client.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(response.read())["stage"], "practice")


if __name__ == "__main__":
    unittest.main()
