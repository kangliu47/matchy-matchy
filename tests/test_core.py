from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from same_firm.benchmark import DeckExhausted, draw_round, load_benchmark
from same_firm.catalog import ABSTAIN, PAIRS, SAME, SEPARATE, TUTORIAL
from same_firm.reliability import beta_cdf, beta_quantile, posterior
from same_firm.review import build_report
from same_firm.store import Store
from tests.legacy import create_legacy_database


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "test.sqlite3"
        self.store = Store(self.path)
        self.participant = self.store.create_participant()

    def prepare_pair(self):
        self.store.complete_tutorial(self.participant)
        pair_id = self.store.next_pair(self.participant)
        self.store.mark_shown(self.participant, pair_id)
        return pair_id

    def test_assignments_persist_and_tutorial_is_not_an_assignment(self):
        assigned = self.store.assignments(self.participant)
        self.assertEqual(assigned, Store(self.path).assignments(self.participant))
        self.assertEqual(len(assigned), 5)
        self.assertNotIn(TUTORIAL.pair_id, [row["pair_id"] for row in assigned])

    def test_tutorial_is_required_and_unscored(self):
        pair_id = self.store.next_pair(self.participant)
        with self.assertRaises(ValueError):
            self.store.mark_shown(self.participant, pair_id)
        self.store.complete_tutorial(self.participant)
        self.store.complete_tutorial(self.participant)
        with self.store.connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM tutorial_completions").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT count(*) FROM vote_events").fetchone()[0], 0)

    def test_unshown_and_future_votes_rejected(self):
        self.store.complete_tutorial(self.participant)
        assigned = self.store.assignments(self.participant)
        with self.assertRaises(ValueError):
            self.store.submit(self.participant, assigned[0]["pair_id"], SAME)
        with self.assertRaises(ValueError):
            self.store.mark_shown(self.participant, assigned[1]["pair_id"])
        with self.assertRaises(ValueError):
            self.store.submit(self.participant, TUTORIAL.pair_id, SAME)

    def test_identical_retries_are_idempotent_and_conflicts_do_not_overwrite(self):
        pair_id = self.prepare_pair()
        self.assertTrue(self.store.submit(self.participant, pair_id, SAME))
        self.assertFalse(self.store.submit(self.participant, pair_id, SAME))
        with self.assertRaises(ValueError):
            self.store.submit(self.participant, pair_id, SEPARATE)
        with self.assertRaises(ValueError):
            self.store.submit(self.participant, pair_id, SAME, "Matching legal identifier")
        with self.store.connect() as connection:
            self.assertEqual(connection.execute("SELECT count(*) FROM vote_events").fetchone()[0], 1)
            self.assertEqual(connection.execute("SELECT decision FROM vote_events").fetchone()[0], SAME)

    def test_concurrent_identical_submissions_accept_one_event(self):
        pair_id = self.prepare_pair()
        with ThreadPoolExecutor(max_workers=6) as executor:
            results = list(executor.map(lambda _: self.store.submit(self.participant, pair_id, SAME), range(6)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 5)

    def test_concurrent_conflicting_submissions_keep_first(self):
        pair_id = self.prepare_pair()

        def submit(decision):
            try:
                return self.store.submit(self.participant, pair_id, decision)
            except ValueError:
                return "conflict"

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(submit, (SAME, SEPARATE)))
        self.assertCountEqual(results, [True, "conflict"])

    def test_exposure_reruns_do_not_inflate_show_rate(self):
        pair_id = self.prepare_pair()
        self.store.mark_shown(self.participant, pair_id)
        counts = build_report(self.path)["reviewers"][0]["all_pairs"]
        self.assertEqual(counts["shown"], 1)
        self.assertEqual(counts["show_rate"], 1 / 5)
        self.assertEqual(counts["shown_without_response"], 1)
        self.assertEqual(counts["coverage"], 0)

    def test_append_only_triggers_and_unique_constraint(self):
        pair_id = self.prepare_pair()
        self.store.submit(self.participant, pair_id, SAME)
        for table in ("vote_events", "exposures", "assignments", "participants", "tutorial_completions", "metadata", "rounds"):
            with self.subTest(table=table), self.assertRaises(sqlite3.IntegrityError), self.store.connect() as connection:
                connection.execute(f"DELETE FROM {table}")
        with self.assertRaises(sqlite3.IntegrityError), self.store.connect() as connection:
            connection.execute("UPDATE vote_events SET decision='separate'")
        with self.assertRaises(sqlite3.IntegrityError), self.store.connect() as connection:
            connection.execute("INSERT INTO vote_events(participant_id,pair_id,decision) VALUES (?,?,?)", (self.participant, pair_id, SAME))

    def test_invalid_input_does_not_write(self):
        pair_id = self.prepare_pair()
        for decision, reason in (("merge", None), (SAME, "free-form payload")):
            with self.assertRaises(ValueError):
                self.store.submit(self.participant, pair_id, decision, reason)
        self.assertEqual(self.store.next_pair(self.participant), pair_id)
        self.assertFalse(self.store.exists("' OR 1=1 --"))

    def test_two_participants_can_vote_once_each(self):
        second = self.store.create_participant()
        for participant in (self.participant, second):
            self.store.complete_tutorial(participant)
            for round_number in range(1, 5):
                if round_number > 1:
                    self.store.start_next_round(participant, round_number - 1)
                for row in self.store.assignments(participant):
                    if row["decision"] is None:
                        self.store.mark_shown(participant, row["pair_id"])
                        self.store.submit(participant, row["pair_id"], ABSTAIN)
        report = build_report(self.path)
        self.assertEqual(len(report["reviewers"]), 2)
        self.assertTrue(all(pair["unique_local_participant_codes"] == 2 for pair in report["steward_queue"]))

    def play(self, policy, rounds=4):
        self.store.complete_tutorial(self.participant)
        benchmark = load_benchmark()["anchors"]
        for round_number in range(1, rounds + 1):
            if round_number > 1:
                self.store.start_next_round(self.participant, round_number - 1)
            for row in self.store.assignments(self.participant):
                if row["decision"] is None:
                    pair_id = row["pair_id"]
                    self.store.mark_shown(self.participant, pair_id)
                    self.store.submit(self.participant, pair_id, policy(benchmark.get(pair_id)))
        self.assertIsNone(self.store.next_pair(self.participant))
        return build_report(self.path)

    def test_perfect_anchor_answers_still_have_wide_intervals(self):
        report = self.play(lambda truth: truth or SAME)
        reviewer = report["reviewers"][0]
        for metric in ("sensitivity", "specificity"):
            estimate = reviewer[metric]
            self.assertEqual((estimate["successes"], estimate["failures"]), (2, 0))
            self.assertAlmostEqual(estimate["mean"], 2 / 3)
            self.assertLess(estimate["credible_interval_95"][0], 0.5)
        self.assertTrue(all(pair["status"] == "steward review required" for pair in report["steward_queue"]))

    def test_all_abstentions_leave_prior_unchanged(self):
        reviewer = self.play(lambda truth: ABSTAIN)["reviewers"][0]
        self.assertEqual(reviewer["all_pairs"]["coverage"], 0)
        self.assertEqual(reviewer["all_pairs"]["show_rate"], 1)
        self.assertEqual(reviewer["all_pairs"]["abstained"], 20)
        for metric in ("sensitivity", "specificity"):
            self.assertEqual(reviewer[metric]["status"], "prior only")
            self.assertEqual(reviewer[metric]["mean"], 0.5)
            self.assertEqual(reviewer[metric]["failures"], 0)

    def test_always_same_separates_sensitivity_and_specificity(self):
        reviewer = self.play(lambda truth: SAME)["reviewers"][0]
        self.assertEqual(reviewer["sensitivity"]["successes"], 2)
        self.assertEqual(reviewer["specificity"]["failures"], 2)
        self.assertAlmostEqual(reviewer["specificity"]["mean"], 1 / 3)

    def test_always_separate_reverses_class_effect(self):
        reviewer = self.play(lambda truth: SEPARATE)["reviewers"][0]
        self.assertEqual(reviewer["sensitivity"]["failures"], 2)
        self.assertEqual(reviewer["specificity"]["successes"], 2)

    def test_selective_responder_exposes_zero_class_coverage(self):
        reviewer = self.play(lambda truth: SAME if truth == SAME else ABSTAIN)["reviewers"][0]
        self.assertEqual(reviewer["specificity"]["coverage"]["coverage"], 0)
        self.assertEqual(reviewer["specificity"]["status"], "prior only")
        self.assertEqual(reviewer["sensitivity"]["coverage"]["coverage"], 1)

    def test_no_response_reports_null_coverage_and_prior(self):
        reviewer = build_report(self.path)["reviewers"][0]
        self.assertIsNone(reviewer["all_pairs"]["coverage"])
        self.assertEqual(reviewer["all_pairs"]["show_rate"], 0)
        self.assertEqual(reviewer["sensitivity"]["status"], "prior only")

    def test_private_cli_entry_point_and_read_only_behavior(self):
        self.play(lambda truth: ABSTAIN)
        before = self.path.read_bytes()
        result = subprocess.run([sys.executable, "-m", "same_firm.review", "--db", str(self.path), "--json"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["reviewers"][0]["all_pairs"]["abstained"], 20)
        self.assertEqual(before, self.path.read_bytes())

    def test_missing_report_database_does_not_create_one(self):
        missing = self.path.parent / "absent.sqlite3"
        result = subprocess.run([sys.executable, "-m", "same_firm.review", "--db", str(missing)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(missing.exists())

    def test_single_round_has_one_anchor_and_one_prior_only_metric(self):
        reviewer = self.play(lambda truth: truth or ABSTAIN, rounds=1)["reviewers"][0]
        estimates = [reviewer[metric] for metric in ("sensitivity", "specificity")]
        self.assertCountEqual([estimate["decisive_anchors"] for estimate in estimates], [0, 1])
        self.assertCountEqual([estimate["mean"] for estimate in estimates], [0.5, 0.6])
        self.assertEqual(reviewer["rounds_assigned"], 1)

    def test_rounds_alternate_without_repeated_pairs_and_stop_at_exhaustion(self):
        self.play(lambda truth: ABSTAIN)
        assignments = self.store.assignments(self.participant)
        anchors = load_benchmark()["anchors"]
        outcomes = [anchors[row["pair_id"]] for row in assignments if row["pair_id"] in anchors]
        self.assertEqual(len(assignments), 20)
        self.assertEqual(len({row["pair_id"] for row in assignments}), 20)
        self.assertEqual(len(outcomes), 4)
        self.assertTrue(all(left != right for left, right in zip(outcomes, outcomes[1:])))
        self.assertFalse(self.store.has_more_cards(self.participant))
        with self.assertRaises(DeckExhausted):
            self.store.start_next_round(self.participant, 4)
        self.assertEqual(assignments, self.store.assignments(self.participant))

    def test_next_round_cannot_skip_pending_cards(self):
        with self.assertRaises(ValueError):
            self.store.start_next_round(self.participant, 1)
        self.assertEqual(len(self.store.assignments(self.participant)), 5)

    def test_concurrent_next_round_requests_are_idempotent(self):
        self.play(lambda truth: ABSTAIN, rounds=1)
        original = self.store.assignments(self.participant)
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(lambda _: self.store.start_next_round(self.participant, 1), range(4)))
        self.assertEqual(results, [2, 2, 2, 2])
        assignments = self.store.assignments(self.participant)
        self.assertEqual(len(assignments), 10)
        self.assertEqual(assignments[:5], original)
        reviewer = build_report(self.path)["reviewers"][0]
        self.assertEqual(reviewer["all_pairs"]["show_rate"], 0.5)
        self.assertEqual(reviewer["all_pairs"]["responded"], 5)

    def test_legacy_migration_preserves_assignments_exposures_and_votes(self):
        legacy_path = self.path.parent / "legacy.sqlite3"
        participant = create_legacy_database(legacy_path)
        with sqlite3.connect(legacy_path) as connection:
            snapshots = {table: connection.execute(f"SELECT * FROM {table}").fetchall() for table in ("assignments", "exposures", "vote_events", "metadata", "tutorial_completions")}
        store = Store(legacy_path)
        Store(legacy_path)
        with sqlite3.connect(legacy_path) as connection:
            for table, rows in snapshots.items():
                self.assertEqual(connection.execute(f"SELECT * FROM {table}").fetchall(), rows)
        self.assertEqual(store.current_round(participant)["card_count"], 8)
        self.assertEqual(store.next_pair(participant), "p-a834")
        for row in store.assignments(participant):
            if row["decision"] is None:
                store.mark_shown(participant, row["pair_id"])
                store.submit(participant, row["pair_id"], ABSTAIN)
        store.start_next_round(participant, 1)
        self.assertEqual(store.current_round(participant)["card_count"], 5)
        self.assertEqual(len(store.assignments(participant)), 13)
        self.assertEqual(store.assignments(participant)[0]["decision"], SAME)


class BenchmarkTest(unittest.TestCase):
    def test_one_hidden_anchor_and_randomized_order(self):
        anchors = load_benchmark()["anchors"]
        rounds = [draw_round() for _ in range(30)]
        for pair_ids in rounds:
            self.assertEqual(len(set(pair_ids)), 5)
            self.assertNotIn(TUTORIAL.pair_id, pair_ids)
            self.assertEqual(sum(pair_id in anchors for pair_id in pair_ids), 1)
        self.assertGreater(len({tuple(pair_ids) for pair_ids in rounds}), 1)
        self.assertGreater(len({frozenset(pair_ids) for pair_ids in rounds}), 1)

    def test_reserved_domains_and_public_schema_contains_no_truth(self):
        for pair in [TUTORIAL, *PAIRS.values()]:
            self.assertEqual(set(vars(pair)), {"pair_id", "left", "right", "clues"})
            for record in (pair.left, pair.right):
                self.assertTrue(record.domain.endswith(".example"))


class PosteriorTest(unittest.TestCase):
    def test_known_polynomial_and_uniform_quantiles(self):
        self.assertAlmostEqual(beta_cdf(0.2, 2, 2), 3 * 0.2 ** 2 - 2 * 0.2 ** 3)
        for probability in (0.025, 0.5, 0.975):
            self.assertAlmostEqual(beta_quantile(probability, 1, 1), probability)

    def test_symmetric_prior_interval_and_monotonicity(self):
        prior = posterior(0, 0)
        lower, upper = prior["credible_interval_95"]
        self.assertAlmostEqual(lower + upper, 1)
        self.assertAlmostEqual(lower, 0.094299324, places=8)
        self.assertGreater(posterior(2, 0)["mean"], prior["mean"])
        self.assertLess(posterior(0, 2)["mean"], prior["mean"])

    def test_invalid_counts_rejected(self):
        for counts in ((-1, 0), (1.5, 2)):
            with self.assertRaises(ValueError):
                posterior(*counts)


if __name__ == "__main__":
    unittest.main()
