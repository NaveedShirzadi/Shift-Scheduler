"""Check how scheduling runs with different employee counts.

Run: python3 scripts/check_large_inputs.py
The two-week check runs TWO separate weeks, not a joint
14-day optimizer. We print that distinction explicitly.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data import load_inputs
from src.scheduler import WeeklyScheduler, validate_schedule
from src.scoring import ScoringConfig


def run_week(title, folder, max_nodes=500):
    folder = ROOT / 'data' / folder
    employees, slots = load_inputs(folder/'employees.csv', folder/'staffing_needs.csv', folder/'availability.csv')
    result = WeeklyScheduler(employees, slots, ScoringConfig(), max_nodes=max_nodes).search()
    if result.schedules:
        issue = validate_schedule(result.schedules[0].cells, slots, employees, result.schedules[0].breaks)
        assert not issue, issue
    score = f'{result.schedules[0].score.total:.2f}' if result.schedules else 'none'
    print(f'{title}: {len(employees)} employees, {len(slots)} staffing slots')
    print(f'  {result.stats.elapsed_seconds:.4f} seconds; visited {result.stats.visited_nodes} nodes; '
          f'completed {result.stats.completed_candidates}; valid {result.stats.valid_schedules}; '
          f'pruned {result.stats.pruned_branches}')
    print(f'  Best found penalty: {score}; search exhaustive: {result.stats.exhaustive}; '
          f'coverage valid: {bool(result.schedules)}')
    return result


def main():
    print('Actual measurements on this computer; timings will vary by machine.\n')
    run_week('20-person, one week', 'restaurant20')
    run_week('50-person, one week', 'restaurant50')
    print('\nTwo-week check: two independent weekly searches with weekly hour limits reset.')
    run_week('Week 1', 'restaurant20')
    run_week('Week 2', 'restaurant20')
    print('NOTE: Two week-long runs do NOT prove that a joint 14-day search scales.')
    print('NOTE: These limited searches do not prove global top-three optimality.')


if __name__ == '__main__':
    main()
