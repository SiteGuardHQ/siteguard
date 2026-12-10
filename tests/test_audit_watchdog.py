import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

spec = importlib.util.spec_from_file_location(
    'audit_watchdog', Path(__file__).resolve().parents[1] /
    'deploy/pilot/audit-candidate/firewall_watchdog.py')
watchdog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watchdog)


class AuditWatchdogTests(unittest.TestCase):
    def test_startup_failure_never_reports_ready(self):
        check = Mock(side_effect=subprocess.CalledProcessError(1, 'verify'))
        report = Mock()
        with self.assertRaises(subprocess.CalledProcessError):
            watchdog.monitor(check, report, Mock())
        report.assert_not_called()

    def test_runtime_failure_stops_heartbeat(self):
        check = Mock(side_effect=[None, None, subprocess.TimeoutExpired('verify', 12)])
        report = Mock()
        sleep = Mock()
        with self.assertRaises(subprocess.TimeoutExpired):
            watchdog.monitor(check, report, sleep)
        self.assertEqual(report.call_args_list, [
            call('READY=1\nWATCHDOG=1\nSTATUS=Audit firewall verified'),
            call('WATCHDOG=1')])
        self.assertEqual(sleep.call_args_list, [call(watchdog.INTERVAL)] * 2)

    def test_main_exits_on_verification_failure(self):
        with patch.object(watchdog, 'monitor', side_effect=RuntimeError('mismatch')):
            with self.assertRaises(SystemExit):
                watchdog.main()
