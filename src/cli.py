"""Command-line options for weekly schedules, call-outs, and comparisons."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
from .data import InputError, load_inputs
from .employee import DAYS, parse_time
from .scoring import ScoringConfig
from .scheduler import WeeklyScheduler
from .callouts import repair_callout
from .reporting import display_result, display_schedule, save_json

ROOT = Path(__file__).resolve().parents[1]


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Restaurant Shift Scheduler - weekly schedules and call-outs")
    p.add_argument("command", choices=("rank", "compare", "callout", "validate"), nargs="?", default="rank")
    p.add_argument("--employees", default=str(ROOT / "data/restaurant20/employees.csv"))
    p.add_argument("--needs", default=str(ROOT / "data/restaurant20/staffing_needs.csv"))
    p.add_argument("--availability", default=None, help="Optional employee/day availability override CSV")
    p.add_argument("--config", default=str(ROOT / "scoring_config.json"))
    p.add_argument("--max-nodes", type=int, default=3000)
    p.add_argument("--repair-nodes", type=int, default=200,
                   help="Search limit for call-out replacement (default 200)")
    p.add_argument("--no-prune", action="store_true")
    p.add_argument("--show-score-ties", action="store_true",
                   help="Return strict top 3 schedules even if their penalties tie. "
                        "Default: top 3 distinct score levels for manager comparison.")
    p.add_argument("--details", action="store_true", help="Print complete employee shifts by day")
    p.add_argument("--diverse-options", action="store_true",
                   help="Show three real, differently staffed ranked options (not strict mathematical top 3)")
    p.add_argument("--diverse-nodes", type=int, default=150,
                   help="Search nodes per diverse-option attempt (default 150)")
    p.add_argument("--diversity-blocks", type=int, default=24,
                   help="Minimum changed 30-minute assignments between diverse options")
    p.add_argument("--output", default=None, help="Write machine-readable JSON results to file")
    p.add_argument("--day", choices=DAYS, help="Call-out day")
    p.add_argument("--employee-id", type=int, help="Call-out employee id")
    p.add_argument("--start", help="Call-out start HH:MM, e.g. 11:00")
    p.add_argument("--end", default="24:00", help="Call-out end HH:MM, default rest of day")
    return p.parse_args(argv)


def run(argv=None):
    args = parse_args(argv)
    try:
        # Use the availability.csv beside an employee file when it exists.
        # Small test files that do not need an override still work unchanged.
        availability_file = args.availability
        if availability_file is None:
            nearby = Path(args.employees).with_name("availability.csv")
            if nearby.exists():
                availability_file = str(nearby)
        employees, slots = load_inputs(args.employees, args.needs, availability_file)
        config = ScoringConfig.from_file(args.config)
        if args.command == "validate":
            print(f"Validated {len(employees)} employees and {len(slots)} coverage shift slots")
            return 0
        if args.command == "compare":
            without = WeeklyScheduler(employees, slots, config, pruning=False, max_nodes=args.max_nodes,
                                      distinct_scores=not args.show_score_ties).search()
            with_pruning = WeeklyScheduler(employees, slots, config, pruning=True, max_nodes=args.max_nodes,
                                           distinct_scores=not args.show_score_ties).search()
            print("WITHOUT PRUNING\n" + display_result(without, slots, employees))
            print("\nWITH BRANCH AND BOUND\n" + display_result(with_pruning, slots, employees))
            a = [(s.score.total, s.signature) for s in without.schedules]
            b = [(s.score.total, s.signature) for s in with_pruning.schedules]
            print("\nSame exact top 3:", a == b)
            if not (without.stats.exhaustive and with_pruning.stats.exhaustive):
                print("NOTE: Search was limited; optimality / equivalence is not proven by this run.")
            return 0 if a == b and without.stats.exhaustive and with_pruning.stats.exhaustive else 3
        if args.diverse_options and args.show_score_ties:
            raise InputError("Choose --diverse-options OR --show-score-ties, not both")
        if args.diverse_options:
            from .alternatives import search_diverse_options
            result = search_diverse_options(employees, slots, config,
                                            max_nodes=args.diverse_nodes,
                                            min_changed_blocks=args.diversity_blocks,
                                            pruning=not args.no_prune)
        else:
            result = WeeklyScheduler(employees, slots, config, pruning=not args.no_prune,
                                     max_nodes=args.max_nodes,
                                     distinct_scores=not args.show_score_ties).search()
        print(display_result(result, slots, employees, detail=args.details))
        if args.output and args.command != "callout":
            save_json(args.output, result, slots, employees)
            print("Saved JSON:", args.output)
        if args.command == "callout":
            if args.day is None or args.employee_id is None or args.start is None:
                raise InputError("callout requires --day, --employee-id and --start")
            if not result.schedules:
                print("Cannot repair a schedule that was not found.")
                return 2
            repaired = repair_callout(result.schedules[0], slots, employees,
                                     employee_id=args.employee_id, day=args.day,
                                     start=parse_time(args.start), end=parse_time(args.end),
                                     config=config, max_nodes=args.repair_nodes)
            print("\nCORE 2 - CALLOUT REPAIR")
            called_out = next((e for e in employees if e.id == args.employee_id), None)
            name = called_out.name if called_out else "Unknown employee"
            print(f"Employee calling out: {name} (ID {args.employee_id}), "
                  f"{args.day} {args.start}-{args.end}")
            print(f"Affected half-hour coverage blocks: {repaired.affected_blocks}")
            print(f"Repair nodes searched: {repaired.examined}")
            if repaired.schedule:
                print("Replacement found." + (" Exhaustive repair search." if repaired.exhaustive else " Best repair found under search limit."))
                from .reporting import explain_replacements
                print(explain_replacements(result.schedules[0], repaired.schedule,
                                           slots, employees, args.day))
                print(display_schedule(repaired.schedule, slots, employees, detail=True))
                if args.output:
                    from .scheduler import SearchResult, SearchStats
                    repair_stats = SearchStats()
                    repair_stats.exhaustive = repaired.exhaustive
                    repair_stats.visited_nodes = repaired.examined
                    repair_result = SearchResult([repaired.schedule], repair_stats, repaired.issue)
                    save_json(args.output, repair_result, slots, employees)
                    print("Saved repaired schedule JSON:", args.output)
                if repaired.issue:
                    print("Note:", repaired.issue)
                return 0
            print(repaired.issue)
            return 2
        return 0 if result.schedules else 2
    except (InputError, ValueError, OSError) as e:
        print("Input error:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(run())
