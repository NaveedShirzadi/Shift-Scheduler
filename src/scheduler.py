# The weekly scheduler builds on Sprint 1's blocks and backtracking.
# We use employee roles and availability to fill shifts, then cover meal breaks.
# Instead of stopping at one valid schedule, we keep the top three scores.
from __future__ import annotations
import time
from collections import defaultdict
from .employee import DAYS, format_time
from .data import Slot
from .scoring import ScoringConfig, Score, score_schedule, safe_partial_lower_bound, get_employee_shifts


class Break:
    def __init__(self, employee_id, day, tick):
        self.employee_id = employee_id
        self.day = day
        self.tick = tick


class Schedule:
    def __init__(self, base_assignments, base_cells, cells, breaks, score, signature):
        self.base_assignments = base_assignments
        self.base_cells = base_cells
        self.cells = cells
        self.breaks = breaks
        self.score = score
        self.signature = signature


class SearchStats:
    def __init__(self):
        self.visited_nodes = 0
        self.completed_candidates = 0
        self.valid_schedules = 0
        self.invalid_schedules = 0
        self.pruned_branches = 0
        self.rejected_assignments = 0
        self.elapsed_seconds = 0.0
        self.exhaustive = True


class SearchResult:
    def __init__(self, schedules, stats, issue=None, distinct_scores=True):
        self.schedules = schedules
        self.stats = stats
        self.issue = issue
        self.distinct_scores = distinct_scores


def as_cells(assignments: dict[str, int], slots: list[Slot]):
    return {(slot.id, tick): assignments[slot.id]
            for slot in slots if slot.id in assignments
            for tick in range(slot.start, slot.end)}


def _working(cells, slots_by_id):
    work = defaultdict(set)
    for (slot_id, tick), emp in cells.items():
        work[(emp, slots_by_id[slot_id].day)].add(tick)
    return work


def _meal_count(span_hours):
    if span_hours > 10:
        return 2
    if span_hours > 5:
        return 1
    return 0


def validate_schedule(cells, slots, employees, breaks=()):
    """Independent validity check for a complete schedule. Returns issues."""
    problems = []
    by_id = {e.id: e for e in employees}
    slot_by_id = {s.id: s for s in slots}
    occupation = {}
    for slot in slots:
        for tick in range(slot.start, slot.end):
            key = (slot.id, tick)
            if key not in cells:
                problems.append(f"Uncovered: {slot.day} {slot.role} {format_time(tick)}")
                continue
            ident = cells[key]
            emp = by_id.get(ident)
            if emp is None:
                problems.append(f"Unknown employee {ident} assigned")
                continue
            if slot.role not in emp.roles or not emp.available_on(slot.day, tick, tick + 1):
                problems.append(f"Unqualified or unavailable: {emp.name} {slot.day} {slot.role} {format_time(tick)}")
            k = (ident, slot.day, tick)
            if k in occupation:
                problems.append(f"Overlapping assignments: {emp.name} on {slot.day} {format_time(tick)}")
            occupation[k] = slot.id
    extra = set(cells) - {(s.id, t) for s in slots for t in range(s.start, s.end)}
    if extra:
        problems.append(f"Unexpected assignment cells: {len(extra)}")
    work = _working(cells, slot_by_id)
    for emp in employees:
        weekly = 0.0
        for day in DAYS:
            daily = len(work.get((emp.id, day), set())) / 2
            weekly += daily
            if daily > emp.max_hours + 1e-9:
                problems.append(f"{emp.name} exceeds daily max on {day}")
        if emp.hours_already_worked + weekly > emp.max_weekly_hours + 1e-9:
            problems.append(f"{emp.name} exceeds weekly max hours")
    break_set = {(br.employee_id, br.day, br.tick) for br in breaks}
    if len(break_set) != len(breaks):
        problems.append("Duplicate breaks")
    for br in breaks:
        if (br.employee_id, br.day, br.tick) in occupation:
            problems.append("Employee assigned during a meal break")
    for (ident, day), spans in get_employee_shifts(cells, slot_by_id, breaks).items():
        emp = by_id[ident]
        for start, end in spans:
            count = _meal_count((end - start) / 2)
            if count == 1 and emp.waive_meal and (end - start) <= 12:
                continue
            available = sorted(br.tick for br in breaks if br.employee_id == ident
                               and br.day == day and start <= br.tick < end)
            if len(available) < count:
                problems.append(f"Missing meal break: {emp.name} {day} {format_time(start)}-{format_time(end)}")
                continue
            if count >= 1 and not (start + 6 <= available[0] <= start + 9):
                problems.append(f"Late or early first break: {emp.name} {day}")
            if count >= 2 and not (start + 16 <= available[1] <= start + 19):
                problems.append(f"Late or early second break: {emp.name} {day}")
    return problems


def insert_covered_breaks(base_cells, slots, employees, max_attempts=60, callout=None):
    """Convert assigned work into break-aware 30-minute coverage.

    Search for relief employees while keeping coverage exact. Returns None if
    the current base assignment cannot be made break-safe. Does not waive a
    meal unless that employee explicitly opted in for a <=6 hour shift.
    """
    by_id = {e.id: e for e in employees}
    by_slot = {s.id: s for s in slots}
    attempts = 0

    def recurse(cells, breaks):
        nonlocal attempts
        attempts += 1
        if attempts > max_attempts:
            return None
        shifts = get_employee_shifts(cells, by_slot, breaks)
        current_breaks = {(b.employee_id, b.day, b.tick) for b in breaks}
        needed = None
        for (ident, day), spans in sorted(shifts.items(), key=lambda kv: (DAYS.index(kv[0][1]), kv[0][0])):
            emp = by_id[ident]
            for start, end in spans:
                count = _meal_count((end - start) / 2)
                if count == 1 and emp.waive_meal and end - start <= 12:
                    continue
                got = sorted(b.tick for b in breaks if b.employee_id == ident and b.day == day
                             and start <= b.tick < end)
                if len(got) < count:
                    n = len(got)
                    # First break around 3-5 hours; second around 8-10.
                    first = start + (6 if n == 0 else 16)
                    last = start + (9 if n == 0 else 19)
                    needed = (ident, day, first, last)
                    break
            if needed is not None:
                break
        if needed is None:
            return (cells, tuple(breaks)) if not validate_schedule(cells, slots, employees, breaks) else None
        ident, day, first, last = needed
        work = _working(cells, by_slot)
        for tick in range(first, last + 1):
            if (ident, day, tick) in current_breaks:
                continue
            matching = [(slot_id, t) for (slot_id, t), e in cells.items()
                        if e == ident and t == tick and by_slot[slot_id].day == day]
            if len(matching) != 1:
                continue
            target = matching[0]
            role = by_slot[target[0]].role
            busy_ids = {e for (slot_id, t), e in cells.items()
                        if t == tick and by_slot[slot_id].day == day}
            options = []
            for replacement in employees:
                # A worker who called out cannot be used as a meal-break reliever either.
                if callout is not None:
                    absent_id, absent_day, absent_start, absent_end = callout
                    if (replacement.id == absent_id and day == absent_day and
                            absent_start <= tick < absent_end):
                        continue
                if (replacement.id == ident or replacement.id in busy_ids or
                        role not in replacement.roles or not replacement.available_on(day, tick, tick + 1)):
                    continue
                daily = len(work.get((replacement.id, day), set())) / 2 + .5
                weekly = (sum(len(tks) for (e, _), tks in work.items() if e == replacement.id) / 2
                          + replacement.hours_already_worked + .5)
                if daily > replacement.max_hours or weekly > replacement.max_weekly_hours:
                    continue
                adj = (tick - 1 in work.get((replacement.id, day), set())
                       or tick + 1 in work.get((replacement.id, day), set()))
                options.append((not adj, replacement.role_count(), replacement.id))
            for _, _, relief in sorted(options):
                candidate = cells.copy()
                candidate[target] = relief
                found = recurse(candidate, breaks + [Break(ident, day, tick)])
                if found is not None:
                    return found
        return None

    return recurse(dict(base_cells), [])


def finalize_assignments(assignments, slots, employees, config=None):
    base = as_cells(assignments, slots)
    covered = insert_covered_breaks(base, slots, employees)
    if covered is None:
        return None
    cells, breaks = covered
    score = score_schedule(cells, {s.id: s for s in slots}, employees, breaks, config)
    # Ignore interchangeable slot labels when two identical count slots exist.
    # The manager should not see identical role/time/employee coverage twice.
    by_slot = {slot.id: slot for slot in slots}
    signature = tuple(sorted((by_slot[sid].day, by_slot[sid].role, tick, ident)
                             for (sid, tick), ident in cells.items()))
    return Schedule(dict(assignments), base, cells, breaks, score, signature)


class WeeklyScheduler:
    def __init__(self, employees, slots, config=None, *, top_k=3, pruning=True, max_nodes=15000,
                 distinct_scores=True, search_seed=0):
        self.employees = list(employees)
        self.slots = list(slots)
        self.by_slot = {s.id: s for s in slots}
        self.cfg = config or ScoringConfig()
        self.top_k = top_k
        self.pruning = pruning
        self.distinct_scores = distinct_scores
        self.max_nodes = max_nodes
        self.search_seed = search_seed
        self.stats = SearchStats()
        self.top = []
        self.seen = set()
        self.issue = None
        self.candidates = {slot.id: [e.id for e in self.employees if
                           slot.role in e.roles and e.available_on(slot.day, slot.start, slot.end)]
                           for slot in self.slots}
        # Branch on constrained slots first. Ties use the original time order.
        self.order = sorted(self.slots, key=lambda slot: (len(self.candidates[slot.id]),
                            DAYS.index(slot.day), slot.start, slot.end, slot.id))

    def _fits(self, slot, emp_id, assignments):
        e = next(e for e in self.employees if e.id == emp_id)
        # A candidate cannot work overlapping coverage roles at the same time.
        assigned = [s for s in self.order if s.id in assignments and assignments[s.id] == emp_id]
        for s in assigned:
            if s.day == slot.day and s.start < slot.end and slot.start < s.end:
                return False
        daily = sum(s.hours for s in assigned if s.day == slot.day) + slot.hours
        weekly = sum(s.hours for s in assigned) + slot.hours + e.hours_already_worked
        # An unpaid 30-minute meal may eventually reduce allocated hours.
        days = {s.day for s in assigned} | {slot.day}
        relief_allowance = 0.5 if e.max_hours <= 8 else 1.0
        if daily > e.max_hours + relief_allowance + 1e-9 or weekly > e.max_weekly_hours + relief_allowance * len(days) + 1e-9:
            return False
        return True

    def _ordered_candidates(self, slot, assignments):
        # Similar to getEligible() in Sprint 1: list workers who can fill this shift.
        counts = defaultdict(float)
        for s in self.order:
            if s.id in assignments:
                counts[assignments[s.id]] += s.hours
        ids = self.candidates[slot.id]
        by_id = {e.id: e for e in self.employees}
        # Avoid creating unnecessary >5-hour spans requiring a relief worker;
        # otherwise favor continuity and the original fewest-qualified-roles rule.
        def sortkey(ident):
            e = by_id[ident]
            adjacent = any(s.id in assignments and assignments[s.id] == ident
                           and s.day == slot.day and (s.end == slot.start or slot.end == s.start)
                           for s in self.order)
            day_hours = sum(s.hours for s in self.order if s.id in assignments
                            and assignments[s.id] == ident and s.day == slot.day)
            creates_long_span = adjacent and day_hours + slot.hours > 5
            if self.search_seed:
                # Try a different order of equally plausible employees. The
                # scheduling rules are NOT relaxed; every result is validated.
                rotated = (ident * 11 + self.search_seed * 7 + DAYS.index(slot.day) * 5) % 23
                return (creates_long_span, not adjacent, slot.day in e.avoid_days,
                        e.avoid_mornings and slot.start < 24,
                        e.hours_already_worked + counts[ident] >= self.cfg.overtime_threshold,
                        rotated, e.role_count(), e.id)
            return (creates_long_span, not adjacent, slot.day in e.avoid_days,
                    e.avoid_mornings and slot.start < 24,
                    e.hours_already_worked + counts[ident] >= self.cfg.overtime_threshold,
                    e.role_count(), e.id)
        return sorted(ids, key=sortkey)

    def _add(self, schedule):
        """Keep the top k distinct penalty LEVELS (not artificially altered scores).

        Genuine ties are valid but indistinguishable by the stated scoring
        formula. For a managerial comparison, retain one representative from
        each distinct score. We never add a fake tie-breaking penalty.
        """
        if schedule.signature in self.seen:
            return
        self.seen.add(schedule.signature)
        if self.distinct_scores and any(existing.score.total == schedule.score.total
                                        for existing in self.top):
            return
        self.top.append(schedule)
        self.top.sort(key=lambda s: (s.score.total, s.signature))
        del self.top[self.top_k:]

    def _dfs(self, pos, assignments):
        # Same assign -> try next -> undo pattern as solve() in Sprint 1.
        self.stats.visited_nodes += 1
        if self.stats.visited_nodes > self.max_nodes:
            self.stats.exhaustive = False
            return
        if pos == len(self.order):
            self.stats.completed_candidates += 1
            sched = finalize_assignments(assignments, self.slots, self.employees, self.cfg)
            if sched is None:
                self.stats.invalid_schedules += 1
            else:
                self.stats.valid_schedules += 1
                self._add(sched)
            return
        slot = self.order[pos]
        for ident in self._ordered_candidates(slot, assignments):
            if not self._fits(slot, ident, assignments):
                self.stats.rejected_assignments += 1
                continue
            assignments[slot.id] = ident
            if self.pruning and len(self.top) >= self.top_k:
                bound = safe_partial_lower_bound(as_cells(assignments, self.slots),
                                                 self.by_slot, self.employees, self.cfg)
                if bound > self.top[-1].score.total + 1e-8:
                    self.stats.pruned_branches += 1
                    del assignments[slot.id]
                    continue
            self._dfs(pos + 1, assignments)
            del assignments[slot.id]
            if not self.stats.exhaustive:
                return

    def search(self):
        start = time.perf_counter()
        for s in self.slots:
            if not self.candidates[s.id]:
                self.issue = (f"Uncovered: {s.day} {s.role} "
                              f"{format_time(s.start)}-{format_time(s.end)}: no eligible employee")
                self.stats.elapsed_seconds = time.perf_counter() - start
                return SearchResult([], self.stats, self.issue, self.distinct_scores)
        if not self.slots:
            return SearchResult([], self.stats, "No required shifts", self.distinct_scores)
        self._dfs(0, {})
        self.stats.elapsed_seconds = time.perf_counter() - start
        if not self.top:
            self.issue = ("No complete valid schedule was found within the search limit"
                          if not self.stats.exhaustive else "No valid schedule meets all constraints and covered breaks")
        return SearchResult(self.top, self.stats, self.issue, self.distinct_scores)
