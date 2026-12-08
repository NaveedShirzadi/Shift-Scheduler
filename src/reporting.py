"""Naveed's manager-readable output and JSON exports."""
from __future__ import annotations
import json
from collections import defaultdict
from .employee import DAYS, format_time
from .scoring import get_employee_shifts


def display_schedule(schedule, slots, employees, *, detail=True):
    by_emp = {e.id: e for e in employees}
    by_slot = {s.id: s for s in slots}
    score = schedule.score
    lines = [f"Penalty score {score.total:.2f} (lower is better)",
             f"  Overtime: {score.overtime_hours:g} h -> {score.overtime_points:.2f} points",
             f"  Short shifts (<3h): {score.short_shifts} -> {score.short_points:.2f} points",
             f"  Mean desired-hours gap: {score.desired_hours_gap:g} h -> {score.desired_points:.2f} points",
             f"  Preference violations: {score.preference_violations} -> {score.preference_points:.2f} points"]
    if not detail:
        return "\n".join(lines)
    shifts = get_employee_shifts(schedule.cells, by_slot, schedule.breaks)
    for day in DAYS:
        items = []
        for (ident, shift_day), spans in shifts.items():
            if shift_day != day:
                continue
            for a, b in spans:
                # Collect role assignments across the span; some employees change role.
                roles = sorted({by_slot[slot_id].role for (slot_id, t), who in schedule.cells.items()
                                if who == ident and by_slot[slot_id].day == day and a <= t < b})
                breaks = [f"{format_time(br.tick)}-{format_time(br.tick+1)}"
                          for br in schedule.breaks if br.employee_id == ident and br.day == day and a <= br.tick < b]
                item = (a, f"{by_emp[ident].name} ({'/'.join(roles)}) "
                           f"{format_time(a)}-{format_time(b)}"
                           + (f" [meal {', '.join(breaks)}]" if breaks else ""))
                items.append(item)
        lines.append(f"  {day}:")
        if items:
            lines.extend("    " + line for _, line in sorted(items))
        else:
            lines.append("    (no shifts)")
    return "\n".join(lines)


def display_result(result, slots, employees, *, detail=False):
    lines = [f"Search: {'EXHAUSTIVE SHIFT CHOICES (verify break alternatives separately)' if result.stats.exhaustive else 'LIMITED / BEST FOUND'}",
             f"Visited nodes: {result.stats.visited_nodes}",
             f"Completed candidate schedules: {result.stats.completed_candidates}",
             f"Valid completed schedules: {result.stats.valid_schedules}",
             f"Pruned branches: {result.stats.pruned_branches}",
             f"Elapsed seconds: {result.stats.elapsed_seconds:.5f}"]
    if result.issue:
        lines.append("Info: " + result.issue)
    if getattr(result, "selection_note", None):
        lines.append("Selection: " + result.selection_note)
        # Real differences, not a visual label invented for the presentation.
        from .alternatives import different_blocks
        for i, first in enumerate(result.schedules):
            for j in range(i + 1, len(result.schedules)):
                changed = different_blocks(first, result.schedules[j])
                lines.append(f"  Difference # {i+1} vs # {j+1}: "
                             f"{changed} of {len(first.cells)} half-hour coverage assignments change")
    lines.append("Ranking: " + ("one representative per distinct score (manager view)"
                                if result.distinct_scores else "strict best schedules (ties allowed)"))
    if result.distinct_scores and len(result.schedules) < 3:
        lines.append(f"Only {len(result.schedules)} distinct penalty scores found. "
                     "Ties are never altered to manufacture differences.")
    for i, sched in enumerate(result.schedules, 1):
        lines.append("\n" + f"OPTION #{i}" + (" - RECOMMENDED" if i == 1 else ""))
        lines.append(display_schedule(sched, slots, employees, detail=detail))
    return "\n".join(lines)


def save_json(path, result, slots, employees):
    slot_by_id = {s.id: s for s in slots}
    emp_by_id = {e.id: e.name for e in employees}
    data = {"exhaustive": result.stats.exhaustive,
            "search": vars(result.stats), "issue": result.issue, "schedules": []}
    for i, sched in enumerate(result.schedules, 1):
        coverage = [{"day": slot_by_id[sid].day, "role": slot_by_id[sid].role,
                     "start": format_time(t), "end": format_time(t + 1),
                     "employee_id": ident, "employee_name": emp_by_id[ident]}
                    for (sid, t), ident in sorted(sched.cells.items(),
                        key=lambda item: (DAYS.index(slot_by_id[item[0][0]].day), item[0][1], item[0][0]))]
        data["schedules"].append({"rank": i, "score": sched.score.to_dict(),
                                  "coverage": coverage,
                                  "breaks": [{"employee": emp_by_id[b.employee_id],
                                              "day": b.day, "start": format_time(b.tick)}
                                             for b in sched.breaks]})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def explain_replacements(before, after, slots, employees, day):
    """Show the actual changed half-hour coverage, grouped into time ranges."""
    by_slot = {s.id: s for s in slots}
    by_emp = {e.id: e.name for e in employees}
    changes = []
    for (slot_id, tick), old_id in sorted(before.base_cells.items(),
                                           key=lambda pair: (pair[0][0], pair[0][1])):
        new_id = after.base_cells.get((slot_id, tick))
        if (by_slot[slot_id].day == day and new_id is not None and old_id != new_id):
            changes.append((slot_id, tick, old_id, new_id))
    lines = ["Coverage changes on " + day + ":"]
    runs = []
    for slot_id, tick, old_id, new_id in changes:
        if runs and runs[-1][0] == slot_id and runs[-1][2:4] == [old_id, new_id] and runs[-1][1] == tick:
            runs[-1][1] = tick + 1
        else:
            runs.append([slot_id, tick + 1, old_id, new_id, tick])
    for slot_id, end, old_id, new_id, start in runs:
        slot = by_slot[slot_id]
        lines.append(f"  {slot.role} {format_time(start)}-{format_time(end)}: "
                     f"{by_emp[old_id]} -> {by_emp[new_id]}")
    if not runs:
        lines.append("  No coverage assignments changed")
    return "\n".join(lines)
