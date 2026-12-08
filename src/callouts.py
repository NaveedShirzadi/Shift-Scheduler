# CORE 2: When someone calls out, find a replacement for the uncovered blocks.
# Keep the other shifts the same when possible so the schedule does not change too much.
from __future__ import annotations
from collections import defaultdict
from .employee import format_time
from .scheduler import Schedule, insert_covered_breaks, validate_schedule
from .scoring import score_schedule


class CalloutResult:
    def __init__(self, schedule, affected_blocks, examined, exhaustive,
                 issue=None, replaced_employee=None):
        self.schedule = schedule
        self.affected_blocks = affected_blocks
        self.examined = examined
        self.exhaustive = exhaustive
        self.issue = issue
        self.replaced_employee = replaced_employee


def repair_callout(original, slots, employees, *, employee_id, day, start, end=48,
                   config=None, max_nodes=20000):
    """Remove called-out person's work in [start,end) and search minimal repairs.

    `start` and `end` are 30-minute ticks, and correspond to time of absence,
    not necessarily the start of the worker's original shift.
    """
    by_slot = {s.id: s for s in slots}
    by_emp = {e.id: e for e in employees}
    if employee_id not in by_emp:
        return CalloutResult(None, 0, 0, True, f"Unknown employee {employee_id}")
    if not 0 <= start < end <= 48:
        return CalloutResult(None, 0, 0, True, "Invalid callout time range")
    affected = sorted([key for key, ident in original.base_cells.items()
                       if ident == employee_id and by_slot[key[0]].day == day
                       and start <= key[1] < end], key=lambda k: (k[1], k[0]))
    if not affected:
        return CalloutResult(None, 0, 0, True,
                             "Employee has no assigned shift during this call-out period")
    immutable = {key: ident for key, ident in original.base_cells.items() if key not in affected}
    if any(ident == employee_id and by_slot[key[0]].day == day and start <= key[1] < end
           for key, ident in immutable.items()):
        raise AssertionError("Call-out filtering failed")
    best = None
    best_key = None
    seen = set()
    examined = 0
    exhaustive = True

    def worker_ok(key, ident, cells):
        s = by_slot[key[0]]
        e = by_emp[ident]
        if ident == employee_id or s.role not in e.roles or not e.available_on(day, key[1], key[1]+1):
            return False
        work = defaultdict(set)
        for (sid, tick), assigned in cells.items():
            work[(assigned, by_slot[sid].day)].add(tick)
        if key[1] in work.get((ident, day), set()):
            return False
        proposed_day = (len(work.get((ident, day), set())) + 1) / 2
        proposed_week = sum(len(v) for (who, _), v in work.items() if who == ident) / 2 + .5
        active_days = sum(bool(v) for (who, _), v in work.items() if who == ident)
        allowance = .5 if e.max_hours <= 8 else 1.0
        return (proposed_day <= e.max_hours + allowance + 1e-9 and
                e.hours_already_worked + proposed_week <= e.max_weekly_hours + allowance * max(1, active_days) + 1e-9)

    def dfs(pos, cells, substitutions):
        nonlocal best, best_key, examined, exhaustive
        examined += 1
        if examined > max_nodes:
            exhaustive = False
            return
        if pos == len(affected):
            signature = tuple(sorted((by_slot[sid].day, by_slot[sid].role, tick, ident)
                                     for (sid, tick), ident in cells.items()))
            if signature in seen:
                return
            seen.add(signature)
            made = insert_covered_breaks(cells, slots, employees, callout=(employee_id, day, start, end))
            if made is None:
                return
            filled, breaks = made
            # The call-out applies to all work, including covered break assignments.
            if any(ident == employee_id and by_slot[key[0]].day == day and
                   start <= key[1] < end for key, ident in filled.items()):
                return
            if validate_schedule(filled, slots, employees, breaks):
                return
            score = score_schedule(filled, by_slot, employees, breaks, config)
            used = len(set(substitutions))
            # Penalize each interruption in one person's contiguous coverage.
            new_runs = sum(1 for i, ident in enumerate(substitutions)
                           if i == 0 or ident != substitutions[i-1]
                           or affected[i][1] != affected[i-1][1] + 1
                           or affected[i][0] != affected[i-1][0])
            rank = (used, new_runs, score.total, signature)
            if best_key is None or rank < best_key:
                best_key = rank
                best = Schedule({}, dict(cells), filled, breaks, score,
                                tuple(sorted((by_slot[sid].day, by_slot[sid].role, t, who)
                                             for (sid, t), who in filled.items())))
            return
        key = affected[pos]
        role = by_slot[key[0]].role
        ordered = sorted((e.id for e in employees if e.id != employee_id and role in e.roles),
                         key=lambda ident: (ident != substitutions[-1] if substitutions else True,
                                            ident not in substitutions, by_emp[ident].role_count(), ident))
        for ident in ordered:
            if not worker_ok(key, ident, cells):
                continue
            cells[key] = ident
            substitutions.append(ident)
            dfs(pos+1, cells, substitutions)
            substitutions.pop()
            del cells[key]
            if not exhaustive:
                return

    dfs(0, dict(immutable), [])
    if best is None:
        # State a concrete missing coverage interval, not an invented replacement.
        first_slot, tick = affected[0]
        s = by_slot[first_slot]
        qualified = [e for e in employees if e.id != employee_id and s.role in e.roles]
        available = [e for e in qualified if e.available_on(day, tick, tick+1)]
        busy = {who for (sid, t), who in immutable.items()
                if by_slot[sid].day == day and t == tick}
        free = [e for e in available if e.id not in busy]
        if not qualified:
            reason = "no other employee has the required role"
        elif not available:
            reason = "other qualified employees are unavailable at that time"
        elif not free:
            reason = "all qualified available employees are already working at that time"
        else:
            reason = "no combination satisfies coverage, maximum hours and break rules"
        msg = (f"No valid call-out repair for {day} {s.role} "
               f"{format_time(tick)}-{format_time(tick+1)}: {reason}"
               + (" (search limit reached)" if not exhaustive else ""))
        return CalloutResult(None, len(affected), examined, exhaustive, msg, employee_id)
    return CalloutResult(best, len(affected), examined, exhaustive,
                         None if exhaustive else "Best repair found before search limit (not proven optimal)",
                         employee_id)
