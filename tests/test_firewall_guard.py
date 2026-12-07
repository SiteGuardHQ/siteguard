import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location("firewall_guard", Path(__file__).resolve().parents[1] / "deploy/pilot/firewall_guard.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

def policy(verdict="drop", packets=0):
    return {"nftables":[{"metainfo":{"version":"1"}},{"table":{"family":"inet","name":"siteguard_checker","handle":1}},
        {"chain":{"family":"inet","table":"siteguard_checker","name":"outbound","type":"filter","hook":"output","prio":10,"policy":"accept"}},
        {"rule":{"family":"inet","table":"siteguard_checker","chain":"outbound","handle":5,"expr":[{"counter":{"packets":packets,"bytes":packets*50}},{verdict:None}]}}]}

class FirewallGuardTests(unittest.TestCase):
    def test_counter_changes_ignored(self):
        guard.verify(policy(),Mock(return_value=json.dumps(policy(packets=100))))
    def test_changed_rule_refused(self):
        with self.assertRaises(RuntimeError):
            guard.verify(policy(),Mock(return_value=json.dumps(policy("accept"))))
    def test_missing_table_refused(self):
        with self.assertRaises(ValueError):
            guard.verify(policy(),Mock(return_value='{"nftables":[]}'))
    def test_install_when_absent(self):
        execute = Mock(side_effect=['{"nftables":[]}',"", "",json.dumps(policy())])
        guard.prepare(policy(),execute=execute)
        self.assertEqual(execute.call_count,4)
        self.assertEqual(execute.call_args_list[1].args[:2],("--check","--file"))
        self.assertEqual(execute.call_args_list[2].args[0],"--file")
    def test_existing_mismatch_not_replaced(self):
        execute = Mock(side_effect=[json.dumps(policy()),json.dumps(policy("accept"))])
        with self.assertRaises(RuntimeError):
            guard.prepare(policy(),execute=execute)
        self.assertEqual(execute.call_count,2)
