import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import app
from study_improvements import extract_todo


class ImprovementsTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.original = app.DATA
        with closing(sqlite3.connect(app.DATA / 'learning.sqlite3')) as source, closing(sqlite3.connect(Path(self.folder.name) / 'learning.sqlite3')) as target:
            source.backup(target)
        app.DATA = Path(self.folder.name)
        self.client = app.app.test_client()
        with app.db() as connection:
            connection.execute('DELETE FROM timer')
        self.client.post('/api/subjects', json={'name': 'Improvement check'})
        self.subject = self.client.get('/api/state').json['subjects'][-1]['id']

    def tearDown(self):
        app.DATA = self.original
        self.folder.cleanup()

    def subject_state(self):
        return next(row for row in self.client.get('/api/state').json['subjects'] if row['id'] == self.subject)

    def note(self, todo='', body='Ordinary notes'):
        result = self.client.post(f'/api/subjects/{self.subject}/notes', json={'title': 'Tasks', 'body': body, 'todo': todo})
        self.assertEqual(result.status_code, 200, result.json)
        return result.json['note']

    def schedule_entry(self):
        result = self.client.post('/api/schedules', json={'name': 'Check schedule', 'entries': [dict(
            subject_id=self.subject, weekday=2, start_minute=1065, end_minute=1155, kind='exercise', room='307')]})
        schedule = result.json['schedule']['id']
        entry = self.client.get(f'/api/schedules/{schedule}').json['entries'][0]
        return schedule, entry

    def test_latest_todo_survives_ordinary_notes_and_clear_does_not_revive_old_tasks(self):
        first = self.note('Old task')
        latest = self.note('Task one\nTask two')
        self.note(body='Newer ordinary text without a TODO')
        self.assertEqual(self.subject_state()['latest_todo'], 'Task one\nTask two')
        # Editing an older note's ordinary text must not make its TODO current.
        self.client.patch(f"/api/notes/{first['id']}", json={'body': 'Changed ordinary notes'})
        self.assertEqual(self.subject_state()['todo_note_id'], latest['id'])
        self.client.patch(f"/api/notes/{latest['id']}", json={'todo': ''})
        self.assertEqual(self.subject_state()['latest_todo'], '')
        self.assertEqual(self.subject_state()['todo_note_id'], latest['id'])
        self.client.patch(f"/api/notes/{latest['id']}", json={'pinned': True})
        self.assertEqual(self.subject_state()['latest_todo'], '')

    def test_legacy_todo_block_stops_before_ordinary_text(self):
        text = 'Lecture notes\nTODO:\n- Read chapter 2\n- Solve examples\n\nOrdinary text again.'
        self.assertEqual(extract_todo(text), '- Read chapter 2\n- Solve examples')
        result = self.client.post(f'/api/subjects/{self.subject}/notes', json={'title': 'Legacy', 'body': text})
        self.assertEqual(result.status_code, 200)
        self.assertNotIn('Ordinary', self.subject_state()['latest_todo'])

    def test_todo_only_wrapup_is_saved_and_reloaded_for_same_subject(self):
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        result = self.client.post('/api/timer/finish', json={'session_note': '', 'todo': 'Review TCP\nSolve five questions'})
        self.assertEqual(result.status_code, 200, result.json)
        tasks = [task for task in self.client.get('/api/state').json['board_tasks'] if task['subject_id'] == self.subject]
        self.assertEqual({task['body'] for task in tasks}, {'Review TCP', 'Solve five questions'})
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        state = self.client.get('/api/state').json
        self.assertEqual(state['timer']['subject_id'], self.subject)
        notes = self.client.get(f'/api/subjects/{self.subject}/notes').json['notes']
        self.assertEqual(notes, [])
        self.client.post('/api/timer/finish', json={'todo': ''})
        remaining = [task for task in self.client.get('/api/state').json['board_tasks'] if task['subject_id'] == self.subject]
        self.assertEqual(len(remaining), 2)
        self.assertTrue(all(not task['completed'] for task in remaining))
        self.client.patch(f"/api/home-tasks/{remaining[0]['id']}", json={'completed': True})
        self.assertEqual(sum(not task['completed'] for task in self.client.get('/api/state').json['board_tasks'] if task['subject_id'] == self.subject), 1)

    def test_blank_wrapup_consumes_previous_tasks_without_deleting_notes(self):
        old = self.note('Previously assigned task')
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        self.assertEqual(self.subject_state()['latest_todo'], 'Previously assigned task')
        self.assertEqual(self.client.post('/api/timer/finish', json={'todo': ''}).status_code, 200)
        self.assertEqual(self.subject_state()['latest_todo'], '')
        self.assertEqual(self.client.get(f"/api/notes/{old['id']}").json['note']['todo'], 'Previously assigned task')
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        self.assertEqual(self.subject_state()['latest_todo'], '')

    def test_pause_todo_draft_survives_resume_and_is_used_at_finish(self):
        self.note('Previous task')
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        self.assertEqual(self.client.post('/api/timer/todo', json={'todo': 'New task'}).status_code, 409)
        self.client.post('/api/timer/pause', json={'timed_break': True})
        timer = self.client.get('/api/state').json['timer']
        response = self.client.post('/api/timer/todo', json={'todo': 'Task one\nTask two',
            'expected_started_at': timer['started_at'], 'expected_elapsed_seconds': timer['elapsed_seconds']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.subject_state()['latest_todo'], 'Previous task')
        self.client.post('/api/timer/resume', json={})
        self.assertEqual(self.client.get('/api/state').json['timer']['todo_draft'], 'Task one\nTask two')
        self.client.post('/api/timer/finish', json={})
        tasks = [task for task in self.client.get('/api/state').json['board_tasks'] if task['subject_id'] == self.subject]
        self.assertEqual({task['body'] for task in tasks}, {'Task one', 'Task two'})

    def test_explicit_empty_finish_clears_pause_draft_and_old_tasks(self):
        self.note('Old task')
        self.client.post('/api/timer/start', json={'subject_id': self.subject})
        self.client.post('/api/timer/pause', json={})
        self.client.post('/api/timer/todo', json={'todo': 'Draft task'})
        self.client.post('/api/timer/finish', json={'todo': '', 'session_note': 'Ordinary final notes'})
        self.assertEqual(self.subject_state()['latest_todo'], '')

    def test_global_notes_are_root_only_and_search_includes_todo(self):
        root = self.client.post('/api/notes', json={'title': 'Global', 'body': 'Text', 'todo': 'Unique task phrase'}).json['note']
        folder = self.client.post('/api/note-folders', json={'name': 'Task folder'}).json['folder']['id']
        self.client.post('/api/notes', json={'title': 'In folder', 'body': 'Text', 'folder_id': folder})
        rows = self.client.get('/api/notes?root=1').json['notes']
        self.assertIn(root['id'], [row['id'] for row in rows])
        self.assertTrue(all(row['folder_id'] is None for row in rows))
        self.assertIsNone(next(row for row in rows if row['id'] == root['id'])['subject_id'])
        self.assertEqual(self.client.get('/api/notes?q=Unique%20task%20phrase').json['notes'][0]['id'], root['id'])

    def test_override_moves_one_occurrence_and_next_week_reverts(self):
        schedule, entry = self.schedule_entry()
        url = f"/api/schedules/{schedule}/entries/{entry['id']}/overrides/2026-11-09"
        result = self.client.put(url, json={'weekday': 0, 'start_minute': 960, 'end_minute': 1050, 'room': '208'})
        self.assertEqual(result.status_code, 200)
        changed = self.client.get(f'/api/schedules/{schedule}?week_start=2026-11-09').json['entries']
        self.assertEqual(len(changed), 1)
        self.assertEqual((changed[0]['weekday'], changed[0]['start_minute'], changed[0]['temporary']), (0, 960, True))
        normal = self.client.get(f'/api/schedules/{schedule}?week_start=2026-11-16').json['entries'][0]
        self.assertEqual((normal['weekday'], normal['start_minute'], normal['temporary']), (2, 1065, False))
        base = self.client.get(f'/api/schedules/{schedule}').json['entries'][0]
        self.assertEqual(base['weekday'], 2)
        self.assertEqual(self.client.delete(url).status_code, 200)
        restored = self.client.get(f'/api/schedules/{schedule}?week_start=2026-11-09').json['entries'][0]
        self.assertFalse(restored['temporary'])

    def test_override_validation_and_schedule_scope(self):
        schedule, entry = self.schedule_entry()
        payload = {'weekday': 0, 'start_minute': 960, 'end_minute': 1050}
        self.assertEqual(self.client.put(f"/api/schedules/{schedule}/entries/{entry['id']}/overrides/2026-11-10", json=payload).status_code, 400)
        self.assertEqual(self.client.put(f"/api/schedules/{schedule}/entries/{entry['id']}/overrides/2026-11-09", json={**payload, 'end_minute': 800}).status_code, 400)
        other = self.client.post('/api/schedules', json={'name': 'Other'}).json['schedule']['id']
        self.assertEqual(self.client.put(f"/api/schedules/{other}/entries/{entry['id']}/overrides/2026-11-09", json=payload).status_code, 404)
        self.assertEqual(self.client.get(f'/api/schedules/{schedule}?week_start=not-a-week').status_code, 400)

    def test_default_schedule_includes_zero_study_subject_and_exports_overrides(self):
        schedule, entry = self.schedule_entry()
        self.client.patch(f'/api/schedules/{schedule}', json={'is_active': True})
        self.assertIn(self.subject, self.client.get('/api/state').json['scheduled_subject_ids'])
        self.assertFalse(any(row['subject_id'] == self.subject for row in self.client.get('/api/state').json['sessions']))
        self.client.put(f"/api/schedules/{schedule}/entries/{entry['id']}/overrides/2026-11-09", json={'weekday': 0, 'start_minute': 960, 'end_minute': 1050})
        exported = self.client.get('/api/export').json
        self.assertTrue(any(row['entry_id'] == entry['id'] for row in exported['schedule_overrides']))


class CalendarCommentTests(unittest.TestCase):
    setUp = ImprovementsTests.setUp
    tearDown = ImprovementsTests.tearDown
    # Reuse the isolated database setup without repeating inherited checks.
    def test_comments_are_date_scoped_and_multiple_are_preserved(self):
        first=self.client.post('/api/calendar-comments',json={'comment_date':'2026-11-12','body':'Consultation at 16:00'})
        self.assertEqual(first.status_code,200)
        self.client.post('/api/calendar-comments',json={'comment_date':'2026-11-12','body':'Bring project'})
        self.client.post('/api/calendar-comments',json={'comment_date':'2026-11-15','body':'Sunday reminder'})
        rows=self.client.get('/api/calendar-comments?week_start=2026-11-09').json['comments']
        self.assertEqual(len(rows),3)
        self.assertEqual(self.client.get('/api/calendar-comments?week_start=2026-11-16').json['comments'],[])
        self.assertEqual(self.client.get('/api/calendar-comments?week_start=2026-11-02').json['comments'],[])
        comment_id=first.json['comment']['id']
        changed=self.client.patch(f'/api/calendar-comments/{comment_id}',json={'comment_date':'2026-11-19','body':'Moved consultation'})
        self.assertEqual(changed.status_code,200)
        self.assertEqual(len(self.client.get('/api/calendar-comments?week_start=2026-11-09').json['comments']),2)
        self.assertEqual(self.client.delete(f'/api/calendar-comments/{comment_id}',json={}).status_code,400)
        self.assertEqual(self.client.delete(f'/api/calendar-comments/{comment_id}',json={'confirm':True}).status_code,200)
        self.assertEqual(self.client.patch(f'/api/calendar-comments/{comment_id}',json={'body':'missing'}).status_code,404)

    def test_invalid_dates_blank_comments_and_export(self):
        for value in [{'comment_date':'2026-02-30','body':'Test'},{'comment_date':'2026-11-12','body':'  '},{'comment_date':'2026-11-12','body':'x'*5001}]:
            self.assertEqual(self.client.post('/api/calendar-comments',json=value).status_code,400)
        self.assertEqual(self.client.get('/api/calendar-comments?week_start=2026-11-10').status_code,400)
        comment=self.client.post('/api/calendar-comments',json={'comment_date':'2026-11-14','body':'Weekend comment'}).json['comment']
        exported=self.client.get('/api/export').json['calendar_comments']
        self.assertTrue(any(row['id']==comment['id'] and row['body']=='Weekend comment' for row in exported))


class HomeTaskTests(unittest.TestCase):
    setUp = ImprovementsTests.setUp
    tearDown = ImprovementsTests.tearDown

    def test_personal_tasks_persist_across_sessions_and_can_be_restored(self):
        task=self.client.post('/api/home-tasks',json={'body':'  My personal task  '}).json['task']
        self.assertEqual(task['body'],'My personal task')
        self.client.post('/api/timer/start',json={'subject_id':self.subject})
        self.client.post('/api/timer/finish',json={'todo':''})
        saved=next(item for item in self.client.get('/api/home-tasks').json['tasks'] if item['id']==task['id'])
        self.assertEqual(saved['completed'],0)
        self.assertIsNone(saved['completed_at'])
        done=self.client.patch(f"/api/home-tasks/{task['id']}",json={'completed':True}).json['task']
        self.assertEqual(done['completed'],1)
        self.assertIsNotNone(done['completed_at'])
        restored=self.client.patch(f"/api/home-tasks/{task['id']}",json={'completed':False}).json['task']
        self.assertEqual(restored['completed'],0)
        self.assertIsNone(restored['completed_at'])
        self.assertTrue(any(row['id']==task['id'] for row in self.client.get('/api/export').json['home_tasks']))

    def test_personal_task_validation_and_separation_from_note_todo(self):
        for body in ['', ' ', 'x'*1001, None]:
            self.assertEqual(self.client.post('/api/home-tasks',json={'body':body}).status_code,400)
        self.client.post(f'/api/subjects/{self.subject}/notes',json={'title':'Study task','body':'','todo':'Separate note task'})
        task=self.client.post('/api/home-tasks',json={'body':'Global task'}).json['task']
        self.assertEqual(self.client.patch(f"/api/home-tasks/{task['id']}",json={'completed':'true'}).status_code,400)
        self.client.patch(f"/api/home-tasks/{task['id']}",json={'completed':True})
        subject=next(row for row in self.client.get('/api/state').json['subjects'] if row['id']==self.subject)
        self.assertEqual(subject['latest_todo'],'Separate note task')
        self.assertEqual(self.client.patch('/api/home-tasks/99999999',json={'completed':True}).status_code,404)

    def test_completed_retention_uses_completion_order_and_preserves_pending(self):
        with app.db() as connection:
            connection.execute('DELETE FROM home_tasks')
        tasks=[self.client.post('/api/home-tasks',json={'body':f'Task {i}'}).json['task']['id'] for i in range(13)]
        # Complete in reverse creation order: oldest completion must be removed.
        for task_id in reversed(tasks[:12]):
            self.assertEqual(self.client.patch(f'/api/home-tasks/{task_id}',json={'completed':True}).status_code,200)
        remaining=self.client.get('/api/home-tasks').json['tasks']
        self.assertEqual(len(remaining),11)
        self.assertEqual({row['id'] for row in remaining if row['completed']},set(tasks[:10]))
        self.assertEqual([row['id'] for row in remaining if not row['completed']],[tasks[12]])

    def test_edit_preserves_completion_and_finished_tasks_sort_by_completion(self):
        first=self.client.post('/api/home-tasks',json={'body':'First'}).json['task']['id']
        second=self.client.post('/api/home-tasks',json={'body':'Second'}).json['task']['id']
        self.client.patch(f'/api/home-tasks/{second}',json={'completed':True})
        finished=self.client.patch(f'/api/home-tasks/{first}',json={'completed':True}).json['task']
        edited=self.client.patch(f'/api/home-tasks/{first}',json={'body':'First updated'}).json['task']
        self.assertEqual(edited['body'],'First updated')
        self.assertEqual(edited['completed_at'],finished['completed_at'])
        self.assertEqual(edited['completed'],1)
        ids=[row['id'] for row in self.client.get('/api/state').json['board_tasks'] if row['id'] in (first,second)]
        self.assertEqual(ids,[first,second])
        self.assertEqual(self.client.patch(f'/api/home-tasks/{first}',json={'body':' '}).status_code,400)

    def test_floating_timer_preference_is_saved_independently(self):
        for enabled in (True,False,True):
            self.assertEqual(self.client.patch('/api/settings',json={'floating_timer_enabled':enabled}).status_code,200)
            self.client.patch('/api/settings',json={'theme':'dark'})
            self.assertEqual(bool(self.client.get('/api/state').json['settings']['floating_timer_enabled']),enabled)
            self.assertEqual(bool(self.client.get('/api/export').json['settings']['floating_timer_enabled']),enabled)
        self.assertEqual(self.client.patch('/api/settings',json={'floating_timer_enabled':'true'}).status_code,400)

    def test_alarm_duration_settings_round_trip_and_validation(self):
        for seconds in (15,30,60,120,300):
            self.assertEqual(self.client.patch('/api/settings',json={'alarm_seconds':seconds}).status_code,200)
            self.assertEqual(self.client.get('/api/state').json['settings']['alarm_seconds'],seconds)
        for invalid in (0,-1,61,True,'60'):
            self.assertEqual(self.client.patch('/api/settings',json={'alarm_seconds':invalid}).status_code,400)
        self.client.patch('/api/settings',json={'theme':'dark'})
        self.assertEqual(self.client.get('/api/state').json['settings']['alarm_seconds'],300)

    def test_eraser_deletes_only_selected_task(self):
        first=self.client.post('/api/home-tasks',json={'body':'Erase me'}).json['task']['id']
        second=self.client.post('/api/home-tasks',json={'body':'Keep me'}).json['task']['id']
        self.assertEqual(self.client.delete(f'/api/home-tasks/{first}').status_code,200)
        ids={row['id'] for row in self.client.get('/api/home-tasks').json['tasks']}
        self.assertNotIn(first,ids)
        self.assertIn(second,ids)
        self.assertEqual(self.client.delete(f'/api/home-tasks/{first}').status_code,404)


class SessionIntervalTests(unittest.TestCase):
    setUp = ImprovementsTests.setUp
    tearDown = ImprovementsTests.tearDown

    def test_pauses_are_excluded_and_history_stays_one_session(self):
        import json
        from unittest.mock import patch
        self.client.patch('/api/settings',json={'checkpoint_minutes':0})
        start=1796594400
        with patch('app.now',return_value=start):
            self.client.post('/api/timer/start',json={'subject_id':self.subject})
        with patch('app.now',return_value=start+1800):
            self.client.post('/api/timer/pause',json={'timed_break':False})
        with patch('app.now',return_value=start+5400):
            self.client.post('/api/timer/resume',json={})
        with patch('app.now',return_value=start+7200):
            self.assertEqual(self.client.post('/api/timer/finish',json={}).status_code,200)
        rows=[r for r in self.client.get('/api/state').json['sessions'] if r['subject_id']==self.subject]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['duration_seconds'],3600)
        segments=json.loads(rows[0]['segments_json'])
        self.assertEqual([(r['start_at'],r['seconds']) for r in segments],[(start,1800),(start+5400,1800)])

    def test_late_checkpoint_caps_interval_and_repeated_checks_do_not_duplicate(self):
        import json
        from unittest.mock import patch
        self.client.patch('/api/settings',json={'checkpoint_minutes':45})
        start=1796594400
        with patch('app.now',return_value=start):self.client.post('/api/timer/start',json={'subject_id':self.subject})
        with patch('app.now',return_value=start+4000):
            self.client.get('/api/state');self.client.get('/api/state')
            self.client.post('/api/timer/finish',json={})
        row=next(r for r in self.client.get('/api/state').json['sessions'] if r['subject_id']==self.subject)
        segments=json.loads(row['segments_json'])
        self.assertEqual(len(segments),1)
        self.assertEqual(segments[0]['seconds'],2700)
        self.assertEqual(row['duration_seconds'],2700)
