# Calculate the score for a completed valid schedule.
# The lower the score, the better the schedule.
# Weights are chosen with rank-sum; reference limits are team assumptions.
from __future__ import annotations
from collections import defaultdict
from .employee import DAYS


class ScoringConfig:
    # These settings are stored in scoring_config.json so the team can explain
    # or adjust the scoring rules without rewriting the scheduling algorithm.
    def __init__(self, overtime_weight=0.40, short_weight=0.20,
                 desired_weight=0.10, preferences_weight=0.30,
                 overtime_reference_hours=10.0, short_reference_count=5.0,
                 desired_reference_hours=20.0, preferences_reference_count=5.0,
                 overtime_threshold=40.0, short_shift_below_hours=3.0):
        self.overtime_weight = overtime_weight
        self.short_weight = short_weight
        self.desired_weight = desired_weight
        self.preferences_weight = preferences_weight
        self.overtime_reference_hours = overtime_reference_hours
        self.short_reference_count = short_reference_count
        self.desired_reference_hours = desired_reference_hours
        self.preferences_reference_count = preferences_reference_count
        self.overtime_threshold = overtime_threshold
        self.short_shift_below_hours = short_shift_below_hours

        weights = [overtime_weight, short_weight, desired_weight, preferences_weight]
        if any(w < 0 for w in weights) or abs(sum(weights) - 1.0) > 1e-9:
            raise ValueError("Scoring weights must be nonnegative and sum to 1.0")
        references = [overtime_reference_hours, short_reference_count,
                      desired_reference_hours, preferences_reference_count]
        if any(value <= 0 for value in references):
            raise ValueError("Reference values must be positive")

    @classmethod
    def from_file(cls, filename):
        import json
        with open(filename, encoding="utf-8") as file:
            settings = json.load(file)
        return cls(**settings)


def rank_sum_weights(priority_order):
    """Published rank-sum multi-criteria method; ranks run best to least.

    For 4 criteria, the numerators are 4, 3, 2, 1 (denominator 10).
    This computes default priority weights, not empirical business evidence.
    """
    order = list(priority_order)
    if not order or len(order) != len(set(order)):
        raise ValueError("Priority order must contain unique items")
    n = len(order)
    denominator = n * (n + 1) / 2
    return {name: (n - index) / denominator for index, name in enumerate(order)}


def normalized(raw, reference):
    return min(100.0, 100.0 * raw / reference)


class Score:
    def __init__(self, total, overtime_hours, short_shifts, desired_hours_gap,
                 preference_violations, overtime_points, short_points,
                 desired_points, preference_points):
        self.total = total
        self.overtime_hours = overtime_hours
        self.short_shifts = short_shifts
        self.desired_hours_gap = desired_hours_gap
        self.preference_violations = preference_violations
        self.overtime_points = overtime_points
        self.short_points = short_points
        self.desired_points = desired_points
        self.preference_points = preference_points

    def to_dict(self):
        # This keeps the output simple to print or save as JSON.
        result = {}
        for name, value in vars(self).items():
            if isinstance(value, float):
                value = round(value, 4)
            result[name] = value
        return result


def _working_by_employee(cells, slots):
    """Return assigned half-hour ticks keyed by (employee id, day)."""
    result = defaultdict(set)
    for (slot_id, tick), employee_id in cells.items():
        result[(employee_id, slots[slot_id].day)].add(tick)
    return result


def get_employee_shifts(cells, slots, breaks=()):
    """Compute daily shifts; a 30-minute unpaid break does not split a shift."""
    work = _working_by_employee(cells, slots)
    by_day = defaultdict(set)
    for br in breaks:
        by_day[(br.employee_id, br.day)].add(br.tick)
    output = defaultdict(list)
    for key in set(work) | set(by_day):
        ticks = sorted(work.get(key, set()) | by_day.get(key, set()))
        if not ticks:
            continue
        start = last = ticks[0]
        for tick in ticks[1:]:
            if tick != last + 1:
                output[key].append((start, last + 1))
                start = tick
            last = tick
        output[key].append((start, last + 1))
    return dict(output)


def score_schedule(cells, slots, employees, breaks=(), config=None):
    cfg = config or ScoringConfig()
    workers = _working_by_employee(cells, slots)
    overtime = desired_gap = 0.0
    with_targets = sum(e.desired_weekly_hours is not None for e in employees)
    for emp in employees:
        worked = sum(len(ticks) for (ident, _), ticks in workers.items() if ident == emp.id) / 2
        prior = emp.hours_already_worked
        overtime += max(0, prior + worked - cfg.overtime_threshold) - max(0, prior - cfg.overtime_threshold)
        if emp.desired_weekly_hours is not None:
            desired_gap += abs(prior + worked - emp.desired_weekly_hours)
    # Use mean absolute hours gap so a larger restaurant is not automatically
    # penalized more heavily only because it employs more people.
    desired_gap = desired_gap / with_targets if with_targets else 0.0
    shifts = get_employee_shifts(cells, slots, breaks)
    shorts = sum((end - start) / 2 < cfg.short_shift_below_hours
                 for spans in shifts.values() for start, end in spans)
    violations = 0
    by_id = {e.id: e for e in employees}
    for (ident, day), ticks in workers.items():
        emp = by_id[ident]
        if ticks and day in emp.avoid_days:
            violations += 1
        if any(t < 24 for t in ticks) and emp.avoid_mornings:
            violations += 1
    o = cfg.overtime_weight * normalized(overtime, cfg.overtime_reference_hours)
    s = cfg.short_weight * normalized(shorts, cfg.short_reference_count)
    d = cfg.desired_weight * normalized(desired_gap, cfg.desired_reference_hours)
    p = cfg.preferences_weight * normalized(violations, cfg.preferences_reference_count)
    return Score(round(o + s + d + p, 5), round(overtime, 5), int(shorts),
                 round(desired_gap, 5), int(violations), round(o, 5),
                 round(s, 5), round(d, 5), round(p, 5))


def safe_partial_lower_bound(base_cells, slots, employees, config=None):
    """Optimistic score for a partial schedule; NEVER excludes a potential winner.

    Each employee might gain one 30-minute unpaid meal break on each day.
    An avoid-day or avoid-morning violation is unavoidable if the employee
    already owns >= 2 ticks in the relevant set (one future break cannot
    remove both). Short-shift penalties and below-target desired hours are
    omitted because they can improve as assignments are added.
    """
    cfg = config or ScoringConfig()
    work = _working_by_employee(base_cells, slots)
    overtime_lb = desired_lb = 0.0
    with_targets = sum(e.desired_weekly_hours is not None for e in employees)
    pref_lb = 0
    for emp in employees:
        day_sets = [(d, ticks) for (ident, d), ticks in work.items() if ident == emp.id]
        # A long shift can contain up to two unpaid meals. Employees with
        # <=8 paid daily hours cannot legally have two meals under our
        # 10-hour-span rule, so one is the optimistic maximum for them.
        removable_ticks = 1 if emp.max_hours <= 8 else 2
        paid_lower = sum(max(0, len(ticks) - removable_ticks) / 2 for _, ticks in day_sets)
        prior = emp.hours_already_worked
        overtime_lb += max(0, prior + paid_lower - cfg.overtime_threshold) - max(0, prior - cfg.overtime_threshold)
        if emp.desired_weekly_hours is not None:
            desired_lb += max(0, prior + paid_lower - emp.desired_weekly_hours)
        for day, ticks in day_sets:
            if day in emp.avoid_days and len(ticks) > removable_ticks:
                pref_lb += 1
            if emp.avoid_mornings and sum(t < 24 for t in ticks) > removable_ticks:
                pref_lb += 1
    desired_lb = desired_lb / with_targets if with_targets else 0.0
    return (cfg.overtime_weight * normalized(overtime_lb, cfg.overtime_reference_hours)
            + cfg.desired_weight * normalized(desired_lb, cfg.desired_reference_hours)
            + cfg.preferences_weight * normalized(pref_lb, cfg.preferences_reference_count))
