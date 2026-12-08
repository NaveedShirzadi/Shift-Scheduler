# Sprint 2 scoring research and weight derivation

## Conclusion

There is no universal 40/30/20/10 employee scheduling formula published by Timefold, Google or another app. Their documentation supports (a) hard constraints for legal/required coverage and (b) soft preferences with adjustable relative weights, then evaluation against realistic schedule examples. We do NOT claim the weights are copied from a commercial scheduler.

To avoid arbitrary numbers, this version derives its default weights from the rank-sum method of multi-criteria decision analysis. The team confirmed this priority ordering for the class prototype. No real restaurant was interviewed for these values.

## How we derived 40%, 30%, 20%, 10%

The team's proposed priority order for the prototype is:

1. Overtime/labor premium: high financial priority (O)
2. Employee preferences: avoid unpopular days or mornings (P)
3. Short shifts: avoid very fragmented work (S)
4. Difference from desired hours: promote reasonable allocation (D)

Rank-sum weighting assigns each ranked factor `n - rank + 1` points. For four factors, points are 4, 3, 2, 1. Dividing by 4+3+2+1 = 10 produces:

| Goal | Rank | Rank-sum points | Derived weight |
|---|---:|---:|---:|
| Overtime | 1 | 4 | 40% |
| Preferences | 2 | 3 | 30% |
| Short shifts | 3 | 2 | 20% |
| Desired-hours difference | 4 | 1 | 10% |

Therefore, Penalty = 0.40 O + 0.30 P + 0.20 S + 0.10 D, with each component normalized to 0–100 and lower better. The implementation stores the same weights in `scoring_config.json` (as `overtime_weight`, `preferences_weight`, `short_weight`, `desired_weight`) and includes `rank_sum_weights()` in `src/scoring.py` to reproduce the calculation.

The team finalized the 40/30/20/10 weights after discussing the scoring approach with the professor on November 19, 2026. The values are documented prototype priorities, not weights taken from a commercial product.

## What the published sources support

1. Timefold: Employee Shift Scheduling — Constraints and weights. Distinguishes mandatory rules from soft goals and recommends selecting goals and tuning weights by analyzing realistic schedules; suggests named profiles for different manager objectives. https://docs.timefold.ai/employee-shift-scheduling/latest/faq/constraints-and-weights
2. Timefold: Fairness / balance time worked. Discusses workload fairness and adjustment for part-time vs full-time differences. https://docs.timefold.ai/employee-shift-scheduling/latest/employee-resource-constraints/fairness/balance-time-worked
3. Google: Workforce Scheduling API. Models required coverage, employee preferences, work limits, and wage/budget constraints, with mandatory vs ranked priorities. https://developers.google.com/optimization/service/scheduling/workforce_scheduling
4. Google: OR-Tools employee scheduling. Uses a scheduling objective to maximize fulfilled employee shift requests rather than showing all solutions. https://developers.google.com/optimization/scheduling/employee_scheduling
5. Weighting methods review (Applied Sciences, 2021). Describes rank-sum: `w(rank) = (n - rank + 1) / (n(n+1)/2)` and limitations when rank order is all that is known. https://www.mdpi.com/2076-3417/11/21/10397

## Calibration assumptions you must disclose

The current fixed 0–100 normalization references (10 overtime hours, 5 short shifts, 20 hours average desired gap, 5 preference violations) are reference values for this sample project, not published restaurant benchmarks. This avoids mixing raw hours and event counts in one weighted formula. They remain adjustable and require agreement. To justify them in future, calibrate with real historic schedules or a manager's explicit unacceptable thresholds, then hold them fixed while comparing candidates for the same week. Do not infer reference values from just the schedules found so far during backtracking.

- O: `min(100, overtime_hours / 10 * 100)`; only extra overtime caused by this schedule.
- P: `min(100, preference_violations / 5 * 100)`; one per employee-day avoided and one per employee-day assigned a dispreferred morning.
- S: `min(100, short_shifts / 5 * 100)`; a shift is short if it is less than 3 hours, with a covered meal not splitting the shift.
- D: `min(100, average_abs_gap_from_desired_hours / 20 * 100)`; calculated only for employees with a stated target.

All hard requirements (staffing coverage, availability, role capability, overlap, maximum hours and valid meal coverage) must be satisfied before scoring. Real legal overtime and meal rules vary by jurisdiction; this is an academic sample model, not a compliance engine.

## Top three: two deliberately different definitions

Default manager view: `python run_schedule.py rank` shows one representative of each of the best three distinct real penalty values. If there are fewer than three different score levels, it tells you so rather than inventing extra points. This is useful for explaining why one choice ranks above another. It is not the mathematical top-three individual schedules when true ties exist.

Strict professor-style top three: `python run_schedule.py rank --show-score-ties` displays the three lowest-scoring valid assignments, even if their scores tie. This matches the literal k-best-schedules definition. Use this mode when verifying the professor's tie examples.

Both modes retain real scores. Neither shifts, perturbs, or fabricates the values. Branch and Bound uses the current third-place actual score for the selected mode (never the third-best candidate chosen by adding a fake bonus).

## One hand-checkable test

With `data/small`, there are 9 possible schedules. Under rank-sum weights, the strict top three score 0, 0, 6. The manager-view top three *distinct quality levels* score 0, 6, 8. Both are correct under their different, clearly labeled definitions. Our small-test exhaustive search verifies these scores; pruning returns the same results in each mode.

## Short explanation

> We researched Timefold and Google's scheduling models. They score feasible schedules using different business priorities, but there isn't one universal set of weights. To avoid just guessing, we ranked our four goals from the manager's perspective and applied the published rank-sum multi-criteria method. It gives weights 40%, 30%, 20%, 10%, which our team can tune when we test real input. We keep hard requirements separate. We also distinguish literal top-three assignments from three distinct score levels so a manager can actually see the ranking difference.
