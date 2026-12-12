"""Private, read-only local CLI; deliberately absent from the Streamlit game."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from same_firm.benchmark import load_benchmark
from same_firm.catalog import ABSTAIN, CATALOG_VERSION, SAME, SEPARATE
from same_firm.reliability import posterior
from same_firm.store import database_path


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def coverage(rows):
    assigned = len(rows)
    shown = sum(row["shown_at"] is not None for row in rows)
    responded = sum(row["decision"] is not None for row in rows)
    abstained = sum(row["decision"] == ABSTAIN for row in rows)
    decisive = responded - abstained
    return {
        "assigned": assigned,
        "shown": shown,
        "responded": responded,
        "abstained": abstained,
        "decisive": decisive,
        "shown_without_response": shown - responded,
        "show_rate": rate(shown, assigned),
        "response_rate": rate(responded, shown),
        "coverage": rate(decisive, shown),
    }


def build_report(path):
    benchmark = load_benchmark()
    database = Path(path).resolve()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN")
        version = connection.execute("SELECT value FROM metadata WHERE key='catalog_version'").fetchone()
        if version is None or version["value"] != CATALOG_VERSION:
            raise ValueError("Database and benchmark versions differ")
        participant_ids = [row[0] for row in connection.execute("SELECT participant_id FROM participants ORDER BY created_at, participant_id")]
        all_rows = [dict(row) for row in connection.execute(
            "SELECT a.participant_id, a.pair_id, e.shown_at, v.decision "
            "FROM assignments a LEFT JOIN exposures e USING(participant_id, pair_id) "
            "LEFT JOIN vote_events v USING(participant_id, pair_id)"
        )]
        has_rounds = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='rounds'").fetchone()
        round_rows = [dict(row) for row in connection.execute("SELECT * FROM rounds")] if has_rounds else []
    reviewers = []
    for participant_id in participant_ids:
        rows = [row for row in all_rows if row["participant_id"] == participant_id]
        reviewer = {"participant_id": participant_id, "all_pairs": coverage(rows)}
        reviewer["rounds_assigned"] = sum(row["participant_id"] == participant_id for row in round_rows) if has_rounds else int(bool(rows))
        for outcome, metric in ((SAME, "sensitivity"), (SEPARATE, "specificity")):
            anchors = [row for row in rows if benchmark["anchors"].get(row["pair_id"]) == outcome]
            successes = sum(row["decision"] == outcome for row in anchors)
            failures = sum(row["decision"] in (SAME, SEPARATE) and row["decision"] != outcome for row in anchors)
            reviewer[metric] = {**posterior(successes, failures), "coverage": coverage(anchors)}
        reviewers.append(reviewer)
    queue = []
    for pair_id, reason in benchmark["steward_queue"].items():
        rows = [row for row in all_rows if row["pair_id"] == pair_id]
        votes = [row for row in rows if row["decision"] is not None]
        queue.append({
            "pair_id": pair_id,
            "status": "steward review required",
            "reason": reason,
            "unique_local_participant_codes": len({row["participant_id"] for row in votes}),
            "response_counts": {outcome: sum(row["decision"] == outcome for row in votes) for outcome in (SAME, SEPARATE, ABSTAIN)},
            "coverage": coverage(rows),
        })
    return {
        "catalog_version": CATALOG_VERSION,
        "notice": "Private local report. Participant codes are not verified independent people. No ranking, cheating classification, consensus truth, combined probability or merge action.",
        "model": {
            "prior": "Independent Beta(2,2) priors for sensitivity and specificity; four pseudo-observations per metric, centered at 0.5.",
            "likelihood": "Within each true class, decisive anchor votes are modeled as exchangeable independent Bernoulli trials conditional on reviewer ability. This is a simplifying assumption, not an established property.",
            "interpretation": "Sensitivity = P(same vote | same anchor, decisive response). Specificity = P(separate vote | separate anchor, decisive response). Neither measures behavior on withheld or abstained cases.",
            "uncertainty": "Equal-tailed 95% posterior credible intervals; descriptive demo estimates, not calibrated population guarantees.",
            "selection": "Abstentions and missing votes affect coverage only. Inspect class-specific show-rate and coverage alongside every posterior.",
            "rounds": "Evidence accumulates over unique pairs across all rounds for each local participant code. New five-card rounds have one anchor, alternating true class across rounds; a single round leaves one class at its prior. Existing assignments retain their original size. No anti-cheating detection is claimed.",
            "denominators": "show_rate=shown/assigned; response_rate=responded/shown; coverage=decisive/shown. Null means denominator zero. Shown means server rendered the pair, not proof it was read.",
        },
        "reviewers": reviewers,
        "steward_queue": queue,
    }


def percent(value):
    return "n/a" if value is None else f"{value:.1%}"


def render_text(report):
    lines = ["PRIVATE — Same Firm reviewer report", report["notice"], ""]
    lines.extend(report["model"].values())
    for reviewer in report["reviewers"]:
        counts = reviewer["all_pairs"]
        lines.extend([
            "",
            f"Participant {reviewer['participant_id']}",
            f"  Rounds assigned {reviewer['rounds_assigned']}; evidence and coverage below accumulate across rounds",
            f"  Shown/assigned {counts['shown']}/{counts['assigned']} ({percent(counts['show_rate'])}); responses {counts['responded']}; abstentions {counts['abstained']}; shown unanswered {counts['shown_without_response']}",
            f"  Decisive/shown coverage {counts['decisive']}/{counts['shown']} ({percent(counts['coverage'])})",
        ])
        for metric in ("sensitivity", "specificity"):
            estimate = reviewer[metric]
            lower, upper = estimate["credible_interval_95"]
            counts = estimate["coverage"]
            lines.extend([
                f"  {metric.title()}: Beta({estimate['alpha']},{estimate['beta']}), mean {percent(estimate['mean'])}, 95% interval [{percent(lower)}, {percent(upper)}] — {estimate['status']}",
                f"    Successes {estimate['successes']}; failures {estimate['failures']}; anchors shown/assigned {counts['shown']}/{counts['assigned']} ({percent(counts['show_rate'])}); decisive/shown {counts['decisive']}/{counts['shown']} ({percent(counts['coverage'])}); abstentions {counts['abstained']}",
            ])
    lines.extend(["", "Steward queue — unresolved pairs always require review; counts are not truth."])
    for pair in report["steward_queue"]:
        lines.append(f"  {pair['pair_id']}: {pair['reason']}; {pair['response_counts']}; {pair['unique_local_participant_codes']} unique local codes")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--json", action="store_true", help="Print private structured report to stdout")
    arguments = parser.parse_args()
    try:
        report = build_report(arguments.db)
    except (sqlite3.Error, ValueError) as error:
        parser.exit(2, f"Cannot read demo database: {error}\nStart and play the game first, or pass --db.\n")
    print(json.dumps(report, indent=2) if arguments.json else render_text(report))


if __name__ == "__main__":
    main()
