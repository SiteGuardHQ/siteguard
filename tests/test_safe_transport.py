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
