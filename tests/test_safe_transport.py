import socket
import unittest
from unittest.mock import patch
from safe_transport import public_address, resolve_public

class SafeTransportTests(unittest.TestCase):
    def test_address_policy(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "100.64.0.1", "::1", "fc00::1", "::ffff:8.8.8.8", "224.0.0.1", "64:ff9b::a00:1"):
            with self.subTest(ip=ip):
                self.assertFalse(public_address(ip))
        self.assertTrue(public_address("8.8.8.8"))

    def test_mixed_dns(self):
        public = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        private = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))
        with patch("safe_transport.socket.getaddrinfo", return_value=[public, private]):
            with self.assertRaises(ValueError):
                resolve_public("example.com", 443)
        with patch("safe_transport.socket.getaddrinfo", return_value=[public]):
            self.assertEqual(resolve_public("example.com", 443), public)


    def test_total_timeout(self):
        import subprocess
        from safe_transport import check_public_url
        with patch("safe_transport.subprocess.run", side_effect=subprocess.TimeoutExpired("check", 5)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                check_public_url("https://example.com")
            self.assertEqual(run.call_args.kwargs["timeout"], 5)
            self.assertTrue(run.call_args.kwargs["check"])

    def test_subprocess_result(self):
        from safe_transport import check_public_url
        with patch("safe_transport.subprocess.run") as run:
            run.return_value.stdout = '{"healthy": true, "status": 200}'
            self.assertEqual(check_public_url("https://example.com")["status"], 200)
