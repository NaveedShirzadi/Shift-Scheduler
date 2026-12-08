# Synthetic restaurant input: assumptions and checks

Where the data came from: We generated synthetic fast-food employee records for the semester project and the CSV format from our Sprint 1 project. The names and availability are invented for testing; they are not records from an actual restaurant. The Python program generates the schedule, not the data generator.

## Assumptions we checked

- Store hours are 7 AM to 11 PM, Monday through Sunday.
- There is at least one cook, cashier and drive-thru worker on duty throughout opening hours. The staffing file adds one extra cook and cashier from 11 AM to 3 PM, and one extra cook and drive-thru worker from 5 PM to 9 PM. That produces 112 staffing slots of four hours each, or 448 paid coverage hours for the week.
- The 20-person roster has 12 full-time employees, five part-time students, and three weekend-only employees. Full-time employees have an 8-hour daily limit and a 40-hour weekly limit; students have 6-hour daily and 24-hour weekly limits; weekend-only employees have 8-hour daily and 16-hour weekly limits.
- Students cannot work before 5 PM on class days; the separate `availability.csv` file overrides the broader default employee time ranges. Weekend availability is different.
- A few full-time workers say they can be available seven days, but this does not mean seven days of shifts. The 40-hour weekly limit prevents assigning them full-length shifts all seven days.
- Monday 3–7 PM drive-thru coverage is hard to cover: only one employee qualifies and is available for that entire four-hour slot in our 20-person file. This is a useful risk to point out, not a claim that restaurants normally operate this way.
- `hours_already_worked` is 0 because the sample starts on Monday of a new week. Preferred weekly hours are targets, not hard requirements. Required roles, availability, daily and weekly hour limits and coverage are hard requirements.
- We model time with 30-minute blocks, and a 30-minute meal requires another qualified employee to cover it. The break model is simplified for the class project, not a guarantee of legal compliance.

## The source files

`data/restaurant20/employees.csv` has the 20 employees and both daily and weekly limits. `data/restaurant20/availability.csv` contains the students' per-day class restrictions. `data/restaurant20/staffing_needs.csv` supplies the day/role/time demand. `data/restaurant50/` is the 50-person sample dataset with the same restaurant demand, not a 50-worker *requirement* at all times.

These files are reproducible using `python3 scripts/create_sample_data.py`. That script only writes input CSV files; it does not choose assignments.

## What we fact-checked

We checked that both daily and weekly hour limits are present. We also checked that no student is marked available during the stated class-time window, that there are no missing IDs or invalid HH:MM values, and that weekend-only employees are not assigned outside Saturday and Sunday. We used the program's validity checker on generated weekly schedules. This is still fictional staffing data, not a manager-verified roster.
