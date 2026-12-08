# Manually checked small case (9 combinations)

Two 4-hour shifts: Monday 10:00–14:00 and Tuesday 14:00–18:00. Three qualified cooks: Maria (38 hours already worked), Alex (30), Jo (36; avoids mornings). Desired-hours targets are blank and every shift is 4 hours, so the only nonzero penalties are overtime and morning preference violations.

Research-based rank-sum defaults: 40% overtime; 30% preferences; 20% short shifts; 10% desired hours. Overtime reference is 10 hours and preference reference 5 violations. Thus each overtime hour adds 4 points, and one preference violation adds 6 points.

| Monday / Tuesday | Overtime | Preference violations | Score |
|---|---:|---:|---:|
| Alex / Alex | 0 | 0 | 0 |
| Alex / Jo | 0 | 0 | 0 |
| Jo / Alex | 0 | 1 | 6 |
| Maria / Alex | 2 | 0 | 8 |
| Maria / Jo | 2 | 0 | 8 |
| Alex / Maria | 2 | 0 | 8 |
| Jo / Maria | 2 | 1 | 14 |
| Jo / Jo | 4 | 1 | 22 |
| Maria / Maria | 6 | 0 | 24 |

The manager view returns 0, 6, 8: one best representative for each of the first three different actual penalty values. The strict k-best-schedules view returns 0, 0, 6 and includes both tied first-place assignments.

The professor's pedagogical 0, 0, 20 example uses a *different* formula (10 × overtime hours + 25 × preference violations), so these results are not expected to match 0,0,20. This test uses two separate days to avoid the eight-hour covered-meal issue while exercising our team's proposed formula.

Run:
```
python run_schedule.py compare --employees data/small/employees.csv --needs data/small/staffing_needs.csv
python run_schedule.py compare --show-score-ties --employees data/small/employees.csv --needs data/small/staffing_needs.csv
```

In both ranking modes, exhaustive search and safe-pruned search return the same results; the pruned run checks fewer completed assignments.
