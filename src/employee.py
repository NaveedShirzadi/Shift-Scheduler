import csv

# Same days and Employee methods we used in Sprint 1.
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def parse_time(time_string):
    # The scheduler uses 30-minute blocks. 10:30 becomes block number 21.
    if not isinstance(time_string, str) or len(time_string.strip()) != 5 or time_string[2] != ":":
        raise ValueError(f"Invalid time: {time_string!r}. Use HH:MM")

    hours, minutes = time_string.split(":")
    if not hours.isdigit() or not minutes.isdigit():
        raise ValueError(f"Invalid time: {time_string!r}")

    hours, minutes = int(hours), int(minutes)
    if hours < 0 or hours > 24 or minutes not in (0, 30) or (hours == 24 and minutes != 0):
        raise ValueError(f"Time must use half-hour (30-minute) intervals: {time_string!r}")

    return hours * 2 + minutes // 30


def format_time(block_number):
    hour = block_number // 2
    minute = "30" if block_number % 2 else "00"
    return f"{hour:02d}:{minute}"


def convert_time(time_string):
    # The original Employee Class used times as decimal hours.
    return parse_time(time_string) / 2


class Employee:
    def __init__(self, id, name, roles, open, close, max_hours,
                 max_weekly_hours=48, hours_already_worked=0,
                 desired_weekly_hours=None, avoid_mornings=False,
                 avoid_days=None, waive_meal=False, weekly_windows=None):
        # Sprint 1 employee information
        self.id = id
        self.name = name
        self.roles = list(roles)
        self.open = open
        self.close = close
        self.max_hours = max_hours
        self.blocks = []
        self.breaks = []
        self.waived = []

        # Added in Sprint 2 to schedule an entire week and calculate scores
        self.max_weekly_hours = max_weekly_hours
        self.hours_already_worked = hours_already_worked
        self.desired_weekly_hours = desired_weekly_hours
        self.avoid_mornings = avoid_mornings
        self.avoid_days = frozenset(avoid_days or [])
        self.waive_meal = waive_meal

        if weekly_windows is None:
            self.weekly_windows = {
                day: [(round(open * 2), round(close * 2))] for day in DAYS
            }
        else:
            self.weekly_windows = weekly_windows

    # These are the same helper methods we used in Sprint 1.
    def can_work_role(self, role):
        return role in self.roles

    def is_available(self, start, end, day=None):
        if day is None:
            return self.open <= start and end <= self.close
        return self.available_on(day, round(start * 2), round(end * 2))

    def can_work_hours(self, hours):
        return 0 <= hours <= self.max_hours

    def can_add_block(self, size):
        return self.get_working_hours() + size <= self.max_hours

    def get_working_hours(self):
        return sum(block.close - block.open for block in self.blocks)

    def role_count(self):
        return len(self.roles)

    def available_on(self, day, start, end):
        # All of a shift must fit into one of this employee's available windows.
        for window_start, window_end in self.weekly_windows.get(day, []):
            if window_start <= start and end <= window_end:
                return True
        return False


def load_employees(filename):
    # Keep the old function name. Sprint 2 also validates extra CSV columns.
    from .data import read_employees
    return read_employees(filename)
