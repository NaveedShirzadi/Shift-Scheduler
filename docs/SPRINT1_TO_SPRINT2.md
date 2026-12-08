# How our Sprint 1 project became Sprint 2

This guide explains the updated code in the same terms as our original Sprint 1 project. The original Sprint 1 files are in `sprint1/`. The weekly scheduler does not directly run `sprint1/schedulerTesting.py`, but it uses the same employee-role, half-hour block, and assign/undo approach.

## What stayed the same

- Employee Class: We still use `class Employee` with `__init__`, `can_work_role()`, `is_available()`, `can_work_hours()`, `can_add_block()`, `get_working_hours()`, and `role_count()`.
- Input: Employee information is still read from CSV, with multiple roles separated by `|`.
- Roles: We still check whether an employee is qualified for `cook`, `cashier`, or `drive_thru` before assigning that role.
- Time: Scheduling uses 30-minute blocks. Sprint 2 stores each half-hour as an integer, so 10:00 is block 20 and 10:30 is block 21. This avoids errors when comparing decimal times.
- Search: Sprint 1's `solve()` used backtracking: assign an employee, try the next spot, and undo the choice if it fails. Sprint 2's `WeeklyScheduler._dfs()` follows the same pattern but keeps looking after finding a valid schedule.
- Greedy order: Sprint 1 used continuing employees and employees with fewer roles as preferences. Sprint 2's `_ordered_candidates()` similarly sorts eligible workers, but does not let that order override mandatory constraints or the top-three search.
- Breaks: Workers still need covered meal breaks. A replacement must be qualified and available.

## What changed

| Sprint 1 | Sprint 2 |
| --- | --- |
| One day | A complete week |
| Stop at the first valid schedule | Keep searching and score several schedules |
| One schedule printed | Three ranked options and explanations |
| No weekly scoring | Four-factor penalty score |
| Backtracking when a choice fails | Backtracking + safe Branch and Bound pruning |
| No call-out repair | CORE 2 replaces missed blocks where possible |
| Staffing needs written in test scripts | Staffing needs read from CSV |

## Simple order of functions

1. Run `run_schedule.py`.
2. `src/cli.py` reads the command and file paths.
3. `src/data.py` loads and validates employees and staffing needs.
4. `src/employee.py` keeps the employee information and helper methods.
5. `src/scheduler.py` tries eligible assignments, checks constraints, and places covered breaks.
6. `src/scoring.py` calculates the penalty for a completed valid schedule.
7. The scheduler keeps the top three and uses `safe_partial_lower_bound()` while searching to avoid impossible-to-improve branches.
8. `src/reporting.py` prints the results.
9. For a call-out, `src/callouts.py` repairs the affected part of the selected schedule.

## A few things everyone should be able to explain

- A valid schedule must cover every required role without overlapping an employee or breaking their allowed availability/hours.
- A low score is better because each part of the score is a penalty.
- The four scoring weights come from ranking four goals and assigning 4, 3, 2, and 1 points (rank-sum), not from copying percentages from a commercial app.
- For the literal top three, tied schedules may have tied scores. Our default manager display keeps three different score levels instead, so the difference between options is visible.
- Branch and Bound does not keep only the locally best choice. It stops searching a branch only when a safe lower bound proves the branch cannot enter the current top three.
- A large weekly search may stop at its configured node limit. In that situation, call the schedules *best found*, not mathematically proven best.
- A call-out replaces only work lost during the employee's absence. The program tries to leave unaffected shifts unchanged.

## Commands to practice

```bash
python3 run_sprint1.py
python3 run_schedule.py validate
python3 run_schedule.py rank --details
python3 run_schedule.py compare --employees data/small/employees.csv --needs data/small/staffing_needs.csv
python3 run_schedule.py callout --employee-id 6 --day Wed --start 07:00 --end 23:00 --max-nodes 350 --repair-nodes 80
python3 -m unittest discover -s tests -v
```

Run these examples to compare the original daily scheduler with the current weekly version.
