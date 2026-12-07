import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("render_egress", Path(__file__).resolve().parents[1] / "deploy/pilot/render_egress.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class EgressTests(unittest.TestCase):
    def test_policy_order_and_scope(self):
        policy = module.render(1234,"8.8.8.8","9.9.9.9",["203.1.2.0/24"])
        self.assertIn("meta skuid 1234 jump restricted",policy)
        self.assertIn("policy accept",policy)
        self.assertIn("9.9.9.9/32",policy)
        self.assertIn("203.1.2.0/24",policy)
        self.assertIn("169.254.0.0/16",policy)
        self.assertIn("meta nfproto ipv6 counter drop",policy)
        self.assertLess(policy.index("fib daddr type local"),policy.index("udp dport 53"))
        self.assertLess(policy.index("ip daddr {"),policy.index("udp dport 53"))
        self.assertLess(policy.index("ip daddr 8.8.8.8 counter drop"),policy.index("tcp dport { 80, 443 }"))
        self.assertNotIn("flush ruleset",policy)

    def test_reject_invalid_inputs(self):
        for uid in (0,-1,True,"1234",4294967295):
            with self.assertRaises(ValueError):
                module.render(uid,"8.8.8.8","9.9.9.9")
        for resolver in ("127.0.0.53","169.254.169.254","192.0.0.9","9.9.9.9","::1","8.8.8.8; drop"):
            with self.assertRaises(ValueError):
                module.render(1234,resolver,"9.9.9.9")
        with self.assertRaises(ValueError):
            module.render(1234,"8.8.8.8","10.0.0.1")
        with self.assertRaises(ValueError):
            module.render(1234,"8.8.8.8","9.9.9.9",["8.8.8.0/24"])
