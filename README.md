# Restaurant Shift Scheduler

## Project Overview

Our COMP 490 Senior Design project helps restaurant managers make employee schedules. The program reads employee information and staffing needs from CSV files, checks scheduling rules, and creates possible schedules. It can also find replacement workers when an employee calls out.

### Project Demo Video

[Watch Our Restaurant Shift Scheduler Demo](https://drive.google.com/file/d/11hi58hrvRKwnRtYlq1oQO8ve8zk5epbM/view?usp=sharing)

## Project Features

### CORE 1: Build the Schedule

In Sprint 1, we built a Python scheduler that creates a schedule for one day. In Sprint 2, we expanded it to cover a full week.

The program can:
- Read employee roles, availability, and working-hour limits from CSV files.
- Assign employees to shifts based on their qualifications and availability.
- Check for overlapping shifts, maximum hours, staffing coverage, and required meal breaks.
- Compare different valid schedules using a scoring system.
- Use backtracking and Branch and Bound to search for schedule options.
- Report when a valid schedule cannot be found.

### CORE 2: Employee Call-Outs

If an employee cannot work, the program checks which shifts are affected and searches for qualified replacements. It currently handles one employee call-out at a time.

## Technologies

- Python 3.10 or newer
- CSV files for employee and staffing information
- JSON for scoring settings and optional saved results
- Git and GitHub

No extra Python packages are required.

## How to Run

Download the repository and open its folder in VS Code or Terminal. Run the commands from the main project folder.

Check the input files:

```bash
python3 run_schedule.py validate
```

Show three different weekly schedule options:

```bash
python3 run_schedule.py rank --diverse-options
```

Show the full employee assignments for those options:

```bash
python3 run_schedule.py rank --diverse-options --details
```

Find replacements for an employee who calls out on Wednesday:

```bash
python3 run_schedule.py callout --employee-id 6 --day Wed --start 07:00 --end 23:00 --max-nodes 350 --repair-nodes 80
```

Run the automated tests:

```bash
python3 -m unittest discover -s tests -v
```

The main example uses 20 fictional employees and a restaurant open from 7 AM to 11 PM, seven days a week. The input files are in `data/restaurant20/`.

For additional examples, run `sh run_examples.sh`. The results are saved in an `output/` folder.

## How Schedule Scores Work

The program compares valid schedules using this formula:

```text
Score = 0.40 O + 0.30 P + 0.20 S + 0.10 D
```

- O: Overtime
- P: Employee preferences
- S: Short shifts
- D: Difference from desired working hours

Lower scores are better. The program uses a search limit for larger cases, so its results are the best options found within that limit, not necessarily the best possible schedules overall.

More details are in `docs/SCORING_RESEARCH.md`.

## Project Folders

- `src/` - Current scheduling code
- `sprint1/` - Original Sprint 1 code
- `data/` - Sample employee and staffing files
- `tests/` - Automated tests
- `docs/` - Project explanations and test results
- `examples/` - Saved example results
- `scripts/` - Tools for creating and checking sample data

The main program is `run_schedule.py`. To run the original Sprint 1 scheduler, use `python3 run_sprint1.py`.

## Team Members and Responsibilities

Our team divided responsibilities across Sprint 1 and Sprint 2:

- Ismael Guevara Regalado - Employee Class, connecting the program's features, call-out integration, and GitHub organization.
- Alberto Gonzalez - Employee and staffing CSV files, availability information, input validation, and sample data.
- Pablo Mantanic - Daily and weekly scheduling, backtracking, Branch and Bound, and performance checks.
- Naveed Shirzadi - Schedule scoring, ranking and comparing options, meal-break coverage, and displaying results.
- Samina Hossain Juthi - Running tests, checking invalid and impossible cases, reviewing schedule results, and documenting test results.

## Project Status

Completed in COMP 490: Daily and weekly scheduling, CSV input checks, ranked schedule options, Branch and Bound, meal-break coverage checks, and single-employee call-out repair.

Planned for COMP 491: Improve performance on larger schedules, handle multiple call-outs, expand real-world scheduling rules, and improve the website or graphical interface.

This is a classroom project and is not intended to replace real payroll or labor-law compliance software.
