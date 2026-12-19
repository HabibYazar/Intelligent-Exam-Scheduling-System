"""Regression tests for user-selected hard and soft scheduling constraints."""
import unittest
from dataclasses import asdict
from pydantic import ValidationError
from backend.rule_policy import SchedulingRule
from backend.calendar_policy import effective_data
from backend.main import CampusRequest
from backend.publication import verify_run
from optimizer.campus import solve_campus, validate_campus
from test_daily_count import fixture


def rule(kind,**kw):
    data=dict(id=kind,kind=kind,enabled=True,mode='soft',courses=[],slot=None,
              days=[],times=[],value=2,weight=3)
    data.update(kw)
    return data


def model(**kwargs):
    d=fixture()
    d['min_gap']=0
    d['proctors_per_room']=0
    d['daily_limit']=None
    return {**d,**kwargs}


class ConfigurableRuleTests(unittest.TestCase):
    def test_soft_daily_limit_allows_valid_schedule_and_reports(self):
        d=model()
        rules=[rule('daily_count',value=1)]
        result=solve_campus(**d,rules=rules)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertEqual(result.rule_violations[0]['id'],'daily_count')
        self.assertEqual(validate_campus(**d,result=result,rules=rules),[])

    def test_hard_daily_limit_proves_infeasible(self):
        d=model()
        rules=[{**rule('daily_count',value=1),'mode':'hard'}]
        self.assertEqual(solve_campus(**d,rules=rules).status,'INFEASIBLE')

    def test_soft_fixed_conflict_returns_violation(self):
        d=model()
        rules=[rule('fixed',courses=['OS'],slot=540),rule('fixed',courses=['QE'],slot=540,id='fixed-2')]
        result=solve_campus(**d,rules=rules)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertEqual(sum(v['count'] for v in result.rule_violations),1)

    def test_hard_fixed_conflict_is_infeasible(self):
        d=model()
        rules=[{**rule('fixed',courses=['OS'],slot=540),'mode':'hard'},
               {**rule('fixed',courses=['QE'],slot=540),'mode':'hard','id':'fixed-2'}]
        self.assertEqual(solve_campus(**d,rules=rules).status,'INFEASIBLE')

    def test_paired_two_distinct_students(self):
        d=model()
        d['registrations']=[('SE1','P1'),('IE1','P2')]
        d['capacities']={'R1':10,'R2':10}
        d['room_availability']={'R1':d['windows'],'R2':d['windows']}
        rules=[{**rule('together',courses=['OS','QE']),'mode':'hard'}]
        result=solve_campus(**d,rules=rules)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertEqual(result.starts['OS'],result.starts['QE'])

    def test_same_instructor_paired_language_exams(self):
        d=model()
        d['registrations']=[('SE1','P1'),('IE1','P2')]
        d['capacities']={'R1':10,'R2':10}
        d['room_availability']={'R1':d['windows'],'R2':d['windows']}
        d['instructors']['QE']='T1'
        together=[{**rule('together',courses=['OS','QE']),'mode':'hard'}]
        result=solve_campus(**d,rules=together)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertEqual(result.starts['OS'],result.starts['QE'])
        self.assertEqual(validate_campus(**d,result=result,rules=together),[])

    def test_disabled_incomplete_rule_does_not_block_solve(self):
        d=model()
        incomplete=rule('fixed',courses=['OS'],slot=None,enabled=False)
        result=solve_campus(**d,rules=[incomplete])
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))

    def test_blocked_slots_soft_and_hard(self):
        d=model()
        soft=[rule('blocked',courses=['OS'],times=[540,780])]
        result=solve_campus(**d,rules=soft)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertTrue(result.rule_violations)
        hard=[{**soft[0],'mode':'hard'}]
        self.assertEqual(solve_campus(**d,rules=hard).status,'INFEASIBLE')

    def test_adjacent_soft_and_hard(self):
        d=model()
        soft=[rule('adjacent')]
        result=solve_campus(**d,rules=soft)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertTrue(result.rule_violations)
        self.assertEqual(solve_campus(**d,rules=[{**soft[0],'mode':'hard'}]).status,'INFEASIBLE')

    def test_heavy_gap_soft_in_two_days(self):
        d=model(windows=[(540,660),(1980,2100)])
        d['room_availability']={'R1':d['windows']}
        d['instructor_availability']={'T1':d['windows'],'T2':d['windows']}
        rules=[rule('heavy_gap',courses=['OS','QE'],value=2)]
        result=solve_campus(**d,rules=rules)
        self.assertIn(result.status,('OPTIMAL','FEASIBLE'))
        self.assertTrue(result.rule_violations)
        self.assertEqual(solve_campus(**d,rules=[{**rules[0],'mode':'hard'}]).status,'INFEASIBLE')

    def test_soft_publication_is_valid_and_hard_tampering_is_not(self):
        d=model()
        soft=[rule('daily_count',value=1)]
        opts={'start_date':'2027-01-04','rules':soft}
        normalized=effective_data(d,opts)
        result=asdict(solve_campus(**normalized))
        self.assertIn(result['status'],('OPTIMAL','FEASIBLE'))
        verify_run(d,{'configuration':opts,'status':result['status'],'result':result})
        hard=[{**soft[0],'mode':'hard'}]
        with self.assertRaisesRegex(ValueError,'Zorunlu kural'):
            verify_run(d,{'configuration':{**opts,'rules':hard},'status':result['status'],'result':result})

    def test_unknown_course_and_duplicate_ids_rejected(self):
        d=model()
        with self.assertRaises(ValueError):
            effective_data(d,{'rules':[rule('fixed',courses=['MISSING'],slot=540)]})
        with self.assertRaises(ValueError):
            effective_data(d,{'rules':[rule('adjacent'),rule('adjacent')]})

    def test_invalid_rule_params_rejected(self):
        with self.assertRaises(ValidationError):
            SchedulingRule.model_validate(rule('heavy_gap',courses=['OS']))
        with self.assertRaises(ValidationError):
            SchedulingRule.model_validate({**rule('early_slots'),'mode':'hard'})

    def test_legacy_options_kept_when_rule_editor_not_used(self):
        d=model(daily_limit=1)
        self.assertEqual(effective_data(d,{'start_date':'2027-01-04'})['daily_limit'],1)
        self.assertIsNone(effective_data(d,{'start_date':'2027-01-04','rules':[]})['daily_limit'])
