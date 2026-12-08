# Read and validate the employee and staffing CSV files.
from __future__ import annotations
import csv
from pathlib import Path
from .employee import Employee, DAYS, parse_time


class InputError(ValueError):
    pass


class Slot:
    # One required employee on a role, for a particular time of day.
    def __init__(self, id, day, role, start, end):
        self.id = id
        self.day = day
        self.role = role
        self.start = start
        self.end = end

    @property
    def hours(self):
        return (self.end - self.start) / 2


def _rows(path, required):
    path = Path(path)
    if not path.exists():
        raise InputError(f"Missing CSV file: {path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        missing = set(required) - set(fields)
        if missing:
            raise InputError(f"{path.name}: missing CSV columns: {', '.join(sorted(missing))}")
        for line_num, row in enumerate(reader, start=2):
            if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
                continue
            if None in row:
                raise InputError(f"{path.name} line {line_num}: too many CSV fields")
            yield line_num, {k: (v or "").strip() for k, v in row.items()}


def _number(raw, *, default=None, positive=False, nonnegative=False, field_name="number"):
    if raw == "" and default is not None:
        return default
    try:
        n = float(raw)
    except (TypeError, ValueError):
        raise InputError(f"invalid {field_name}: {raw!r}") from None
    import math
    if not math.isfinite(n) or (positive and n <= 0) or (nonnegative and n < 0):
        raise InputError(f"invalid {field_name}: {raw!r}")
    return n


def _bool(raw, *, field_name="boolean"):
    if raw.lower() in ("", "false", "no", "0"):
        return False
    if raw.lower() in ("true", "yes", "1"):
        return True
    raise InputError(f"invalid {field_name}: {raw!r}")


def read_employees(filename) -> list[Employee]:
    required = ("id", "name", "roles", "available_start", "available_end", "max_hours")
    seen = set()
    employees = []
    for line, row in _rows(filename, required):
        try:
            emp_id = int(row["id"])
            if emp_id < 1 or emp_id in seen:
                raise InputError("ID must be positive and unique")
            seen.add(emp_id)
            name = row["name"]
            if not name:
                raise InputError("missing name")
            roles = [r.strip() for r in row["roles"].split("|")]
            if not roles or any(not r for r in roles) or len(set(roles)) != len(roles):
                raise InputError("missing or duplicate roles")
            start = parse_time(row["available_start"])
            end = parse_time(row["available_end"])
            if start >= end:
                raise InputError("availability end must be later than start")
            daily = _number(row["max_hours"], positive=True, field_name="max_hours")
            weekly = _number(row.get("max_weekly_hours", ""), default=48.0,
                             positive=True, field_name="max_weekly_hours")
            prior = _number(row.get("hours_already_worked", ""), default=0.0,
                            nonnegative=True, field_name="hours_already_worked")
            if prior > weekly:
                raise InputError("hours_already_worked exceeds max_weekly_hours")
            desired_txt = row.get("desired_weekly_hours", "")
            desired = (None if not desired_txt else _number(desired_txt,
                       nonnegative=True, field_name="desired_weekly_hours"))
            available_days = row.get("days_available", "")
            days = list(DAYS) if not available_days else [d.strip() for d in available_days.split("|")]
            if not days or any(d not in DAYS for d in days) or len(set(days)) != len(days):
                raise InputError("invalid days_available")
            avoid_txt = row.get("avoid_days", "")
            avoid = frozenset() if not avoid_txt else frozenset(d.strip() for d in avoid_txt.split("|"))
            if any(d not in DAYS for d in avoid):
                raise InputError("invalid avoid_days")
            emp = Employee(emp_id, name, roles, start / 2, end / 2, daily,
                           max_weekly_hours=weekly, hours_already_worked=prior,
                           desired_weekly_hours=desired,
                           avoid_mornings=_bool(row.get("avoid_mornings", "")),
                           avoid_days=avoid,
                           waive_meal=_bool(row.get("waive_meal", "")),
                           weekly_windows={day: [(start, end)] for day in days})
            employees.append(emp)
        except (ValueError, TypeError, InputError) as exc:
            raise InputError(f"{Path(filename).name} line {line}: {exc}") from None
    if not employees:
        raise InputError("employee file is empty")
    return employees


def read_availability(filename, employees):
    """Optional override: multiple available windows per employee/day."""
    if filename is None:
        return
    by_id = {emp.id: emp for emp in employees}
    override_ids = set()
    windows = {}
    for line, row in _rows(filename, ("employee_id", "day", "start", "end")):
        try:
            ident = int(row["employee_id"])
            if ident not in by_id:
                raise InputError(f"unknown employee {ident}")
            day = row["day"]
            if day not in DAYS:
                raise InputError(f"invalid day: {day}")
            a, b = parse_time(row["start"]), parse_time(row["end"])
            if a >= b:
                raise InputError("availability end must follow start")
            override_ids.add(ident)
            windows.setdefault((ident, day), []).append((a, b))
        except (ValueError, InputError) as exc:
            raise InputError(f"{Path(filename).name} line {line}: {exc}") from None
    for ident in override_ids:
        by_id[ident].weekly_windows = {}
    for (ident, day), ranges in windows.items():
        by_id[ident].weekly_windows[day] = sorted(ranges)
    for emp in employees:
        for day, ranges in emp.weekly_windows.items():
            for prev, curr in zip(ranges, ranges[1:]):
                if curr[0] < prev[1]:
                    raise InputError(f"overlapping availability windows for {emp.name} on {day}")


def read_staffing(filename) -> list[Slot]:
    result = []
    for line, row in _rows(filename, ("day", "role", "start", "end", "count")):
        try:
            day, role = row["day"], row["role"]
            if day not in DAYS or not role:
                raise InputError("invalid day or role")
            start, end = parse_time(row["start"]), parse_time(row["end"])
            if end <= start:
                raise InputError("end must be later than start")
            count = int(row["count"])
            if not 1 <= count <= 50:
                raise InputError("count must be between 1 and 50")
            for i in range(count):
                result.append(Slot(f"L{line}:{i+1}", day, role, start, end))
        except (ValueError, InputError) as exc:
            raise InputError(f"{Path(filename).name} line {line}: {exc}") from None
    if not result:
        raise InputError("staffing_needs file is empty")
    return sorted(result, key=lambda s: (DAYS.index(s.day), s.start, s.end, s.role, s.id))


def load_inputs(employee_file, staffing_file, availability_file=None):
    employees = read_employees(employee_file)
    read_availability(availability_file, employees)
    slots = read_staffing(staffing_file)
    known = {role for emp in employees for role in emp.roles}
    unknown = {s.role for s in slots} - known
    if unknown:
        raise InputError(f"Staffing roles have no trained employees: {', '.join(sorted(unknown))}")
    return employees, slots
