import {test} from 'node:test';
import assert from 'node:assert/strict';
import {calendarRows,dayLabel,timeLabel,successful} from './calendar';
test('relative day and time',()=>{assert.equal(dayLabel(1980),'Gün 2');assert.equal(timeLabel(1980),'09:00');});
test('sort and duration',()=>{const rows=calendarRows({status:'OPTIMAL',starts:{B:780,A:540},rooms:{},reason:''},{A:90,B:60});assert.deepEqual(rows.map(r=>[r.exam,r.end]),[['A',630],['B',840]]);});
test('no failed timetable',()=>{assert.equal(successful('UNKNOWN'),false);assert.deepEqual(calendarRows({status:'INFEASIBLE',starts:{A:540},rooms:{},reason:''},{A:90}),[]);});
