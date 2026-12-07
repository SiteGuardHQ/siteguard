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

    def test_special_use_and_invalid_addresses(self):
        for address in ("192.0.0.9", "192.0.2.1", "198.18.0.1", "240.0.0.1", "bad", "64:ff9b:1::1"):
            with self.subTest(address=address):
                self.assertFalse(public_address(address))

    def test_ipv4_only_pilot(self):
        v6 = (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2606:4700:4700::1111", 443, 0, 0))
        v4 = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
        with patch("safe_transport.socket.getaddrinfo", return_value=[v6]):
            with self.assertRaises(ValueError):
                resolve_public("example.com", 443)
        with patch("safe_transport.socket.getaddrinfo", return_value=[v6, v4]):
            self.assertEqual(resolve_public("example.com", 443), v4)
        private_v6 = (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::1", 443, 0, 0))
        with patch("safe_transport.socket.getaddrinfo", return_value=[v4, private_v6]):
            with self.assertRaises(ValueError):
                resolve_public("example.com", 443)

    def test_reconnect_blocked(self):
        from safe_transport import PinnedHTTPConnection
        with patch("socket.create_connection") as connect:
            with self.assertRaises(OSError):
                PinnedHTTPConnection("example.com", 443).connect()
            connect.assert_not_called()

    def test_subprocess_environment_is_minimal(self):
        from safe_transport import check_public_url
        with patch.dict("os.environ", {"SITEGUARD_API_TOKEN": "test-secret", "HTTPS_PROXY": "http://proxy.example", "PYTHONPATH": "/tmp/example"}):
            with patch("safe_transport.subprocess.run") as run:
                run.return_value.stdout = '{"status": 200}'
                check_public_url("https://example.com")
                env = run.call_args.kwargs["env"]
                self.assertEqual(set(env), {"PATH", "LANG"})
                self.assertIn("-E", run.call_args.args[0])
                self.assertIn("-s", run.call_args.args[0])

    def test_invalid_timeout(self):
        from safe_transport import check_public_url
        with patch("safe_transport.subprocess.run") as run:
            for timeout in (0, -1, 31, float("nan"), float("inf"), True, "5"):
                with self.subTest(timeout=timeout):
                    with self.assertRaises(ValueError):
                        check_public_url("https://example.com", timeout)
            run.assert_not_called()

    def test_pinned_head_does_not_follow_redirect(self):
        from safe_transport import _check_public_url
        address = ("8.8.8.8", 80)
        with patch("safe_transport.resolve_public", return_value=(socket.AF_INET, socket.SOCK_STREAM, 6, "", address)) as resolve:
            with patch("safe_transport.socket.socket") as sock, patch("safe_transport.PinnedHTTPConnection") as connection:
                connection.return_value.getresponse.return_value.status = 302
                result = _check_public_url("http://example.com/")
                resolve.assert_called_once_with("example.com", 80)
                sock.return_value.connect.assert_called_once_with(address)
                connection.return_value.request.assert_called_once_with("HEAD", "/", headers={"User-Agent": "SiteGuard/0.1", "Connection": "close"})
                self.assertFalse(result["redirect_followed"])
                self.assertFalse(result["healthy"])
                self.assertEqual(result["status"], 302)

    def test_certificate_expiry_thresholds(self):
        from datetime import datetime, timezone
        from safe_transport import certificate_details
        cert = {"notAfter": "Jan 31 00:00:00 2027 GMT"}
        for day, expected, remaining in ((1, "warning", 30), (2, "warning", 29)):
            now = datetime(2027, 1, day, tzinfo=timezone.utc)
            result = certificate_details(cert, now)
            self.assertEqual(result["status"], expected)
            self.assertEqual(result["days_remaining"], remaining)
            self.assertEqual(result["expires_at"], "2027-01-31T00:00:00+00:00")
        self.assertEqual(certificate_details(cert, datetime(2026,12,31,tzinfo=timezone.utc))["status"], "valid")
        self.assertEqual(certificate_details(cert, datetime(2027,2,1,tzinfo=timezone.utc))["status"], "error")

    def test_tls_uses_pinned_socket_and_hostname(self):
        import ssl
        from safe_transport import _check_public_url
        address = ("8.8.8.8", 443)
        with patch("safe_transport.resolve_public", return_value=(socket.AF_INET, socket.SOCK_STREAM, 6, "", address)):
            with patch("safe_transport.socket.socket") as sock, patch("safe_transport.PinnedHTTPConnection") as connection, patch("safe_transport.ssl.create_default_context") as context:
                tls = context.return_value.wrap_socket.return_value
                tls.getpeercert.return_value = {"notAfter":"Jan 31 00:00:00 2027 GMT"}
                connection.return_value.getresponse.return_value.status = 200
                result = _check_public_url("https://example.com/")
                sock.return_value.connect.assert_called_once_with(address)
                context.return_value.wrap_socket.assert_called_once_with(sock.return_value, server_hostname="example.com")
                tls.getpeercert.assert_called_once_with()
                self.assertIn("expires_at", result["certificate"])
                context.return_value.wrap_socket.side_effect = ssl.SSLCertVerificationError("private diagnostic")
                result = _check_public_url("https://example.com/")
                self.assertFalse(result["healthy"])
                self.assertIsNone(result["status"])
                self.assertEqual(result["certificate"]["status"],"error")
                self.assertNotIn("private diagnostic",str(result))
