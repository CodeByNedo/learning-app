"""Native notification scheduling tests without opening windows or playing sound."""
import queue
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import desktop


class NativeClockTests(unittest.TestCase):
    def test_native_continue_allows_second_alert_without_webview_calls(self):
        base = dict(started_at='session', subject_id=1, checkpoint_due=1,
                    break_due=0, break_until=None, segment_at=None)
        first = dict(base, elapsed_seconds=2700)
        second = dict(base, elapsed_seconds=5400)
        connection = MagicMock()
        connection.execute.return_value.fetchone.return_value = {'name': 'Test subject', 'alarm_seconds': 60}

        @contextmanager
        def fake_db():
            yield connection

        def popup(*args, **kwargs):
            process = MagicMock()
            process.poll.return_value = 0
            process.communicate.return_value = ('resume', '')
            return process

        client = MagicMock()
        client.post.return_value.status_code = 200
        client.__enter__.return_value = client
        jobs = queue.Queue()
        with patch.object(desktop.stop, 'wait', side_effect=[False, False, False, True]), \
                patch.object(desktop.study, 'db', fake_db), \
                patch.object(desktop.study, 'timer_state', side_effect=[first, first, second]), \
                patch.object(desktop.study.app, 'test_client', return_value=client), \
                patch.object(desktop.subprocess, 'Popen', side_effect=popup) as launched:
            desktop.monitor(jobs)
        self.assertEqual(launched.call_count, 2)
        self.assertIn('alarm_seconds', launched.call_args.args[0][-1])
        self.assertEqual(client.post.call_args.args[0], '/api/timer/resume')
        self.assertEqual(client.post.call_args.kwargs['json']['expected_elapsed_seconds'], 2700)
        self.assertTrue(jobs.empty())

    def test_break_notification_has_its_own_key(self):
        timer = dict(started_at='session', elapsed_seconds=2700, checkpoint_due=0,
                     break_due=1, break_until=10000)
        self.assertEqual(desktop.notification_key(timer)[0], 'break')
        timer['break_due'] = 0
        self.assertIsNone(desktop.notification_key(timer))


class BreakAlarmTests(unittest.TestCase):
    def test_alarm_loops_for_selected_duration_and_mute_closes_playback(self):
        from checkpoint_popup import BreakAlarm
        root = MagicMock()
        root.after.return_value = 'alarm-timeout'
        alarm = BreakAlarm(root, 120)
        with patch.object(alarm, 'command', return_value=0) as command:
            alarm.start()
            root.after.assert_called_once_with(120000, alarm.stop)
            self.assertIn('play ajde_break_alarm repeat', [call.args[0] for call in command.call_args_list])
            alarm.stop()
            root.after_cancel.assert_called_once_with('alarm-timeout')
            self.assertEqual(command.call_args.args[0], 'close ajde_break_alarm')
            count = command.call_count
            alarm.stop()
            self.assertEqual(command.call_count, count)

    def test_invalid_alarm_duration_defaults_to_one_minute(self):
        from checkpoint_popup import BreakAlarm
        self.assertEqual(BreakAlarm(MagicMock(), None).seconds, 60)


if __name__ == '__main__':
    unittest.main()
