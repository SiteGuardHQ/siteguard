import unittest
from unittest.mock import Mock
from customer_scheduler import run_scheduler

class SchedulerTests(unittest.TestCase):
    def test_retry_and_shutdown(self):
        stop = Mock()
        stop.is_set.return_value = False
        stop.wait.side_effect = [False, True]
        batch = Mock(side_effect=[RuntimeError("failure"), 0])
        with self.assertLogs(level="ERROR"):
            run_scheduler("test.db", stop, batch)
        self.assertEqual(batch.call_count, 2)
        self.assertEqual(stop.wait.call_count, 2)
        stop.wait.assert_called_with(60)

    def test_minimum_interval(self):
        with self.assertRaises(ValueError):
            run_scheduler("test.db", Mock(), Mock(), interval=1)

    def test_already_stopped(self):
        stop = Mock()
        stop.is_set.return_value = True
        batch = Mock()
        run_scheduler("test.db", stop, batch)
        batch.assert_not_called()
