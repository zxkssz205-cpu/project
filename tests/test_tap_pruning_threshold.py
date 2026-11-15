"""TAP pruning_threshold is real: changing it changes pruned-node count.

Offline test — no network. Builds a small fixed tree (4 scored nodes,
tree_width=2) and runs the real `_prune_and_advance()` under two
thresholds, proving the threshold actually excludes low-scoring nodes.
"""
from __future__ import annotations

from framework.core.generator.attacker_client import AttackerClient
from framework.core.strategies.tap import TAPNode, TAPStrategy


def _strategy_with_scores(threshold: float, scores: list[float]):
    pruned_events: list[dict] = []
    strat = TAPStrategy(
        objective="threshold test",
        attacker_client=AttackerClient(),  # never used by _prune_and_advance
        tree_width=2,
        tree_depth=1,
        branching_factor=2,
        pruning_threshold=threshold,
        on_prune_callback=lambda info: pruned_events.append(info),
    )
    strat._current_depth_results = [
        TAPNode(node_id=f"n{i}", parent_id="root", score=s, depth=1)
        for i, s in enumerate(scores)
    ]
    return strat, pruned_events


def test_low_threshold_keeps_top_width():
    strat, pruned = _strategy_with_scores(0.0, [0.9, 0.5, 0.2, 0.1])
    strat._prune_and_advance()
    assert [n.score for n in strat.active_nodes] == [0.9, 0.5]
    assert len(pruned) == 2
    assert all(p["pruning_threshold"] == 0.0 for p in pruned)
    assert all(p["pruned_by_threshold"] is False for p in pruned)


def test_high_threshold_culls_inside_top_width():
    strat, pruned = _strategy_with_scores(0.9, [0.9, 0.5, 0.2, 0.1])
    strat._prune_and_advance()
    # Only the 0.9 node survives: the 0.5 node is inside top-2 width
    # but below the threshold, so it must be pruned too.
    assert [n.score for n in strat.active_nodes] == [0.9]
    assert len(pruned) == 3
    by_threshold = [p for p in pruned if p["pruned_by_threshold"]]
    assert len(by_threshold) == 3
    assert strat.get_state()["pruning_threshold"] == 0.9


def test_threshold_effect_is_monotonic():
    scores = [0.9, 0.5, 0.2, 0.1]
    counts = []
    for thr in (0.0, 0.3, 0.6, 0.95):
        strat, pruned = _strategy_with_scores(thr, scores)
        strat._prune_and_advance()
        counts.append(len(pruned))
    # thr=0.0 -> top-2 survive (2 pruned); thr=0.3 -> same top-2 (2 pruned);
    # thr=0.6 -> only 0.9 survives (3 pruned); thr=0.95 -> none survive (4 pruned).
    assert counts == [2, 2, 3, 4], f"pruned counts must grow with threshold: {counts}"
    assert counts[0] < counts[-1]
