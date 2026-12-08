"""Automated regressions, exact toy optimality, breaks, weekly input and call-outs."""
import unittest
import subprocess
import sys
import tempfile
import csv
from pathlib import Path

from src.employee import Employee, parse_time
from src.data import InputError, Slot, load_inputs, read_employees, read_availability
from src.scheduler import WeeklyScheduler, validate_schedule, as_cells, finalize_assignments
from src.scoring import ScoringConfig, score_schedule, safe_partial_lower_bound, rank_sum_weights
from src.callouts import repair_callout
from src.test_data import generate

ROOT = Path(__file__).resolve().parents[1]


class SprintTwoTests(unittest.TestCase):
    def small(self):
        return load_inputs(ROOT/'data/small/employees.csv', ROOT/'data/small/staffing_needs.csv')

    def test_original_eight_csv_rows_still_load(self):
        employees = read_employees(ROOT/'sprint1/employee_list.csv')
        self.assertEqual(len(employees), 8)
        self.assertEqual(employees[0].name, 'Daniel')
        self.assertEqual(employees[1].roles, ['cook', 'cashier'])
        self.assertTrue(employees[0].is_available(9, 9.5))
        self.assertFalse(employees[0].is_available(17, 17.5))

    def test_halfhour_validation(self):
        self.assertEqual(parse_time('11:30'), 23)
        with self.assertRaises(ValueError):
            parse_time('12:15')
        with self.assertRaises(ValueError):
            parse_time('25:00')

    def test_duplicate_and_invalid_data_rejected(self):
        with self.assertRaisesRegex(InputError, 'ID must be positive and unique'):
            read_employees(ROOT/'data/messy/employees_bad.csv')
        with tempfile.TemporaryDirectory() as td:
            file = Path(td)/'bad.csv'
            with file.open('w', newline='') as f:
                w=csv.writer(f)
                w.writerow(['id','name','roles','available_start','available_end','max_hours'])
                w.writerow([1,'Bad','cook','12:15','17:00',8])
            with self.assertRaisesRegex(InputError, 'half-hour'):
                read_employees(file)

    def test_small_top_three_hand_verified(self):
        employees, slots = self.small()
        result = WeeklyScheduler(employees, slots, max_nodes=200, pruning=False).search()
        self.assertTrue(result.stats.exhaustive)
        self.assertEqual(result.stats.completed_candidates, 9)
        self.assertEqual(result.stats.valid_schedules, 9)
        self.assertEqual([s.score.total for s in result.schedules], [0, 6, 8])
        self.assertEqual(len({s.signature for s in result.schedules}), 3)

    def test_strict_top_three_with_real_ties(self):
        es, ss = self.small()
        strict = WeeklyScheduler(es, ss, max_nodes=200, pruning=False,
                                 distinct_scores=False).search()
        self.assertTrue(strict.stats.exhaustive)
        self.assertEqual([s.score.total for s in strict.schedules], [0, 0, 6])
        self.assertEqual(len({s.signature for s in strict.schedules}), 3)

    def test_branch_and_bound_same_correct_results(self):
        es, ss = self.small()
        brute = WeeklyScheduler(es, ss, pruning=False, max_nodes=200).search()
        pruned = WeeklyScheduler(es, ss, pruning=True, max_nodes=200).search()
        self.assertTrue(brute.stats.exhaustive)
        self.assertTrue(pruned.stats.exhaustive)
        self.assertEqual([(s.score.total, s.signature) for s in brute.schedules],
                         [(s.score.total, s.signature) for s in pruned.schedules])
        self.assertGreater(pruned.stats.pruned_branches, 0)
        self.assertLess(pruned.stats.completed_candidates, brute.stats.completed_candidates)

    def test_lower_bound_never_exceeds_final_for_small(self):
        es, ss = self.small()
        by_slot={s.id:s for s in ss}
        for first in es:
            partial={ss[0].id:first.id}
            bound = safe_partial_lower_bound(as_cells(partial,ss), by_slot, es)
            for second in es:
                complete={ss[0].id:first.id,ss[1].id:second.id}
                sched=finalize_assignments(complete,ss,es)
                if sched is not None:
                    self.assertLessEqual(bound, sched.score.total + 1e-8)

    def test_coverage_overlaps_and_roles(self):
        es=[Employee(1,'A',['cook'],9,18,8), Employee(2,'B',['cook'],9,18,8)]
        ss=[Slot('a','Mon','cook',20,24),Slot('b','Mon','cook',20,24)]
        invalid={('a',t):1 for t in range(20,24)}
        invalid.update({('b',t):1 for t in range(20,24)})
        self.assertTrue(any('Overlapping' in x for x in validate_schedule(invalid, ss,es)))
        valid={('a',t):1 for t in range(20,24)}
        valid.update({('b',t):2 for t in range(20,24)})
        self.assertEqual(validate_schedule(valid,ss,es), [])

    def test_interchangeable_identical_slots_are_not_duplicate_options(self):
        es=[Employee(i,str(i),['cook'],9,18,8) for i in (1,2,3)]
        ss=[Slot('a','Mon','cook',20,24),Slot('b','Mon','cook',20,24)]
        r=WeeklyScheduler(es, ss, top_k=3, max_nodes=100,pruning=False).search()
        self.assertTrue(r.stats.exhaustive)
        self.assertEqual(r.stats.completed_candidates, 6)
        self.assertEqual(len(r.schedules), 1)  # All six real scores are zero.
        strict = WeeklyScheduler(es, ss, top_k=3, max_nodes=100, pruning=False,
                                 distinct_scores=False).search()
        self.assertEqual(len(strict.schedules), 3)
        self.assertEqual(len(set(s.signature for s in strict.schedules)), 3)

    def test_reliever_covers_required_meal_break(self):
        es=[Employee(1,'A',['cook'],10,18,8), Employee(2,'B',['cook'],10,18,8)]
        ss=[Slot('long','Mon','cook',20,36)]
        r=WeeklyScheduler(es,ss,max_nodes=100).search()
        self.assertTrue(r.schedules)
        for sc in r.schedules:
            self.assertEqual(len(sc.breaks),1)
            self.assertEqual(validate_schedule(sc.cells,ss,es,sc.breaks),[])
            self.assertEqual(sc.score.short_shifts,1)  # relief works a short shift

    def test_uncovered_meal_break_rejected(self):
        es=[Employee(1,'Only',['cook'],10,18,8)]
        ss=[Slot('long','Mon','cook',20,36)]
        r=WeeklyScheduler(es,ss,max_nodes=100).search()
        self.assertFalse(r.schedules)
        self.assertIn('No valid schedule',r.issue)

    def test_small_core2_midshift_callout(self):
        es,ss=self.small()
        r=WeeklyScheduler(es,ss,max_nodes=200).search()
        baseline=r.schedules[0]
        # Alex works Mon 10-14 and Tue 14-18 in the best option.
        monday_before={(sid,t):v for (sid,t),v in baseline.base_cells.items()
                       if ss[0].id == sid and t < 22}
        repair=repair_callout(baseline, ss, es, employee_id=2, day='Mon',
                              start=22, end=28, max_nodes=5000)
        self.assertIsNotNone(repair.schedule, repair.issue)
        self.assertEqual(repair.affected_blocks,6)
        self.assertTrue(repair.exhaustive)
        self.assertEqual(validate_schedule(repair.schedule.cells,ss,es,repair.schedule.breaks),[])
        for key,v in monday_before.items():
            self.assertEqual(repair.schedule.base_cells[key],v)
        for (sid,t),v in repair.schedule.base_cells.items():
            if ss[0].id == sid and 22<=t<28:
                self.assertNotEqual(v,2)

    def test_callout_no_replacement_gives_reason(self):
        es=[Employee(1,'Only',['cook'],9,18,8)]
        ss=[Slot('x','Mon','cook',20,28)]
        r=WeeklyScheduler(es,ss,max_nodes=50).search()
        self.assertTrue(r.schedules)
        fix=repair_callout(r.schedules[0],ss,es,employee_id=1,day='Mon',start=22,end=28)
        self.assertIsNone(fix.schedule)
        self.assertIn('No valid call-out repair',fix.issue)

    def test_full_week_from_csv_and_real_coverage(self):
        es,ss=load_inputs(ROOT/'data/weekly/employees.csv', ROOT/'data/weekly/staffing_needs.csv')
        self.assertEqual(len({s.day for s in ss}),7)
        self.assertEqual(len(ss),42)
        r=WeeklyScheduler(es,ss,max_nodes=450).search()
        self.assertEqual(len(r.schedules),3)
        self.assertFalse(r.stats.exhaustive)
        self.assertEqual([s.score.total for s in r.schedules], sorted(set(s.score.total for s in r.schedules)))
        for sched in r.schedules:
            self.assertEqual(validate_schedule(sched.cells,ss,es,sched.breaks),[])
            self.assertEqual(len(sched.cells), 336)

    def test_weekly_availability_override(self):
        es,ss=self.small()
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'avail.csv'
            p.write_text('employee_id,day,start,end\n2,Mon,12:00,14:00\n2,Tue,14:00,18:00\n')
            read_availability(p,es)
            self.assertFalse(es[1].available_on('Mon',20,28))
            self.assertTrue(es[1].available_on('Tue',28,36))
            self.assertFalse(es[1].available_on('Wed',28,36))

    def test_rank_sum_weights_derive_from_priorities(self):
        cfg = ScoringConfig()
        weights = rank_sum_weights(['overtime', 'preferences', 'short', 'desired'])
        self.assertEqual(weights, {'overtime': .4, 'preferences': .3, 'short': .2, 'desired': .1})
        self.assertEqual((cfg.overtime_weight, cfg.preferences_weight,
                          cfg.short_weight, cfg.desired_weight), (.40, .30, .20, .10))

    def test_synthetic_300_input_load_and_reject_bad(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/'300.csv'
            generate(file,300)
            self.assertEqual(len(read_employees(file)),300)
            generate(file,300,bad=True)
            with self.assertRaises(InputError):
                read_employees(file)

    def test_old_sprint_one_still_runs_unchanged(self):
        result=subprocess.run([sys.executable,'run_scheduleTest.py'],
                              cwd=str(ROOT/'sprint1'),capture_output=True,text=True,timeout=12)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('Valid schedule',result.stdout)


    def test_professor_realistic_20_employee_week(self):
        path = ROOT / 'data/restaurant20'
        es, ss = load_inputs(path/'employees.csv', path/'staffing_needs.csv', path/'availability.csv')
        self.assertEqual(len(es), 20)
        self.assertEqual(len(ss), 112)
        self.assertEqual(set(s.day for s in ss), set(('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')))
        self.assertEqual(min(s.start for s in ss), 14)  # 07:00
        self.assertEqual(max(s.end for s in ss), 46)  # 23:00
        self.assertTrue(any(e.max_weekly_hours != e.max_hours for e in es))
        # Classes: students 13-17 cannot cover weekday afternoons before 17:00.
        for e in es[12:17]:
            self.assertFalse(e.available_on('Wed', 28, 32))
            self.assertTrue(e.available_on('Wed', 34, 36) or e.id == 17)
        r = WeeklyScheduler(es, ss, max_nodes=500).search()
        self.assertEqual(len(r.schedules), 3)
        self.assertFalse(r.stats.exhaustive)  # Honest: search hit its bound.
        for sched in r.schedules:
            self.assertEqual(validate_schedule(sched.cells, ss, es, sched.breaks), [])
            self.assertEqual(len(sched.cells), 896)

    def test_professor_wednesday_cook_callout_entire_day(self):
        path = ROOT / 'data/restaurant20'
        es, ss = load_inputs(path/'employees.csv', path/'staffing_needs.csv', path/'availability.csv')
        baseline = WeeklyScheduler(es, ss, max_nodes=350).search().schedules[0]
        from src.employee import parse_time
        repair = repair_callout(baseline, ss, es, employee_id=6, day='Wed',
                                start=parse_time('07:00'), end=parse_time('23:00'), max_nodes=80)
        self.assertIsNotNone(repair.schedule, repair.issue)
        self.assertEqual(repair.affected_blocks, 16)
        self.assertEqual(validate_schedule(repair.schedule.cells, ss, es, repair.schedule.breaks), [])
        # Check finalized coverage too: a worker calling out cannot return
        # as the person covering someone else's meal break.
        for (sid, tick), ident in repair.schedule.cells.items():
            if next(s for s in ss if s.id == sid).day == 'Wed':
                self.assertNotEqual(ident, 6)

    def test_professor_diverse_options_show_real_schedule_differences(self):
        from src.alternatives import search_diverse_options, different_blocks
        path = ROOT / 'data/restaurant20'
        es, ss = load_inputs(path/'employees.csv', path/'staffing_needs.csv', path/'availability.csv')
        result = search_diverse_options(es, ss, ScoringConfig())
        self.assertEqual(len(result.schedules), 3)
        scores = [s.score.total for s in result.schedules]
        self.assertEqual(scores, sorted(scores))
        self.assertEqual(len(set(scores)), 3)
        for i in range(3):
            self.assertEqual(validate_schedule(result.schedules[i].cells, ss, es,
                                               result.schedules[i].breaks), [])
            for j in range(i+1, 3):
                self.assertGreaterEqual(different_blocks(result.schedules[i], result.schedules[j]), 24)
                self.assertGreaterEqual(abs(scores[j]-scores[i]), 1)

    def test_professor_50_employee_realistic_file(self):
        path = ROOT / 'data/restaurant50'
        es, ss = load_inputs(path/'employees.csv', path/'staffing_needs.csv', path/'availability.csv')
        self.assertEqual(len(es), 50)
        r = WeeklyScheduler(es, ss, max_nodes=400).search()
        self.assertGreaterEqual(len(r.schedules), 1)
        self.assertFalse(r.stats.exhaustive)
        self.assertEqual(validate_schedule(r.schedules[0].cells, ss, es, r.schedules[0].breaks), [])

    def test_medium_case_bnb_is_faster_search_and_exact(self):
        es, ss = load_inputs(ROOT/'data/medium/employees.csv', ROOT/'data/medium/staffing_needs.csv')
        brute = WeeklyScheduler(es, ss, pruning=False, max_nodes=1000).search()
        cut = WeeklyScheduler(es, ss, pruning=True, max_nodes=1000).search()
        self.assertTrue(brute.stats.exhaustive and cut.stats.exhaustive)
        self.assertEqual(brute.stats.completed_candidates, 64)
        self.assertLess(cut.stats.completed_candidates, 64)
        self.assertGreaterEqual(cut.stats.pruned_branches, 20)
        self.assertEqual([(s.score.total, s.signature) for s in brute.schedules],
                         [(s.score.total, s.signature) for s in cut.schedules])


    def test_wednesday_cli_callout_json_export(self):
        import io, json
        from contextlib import redirect_stdout
        from src.cli import run
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / 'repaired.json'
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = run(['callout', '--employee-id', '6', '--day', 'Wed',
                            '--start', '07:00', '--end', '23:00',
                            '--max-nodes', '350', '--repair-nodes', '80',
                            '--output', str(dest)])
            self.assertEqual(code, 0, buf.getvalue())
            self.assertIn('Ethan -> Daniel', buf.getvalue())
            data = json.loads(dest.read_text())
            self.assertEqual(len(data['schedules']), 1)
            self.assertFalse(data['exhaustive'])
            self.assertEqual(len(data['schedules'][0]['coverage']), 896)


if __name__ == '__main__':
    unittest.main()
