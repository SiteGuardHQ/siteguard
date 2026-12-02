import unittest
from unittest.mock import patch
from ssl_monitor import check_certificate

class CertificateTests(unittest.TestCase):
    def test_http_skipped(self):
        self.assertEqual(check_certificate("http://example.com")["status"], "not_applicable")

    @patch("ssl_monitor.socket.create_connection", side_effect=OSError("offline"))
    def test_connection_failure(self, connect):
        self.assertEqual(check_certificate("https://example.com")["status"], "error")

    @patch("ssl_monitor.ssl.create_default_context")
    @patch("ssl_monitor.socket.create_connection")
    def test_certificate(self, connect, context):
        tls = context.return_value.wrap_socket.return_value.__enter__.return_value
        tls.getpeercert.return_value = {"notAfter": "Jan  1 00:00:00 2099 GMT"}
        self.assertEqual(check_certificate("https://example.com")["status"], "valid")
