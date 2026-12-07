import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock
import subprocess

spec = importlib.util.spec_from_file_location("firewall_watchdog", Path(__file__).resolve().parents[1] / "deploy/pilot/firewall_watchdog.py")
watchdog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watchdog)

class WatchdogTests(unittest.TestCase):
    def test_no_readiness_on_failure(self):
        report = Mock()
        with self.assertRaises(RuntimeError):
            watchdog.monitor(Mock(side_effect=RuntimeError("bad policy")),report,Mock())
        report.assert_not_called()

    def test_heartbeat_only_after_verification(self):
        report = Mock()
        check = Mock(side_effect=[None,None,RuntimeError("changed policy")])
        sleep = Mock()
        with self.assertRaises(RuntimeError):
            watchdog.monitor(check,report,sleep)
        self.assertEqual(check.call_count,3)
        self.assertEqual(report.call_count,2)
        self.assertIn("READY=1",report.call_args_list[0].args[0])
        self.assertEqual(report.call_args_list[1].args[0],"WATCHDOG=1")
        self.assertEqual(sleep.call_count,2)

    def test_timeout_no_heartbeat(self):
        report = Mock()
        with self.assertRaises(subprocess.TimeoutExpired):
            watchdog.monitor(Mock(side_effect=[None,subprocess.TimeoutExpired("verify",12)]),report,Mock())
        report.assert_called_once()
