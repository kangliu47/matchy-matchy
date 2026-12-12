"""Server-side benchmark loading and balanced assignment. Never render this data."""

import json
import random
from pathlib import Path

from same_firm.catalog import CATALOG_VERSION, PAIRS, SAME, SEPARATE


BENCHMARK_PATH = Path(__file__).resolve().parent.parent / "internal" / "benchmark.json"


def load_benchmark():
    benchmark = json.loads(BENCHMARK_PATH.read_text())
    if benchmark["version"] != CATALOG_VERSION:
        raise ValueError("Benchmark and catalog versions differ")
    anchors = benchmark["anchors"]
    if set(anchors.values()) != {SAME, SEPARATE}:
        raise ValueError("Benchmark must contain both binary classes")
    if set(anchors) & set(benchmark["steward_queue"]):
        raise ValueError("Unresolved pairs cannot be benchmark truth")
    if set(anchors) | set(benchmark["steward_queue"]) != set(PAIRS):
        raise ValueError("Every catalog pair needs an explicit role")
    return benchmark


class DeckExhausted(ValueError):
    pass


def draw_round(previous_pair_ids=(), previous_anchor=None):
    benchmark = load_benchmark()
    generator = random.SystemRandom()
    used = set(previous_pair_ids)
    anchors = benchmark["anchors"]
    if previous_anchor is not None:
        outcome = SEPARATE if anchors[previous_anchor] == SAME else SAME
    else:
        counts = {outcome: sum(anchors.get(pair_id) == outcome for pair_id in used) for outcome in (SAME, SEPARATE)}
        outcome = generator.choice([outcome for outcome in counts if counts[outcome] == min(counts.values())])
    pool = [pair_id for pair_id, truth in anchors.items() if truth == outcome and pair_id not in used]
    unresolved = [pair_id for pair_id in benchmark["steward_queue"] if pair_id not in used]
    if not pool or len(unresolved) < 4:
        raise DeckExhausted("You have completed the available demo cards. Your saved decisions are preserved.")
    selected = generator.sample(pool, 1) + generator.sample(unresolved, 4)
    generator.shuffle(selected)
    return selected
