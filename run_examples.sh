#!/bin/sh
# Run common project examples from the project folder.
set -eu
cd "$(dirname "$0")"
mkdir -p output

printf '\n1) Realistic 20-person input validation\n'
python3 run_schedule.py validate > output/validation.txt
cat output/validation.txt

printf '\n2) Three best-found distinct-score schedules (strict score ranking is a separate option)\n'
python3 run_schedule.py rank --max-nodes 500 --details --output output/week_20.json > output/week_20.txt
head -n 28 output/week_20.txt

printf '\n3) Three genuinely different manager options (different staffing, real penalties)\n'
python3 run_schedule.py rank --diverse-options --details > output/ranked_schedules.txt
head -n 34 output/ranked_schedules.txt

printf '\n4) Small and medium exact Branch and Bound comparisons\n'
python3 run_schedule.py compare --employees data/small/employees.csv --needs data/small/staffing_needs.csv > output/small_search_comparison.txt
python3 run_schedule.py compare --employees data/medium/employees.csv --needs data/medium/staffing_needs.csv > output/search_comparison.txt
grep -E 'Completed candidate schedules|Pruned branches|Same exact top 3' output/search_comparison.txt

printf '\n5) Wednesday cook calls out for the whole day\n'
python3 run_schedule.py callout --employee-id 6 --day Wed --start 07:00 --end 23:00 --max-nodes 350 --repair-nodes 80 --output output/callout_schedule.json > output/callout.txt
grep -A12 'CORE 2 - CALLOUT REPAIR' output/callout.txt

printf '\n6) Large input tests (20 / 50 / 2 separate weeks)\n'
python3 scripts/check_large_inputs.py > output/large_inputs.txt
cat output/large_inputs.txt

printf '\n7) Honest impossible coverage case (failure is expected)\n'
if python3 run_schedule.py rank --employees data/small/employees.csv --needs data/small/staffing_impossible.csv > output/impossible_schedule.txt 2>&1; then
    echo 'Unexpected: impossible case returned success; inspect impossible_schedule.txt'
    exit 1
fi
cat output/impossible_schedule.txt

printf '\n8) Automated tests\n'
python3 -m unittest discover -s tests -v > output/tests.txt 2>&1
tail -n 6 output/tests.txt

printf '\nResults are saved under output/.\n'
