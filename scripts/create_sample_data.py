"""Reproducible synthetic fast-food employee and staffing CSVs.

These are fictional input records, not generated schedules. The scheduler chooses
assignments. Data assumptions are described in docs/SAMPLE_DATA.md.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["id","name","roles","available_start","available_end","max_hours","days_available",
          "max_weekly_hours","hours_already_worked","desired_weekly_hours","avoid_mornings","avoid_days","waive_meal"]
WEEKDAYS = "Mon|Tue|Wed|Thu|Fri"
LATE_WEEK = "Wed|Thu|Fri|Sat|Sun"

BASE = [
(1,"Daniel","cook","07:00","15:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(2,"Ana","cook|cashier","07:00","17:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(3,"Carlos","cook","15:00","23:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"yes","","no"),
(4,"Mia","cook|drive_thru","11:00","23:00",8,"Tue|Wed|Thu|Fri|Sat",40,0,38,"no","","no"),
(5,"Olivia","cook","07:00","17:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(6,"Ethan","cook|cashier","11:00","23:00",8,"Mon|Tue|Wed|Thu|Fri|Sat",40,0,38,"yes","","no"),
(7,"Ben","cashier","07:00","15:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(8,"Noah","cashier","15:00","23:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"yes","","no"),
(9,"Grace","cashier|drive_thru","07:00","17:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(10,"Sofia","drive_thru","07:00","15:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"no","","no"),
(11,"Liam","drive_thru","15:00","23:00",8,"Mon|Tue|Wed|Thu|Fri|Sat|Sun",40,0,38,"yes","","no"),
(12,"Jessica","drive_thru|cashier","13:00","23:00",8,LATE_WEEK,40,0,38,"no","","no"),
(13,"Emily","cashier|drive_thru","16:00","23:00",6,"Mon|Tue|Wed|Thu|Fri|Sat",24,0,18,"yes","","no"),
(14,"Leo","cook|cashier","16:00","23:00",6,"Mon|Tue|Wed|Thu|Fri|Sun",24,0,18,"yes","","no"),
(15,"Zoe","drive_thru|cook","16:00","23:00",6,"Mon|Tue|Wed|Thu|Fri|Sat",24,0,18,"yes","","no"),
(16,"Alex","cashier|drive_thru","16:00","23:00",6,"Mon|Tue|Wed|Thu|Fri|Sun",24,0,18,"yes","","no"),
(17,"Sam","cook|drive_thru","16:00","23:00",6,"Tue|Thu|Fri|Sat|Sun",24,0,18,"yes","","no"),
(18,"Ruby","cook","07:00","23:00",8,"Sat|Sun",16,0,14,"no","","no"),
(19,"Taylor","cashier","07:00","23:00",8,"Sat|Sun",16,0,14,"no","","no"),
(20,"Jordan","drive_thru","07:00","23:00",8,"Sat|Sun",16,0,14,"no","","no"),
]

# Students have class until 16:00 on weekdays. Later Sat/Sun availability
# is kept if a student is on that day's allowed-day list.
STUDENTS = set(range(13, 18))
DAYS = ("Mon","Tue","Wed","Thu","Fri","Sat","Sun")
ROLE_TIMES = [
    ("07:00", "11:00", {"cook":1, "cashier":1, "drive_thru":1}),
    ("11:00", "15:00", {"cook":2, "cashier":2, "drive_thru":1}),
    ("15:00", "19:00", {"cook":1, "cashier":1, "drive_thru":1}),
    ("17:00", "21:00", {"cook":1, "drive_thru":1}), # extra dinner coverage
    ("19:00", "23:00", {"cook":1, "cashier":1, "drive_thru":1}),
]

def generate(dest, people=20):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    rows = list(BASE)
    if people == 50:
        # Extra part-time workers with staggered hours and a mix of trained roles.
        first_names = ["Avery","Morgan","Chris","Riley","Cameron","Drew","Casey","Harper","Quinn","Jamie",
                       "Skyler","Parker","Reese","Finley","Robin","Dana","Blake","Jules","Kendall","Rowan",
                       "Jesse","Frankie","Sidney","Devon","Remy","Sasha","Charlie","Ellis","Nico","Arden"]
        roles = ["cook","cashier","drive_thru","cook|cashier","cashier|drive_thru","cook|drive_thru"]
        for i, name in enumerate(first_names, 21):
            start,end = (("07:00","15:00") if i%3==0 else (("11:00","19:00") if i%3==1 else ("15:00","23:00")))
            days = "Mon|Tue|Wed|Thu|Fri|Sat|Sun" if i%5 else "Fri|Sat|Sun"
            rows.append((i,name,roles[(i-21)%len(roles)],start,end,8,days,30,0,24,
                         "yes" if i%4==0 else "no","","no"))
    elif people != 20:
        raise ValueError("This fixture generator supports 20 or 50 employees")
    with (dest/"employees.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(FIELDS); w.writerows(rows)
    with (dest/"staffing_needs.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["day","role","start","end","count"])
        for day in DAYS:
            for start, end, needs in ROLE_TIMES:
                for role, count in needs.items():
                    w.writerow([day,role,start,end,count])
    with (dest/"availability.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["employee_id","day","start","end"])
        for row in rows:
            if row[0] not in STUDENTS: continue
            for day in DAYS:
                if day not in row[6].split("|"): continue
                start = "17:00" if day in DAYS[:5] else "11:00"
                w.writerow([row[0],day,start,"23:00"])

if __name__ == "__main__":
    generate(ROOT/"data/restaurant20", 20)
    generate(ROOT/"data/restaurant50", 50)
    print("Wrote synthetic 20- and 50-employee restaurant input files.")
