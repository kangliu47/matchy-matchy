import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from same_firm.catalog import DECISIONS, SAME
from same_firm.review import build_report
from same_firm.store import Store
from tests.legacy import create_legacy_database


STREAMLIT_AVAILABLE = importlib.util.find_spec("streamlit") is not None
if STREAMLIT_AVAILABLE:
    from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


@unittest.skipUnless(STREAMLIT_AVAILABLE, "Streamlit is not installed; real entry-point verification is unavailable")
class GameEntryPointTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "game.sqlite3"
        self.environment = patch.dict(os.environ, {"SAME_FIRM_DB": str(self.path)})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
        self.assertFalse(self.app.exception)

    def start_round(self):
        self.app.button(key="start_new").click().run()
        participant = self.app.session_state["participant_id"]
        self.app.radio(key="practice_decision").set_value("Keep separate").run()
        self.app.button(key="check_practice").click().run()
        self.assertTrue(any("Same legal entity" in message.value for message in self.app.info))
        with Store(self.path).connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM vote_events").fetchone()[0], 0)
        self.app.button(key="begin_round").click().run()
        self.assertFalse(self.app.exception)
        return participant

    def test_full_journey_with_abstention_and_neutral_completion(self):
        participant = self.start_round()
        for position in range(5):
            self.assertTrue(any(f"card {position + 1} of 5" in title.value for title in self.app.subheader))
            self.assertIsNone(self.app.radio[0].value)
            self.assertEqual(self.app.selectbox[0].value, "No reason supplied")
            self.app.radio[0].set_value("Not enough evidence" if position == 0 else "Same legal entity")
            if position == 0:
                self.app.selectbox[0].set_value("Evidence missing or conflicting")
            self.app.button(key="save_vote").click().run()
            self.assertFalse(self.app.exception)
        self.assertTrue(any("Round complete" in title.value for title in self.app.subheader))
        reviewer = build_report(self.path)["reviewers"][0]
        self.assertEqual(reviewer["participant_id"], participant)
        self.assertEqual(reviewer["all_pairs"]["responded"], 5)
        self.assertEqual(reviewer["all_pairs"]["abstained"], 1)
        self.assertEqual(reviewer["all_pairs"]["show_rate"], 1)
        with Store(self.path).connect() as connection:
            reasons = [row[0] for row in connection.execute("SELECT reason FROM vote_events ORDER BY event_id")]
        self.assertEqual(reasons, ["Evidence missing or conflicting", None, None, None, None])

    def test_resume_same_round_and_no_benchmark_data_rendered(self):
        participant = self.start_round()
        store = Store(self.path)
        order = store.assignments(participant)
        self.app.radio[0].set_value(DECISIONS[SAME]).run()
        self.app.button(key="save_vote").click().run()
        resumed = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
        resumed.text_input(key="resume_code").set_value(participant).run()
        resumed.button(key="resume").click().run()
        self.assertFalse(resumed.exception)
        self.assertEqual(resumed.session_state["participant_id"], participant)
        self.assertTrue(any("1 of 5" in caption.value for caption in resumed.caption))
        self.assertEqual([row["pair_id"] for row in order], [row["pair_id"] for row in store.assignments(participant)])
        text = " ".join(str(element.value) for kind in ("markdown", "caption", "text", "json", "code", "info", "success", "subheader") for element in resumed.get(kind))
        for forbidden in ("p-", "anchors", "sensitivity", "specificity", "Beta(", "steward_queue", "benchmark.json"):
            self.assertNotIn(forbidden, text)
        self.assertNotIn("benchmark", resumed.session_state.filtered_state)

    def test_blank_decision_and_unknown_resume_code_do_not_create_votes(self):
        self.app.text_input(key="resume_code").set_value("unknown").run()
        self.app.button(key="resume").click().run()
        self.assertTrue(self.app.error)
        self.start_round()
        self.app.button(key="save_vote").click().run()
        self.assertTrue(self.app.warning)
        with Store(self.path).connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM vote_events").fetchone()[0], 0)

    def test_restart_resume_and_complete_second_round(self):
        participant = self.start_round()
        for _ in range(5):
            self.app.radio[0].set_value("Same legal entity")
            self.app.button(key="save_vote").click().run()
        self.app.button(key="next_round").click().run()
        self.app.radio[0].set_value("Keep separate")
        self.app.button(key="save_vote").click().run()
        self.app.button(key="pause").click().run()
        resumed = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
        resumed.text_input(key="resume_code").set_value(participant)
        resumed.button(key="resume").click().run()
        self.assertFalse(resumed.exception)
        self.assertTrue(any("Round 2 · 1 of 5" in caption.value for caption in resumed.caption))
        for _ in range(4):
            resumed.radio[0].set_value("Not enough evidence")
            resumed.button(key="save_vote").click().run()
            self.assertFalse(resumed.exception)
        self.assertTrue(any("Round complete" in title.value for title in resumed.subheader))
        report = build_report(self.path)["reviewers"][0]
        self.assertEqual(report["rounds_assigned"], 2)
        self.assertEqual(report["all_pairs"]["responded"], 10)
        self.assertEqual(report["sensitivity"]["coverage"]["assigned"], 1)
        self.assertEqual(report["specificity"]["coverage"]["assigned"], 1)

    def test_resume_completed_round_preserves_votes(self):
        participant = self.start_round()
        for _ in range(5):
            self.app.radio[0].set_value("Not enough evidence")
            self.app.button(key="save_vote").click().run()
        before = Store(self.path).assignments(participant)
        resumed = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
        resumed.text_input(key="resume_code").set_value(participant)
        resumed.button(key="resume").click().run()
        self.assertTrue(any("Round complete" in title.value for title in resumed.subheader))
        self.assertEqual(before, Store(self.path).assignments(participant))

    def test_legacy_eight_card_game_resumes_without_reassignment(self):
        legacy_path = Path(self.directory.name) / "legacy.sqlite3"
        participant = create_legacy_database(legacy_path)
        with patch.dict(os.environ, {"SAME_FIRM_DB": str(legacy_path)}):
            resumed = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
            resumed.text_input(key="resume_code").set_value(participant)
            resumed.button(key="resume").click().run()
            self.assertTrue(any("1 of 8" in caption.value for caption in resumed.caption))
            for _ in range(7):
                resumed.radio[0].set_value("Not enough evidence")
                resumed.button(key="save_vote").click().run()
                self.assertFalse(resumed.exception)
            resumed.button(key="next_round").click().run()
            self.assertTrue(any("Round 2 · 0 of 5" in caption.value for caption in resumed.caption))
        self.assertEqual(Store(legacy_path).assignments(participant)[0]["decision"], SAME)


if __name__ == "__main__":
    unittest.main()
