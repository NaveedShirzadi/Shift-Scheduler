# Tests and known limitations

Run `python3 -m unittest discover -s tests -v`. The updated project contains 24 automated tests covering the original Sprint 1 runner, CSV errors, availability, hour limits, score calculation, top-three correctness on small cases, Branch and Bound, meal breaks, full-week coverage, 20/50 employee fixtures, diverse alternatives and Wednesday call-out repair.

## Exact examples

- `data/small/` has 9 complete candidates, and the exact distinct score levels are 0, 6 and 8. Strict ranking includes genuine ties.
- `data/medium/` has 4 cooks and 3 independent shifts, so exactly 4^3 = 64 candidate assignments. The unpruned run completes all 64; Branch and Bound completes 25, pruning 27 branches. Both searches are exhaustive and give the same 0.75 / 13.50 / 17.75 score levels. Timings vary by computer.

## Realistic restaurant week

- `data/restaurant20/`: 20 synthetic employees, seven days, 7 AM-11 PM, 112 staffing slots / 448 hours of coverage. Valid results satisfy all modeled hard constraints. Search is limited; the displayed three are best-found alternatives, not proof of optimality.
- `rank --diverse-options`: three actually different score levels with a pairwise staffing difference of at least 24 half-hour assignments. This adds a diversity rule and is not the literal top three by penalty.
- Wednesday cook call-out: ID 6 is removed for the whole Wednesday absence period. Replacement coverage is found and checked; the repair may also reach its node budget.
- `data/restaurant50/`: validates and finds full-week scheduling options with 50 employees under the same fixed restaurant demand.
- `python3 scripts/check_large_inputs.py` measures one week with 20 employees, one week with 50 employees, and two separate weekly runs. That is a repeated-run test rather than a joint 14-day scheduling algorithm.

## Remaining limitations

The top-three guarantee is only established in the fully explored small and medium examples. Search limits and the simplified break/overtime model remain. The input is synthetic, not drawn from real restaurant payroll or manager interviews. To see current runtime and candidate counts on your computer, run `sh run_examples.sh`.

### Call-out regression check
The current call-out code prevents the unavailable employee from being selected as a break-relief replacement within the absence period. The existing full-week call-out test now checks finalized coverage cells as well as the initial assignments. The 24-test suite passed in the last checked version. Re-run the suite on your machine after changing the code.
