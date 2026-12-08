"""Find valid schedules with different employee assignments.

These choices may not be the three best possible schedules overall.
"""
from .scheduler import WeeklyScheduler, SearchStats, SearchResult


def different_blocks(a, b):
    # How many half-hour staffing requirements change assigned employee?
    return sum(a.cells[key] != b.cells[key] for key in a.cells)


def search_diverse_options(employees, slots, config, *, max_nodes=150, min_changed_blocks=24, min_score_gap=1.0,
                           attempts=5, pruning=True):
    pool = {}
    overall = SearchStats()
    overall.exhaustive = False  # Different search orderings do not prove global optimality.
    for seed in range(attempts):
        result = WeeklyScheduler(employees, slots, config, pruning=pruning,
                                 max_nodes=max_nodes, top_k=8,
                                 distinct_scores=True, search_seed=seed).search()
        for schedule in result.schedules:
            pool[schedule.signature] = schedule
        st = result.stats
        overall.visited_nodes += st.visited_nodes
        overall.completed_candidates += st.completed_candidates
        overall.valid_schedules += st.valid_schedules
        overall.invalid_schedules += st.invalid_schedules
        overall.pruned_branches += st.pruned_branches
        overall.rejected_assignments += st.rejected_assignments
        overall.elapsed_seconds += st.elapsed_seconds

    ordered = sorted(pool.values(), key=lambda s: (s.score.total, s.signature))
    chosen = []
    for candidate in ordered:
        if any(abs(candidate.score.total - s.score.total) < min_score_gap for s in chosen):
            continue
        if all(different_blocks(candidate, s) >= min_changed_blocks for s in chosen):
            chosen.append(candidate)
        if len(chosen) == 3:
            break

    note = (f'Diverse options chosen from {len(pool)} unique complete schedules found '
            f'across {attempts} limited searches. At least {min_changed_blocks} half-hour '
            f'coverage blocks and at least {min_score_gap:g} score point differ between every pair. The three options are '
            'ranked by actual penalties, but are NOT the literal three lowest scores '
            'without the diversity rule.')
    if len(chosen) < 3:
        note += f' Only {len(chosen)} options satisfied the diversity rule; no scores were invented.'
    result = SearchResult(chosen, overall, None if chosen else 'No valid diverse options were found', True)
    result.selection_note = note
    return result
