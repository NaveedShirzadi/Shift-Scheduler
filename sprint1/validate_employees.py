import csv
from pathlib import Path
from datetime import datetime

file_path = Path(__file__).parent / "employee_list.csv"

seen_ids = set()
errors = []

with open(file_path, "r", newline="") as csv_file:
    csv_reader = csv.DictReader(csv_file)

    for line in csv_reader:
        name = (line.get("name") or "").strip()
        raw_id = (line.get("id") or "").strip()

        # Check missing or invalid IDs
        try:
            employee_id = int(raw_id)
            if employee_id <= 0:
                raise ValueError
        except ValueError:
            errors.append(f"{name}: Missing or invalid ID")
            employee_id = None

        # Check duplicate IDs
        if employee_id is not None:
            if employee_id in seen_ids:
                errors.append(f"{name}: Duplicate ID")
            seen_ids.add(employee_id)

        # Check missing names
        if not name:
            errors.append(f"Employee {raw_id}: Missing name")

        # Check missing roles
        roles = (line.get("roles") or "").strip()
        if not roles or not any(role.strip() for role in roles.split("|")):
            errors.append(f"{name}: Missing roles")

        # Check maximum hours
        try:
            max_hours = float(line.get("max_hours") or "")
            if max_hours <= 0:
                raise ValueError
        except ValueError:
            errors.append(f"{name}: Invalid maximum hours")

        # Check availability times
        try:
            start = datetime.strptime(
                line.get("available_start") or "", "%H:%M"
            )
            end = datetime.strptime(
                line.get("available_end") or "", "%H:%M"
            )

            if end <= start:
                errors.append(f"{name}: Invalid availability range")

            if start.minute not in (0, 30) or end.minute not in (0, 30):
                errors.append(f"{name}: Times must use 30-minute intervals")

        except ValueError:
            errors.append(f"{name}: Missing or invalid availability")

if errors:
    print("Validation failed:")
    for error in errors:
        print("-", error)
else:
    print("Validation passed!")
    print(f"All {len(seen_ids)} employees have valid data.")