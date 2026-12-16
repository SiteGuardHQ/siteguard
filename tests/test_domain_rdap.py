import unittest
from unittest.mock import patch, Mock
from domain_rdap import lookup

class DomainRDAPTests(unittest.TestCase):
    @patch("domain_rdap.socket.getaddrinfo")
    def test_invalid_and_unsupported(self,dns):
        for domain in ("example.invalid","https://example.com","example.com/other","a..com","127.0.0.1"):
            self.assertIsNone(lookup(domain))
        dns.assert_not_called()

    @patch("domain_rdap.http.client.HTTPSConnection")
    @patch("domain_rdap.socket.getaddrinfo")
    def test_private_address(self,dns,https):
        dns.return_value = [(2,1,6,"",("127.0.0.1",443))]
        self.assertIsNone(lookup("example.com"))
        https.assert_not_called()

    @patch("domain_rdap.http.client.HTTPSConnection")
    @patch("domain_rdap.socket.getaddrinfo")
    def test_redirect(self,dns,https):
        dns.return_value = [(2,1,6,"",("8.8.8.8",443))]
        conn = https.return_value
        conn.getresponse.return_value.status = 302
        self.assertIsNone(lookup("example.com"))
        conn.request.assert_called_once()
        conn.close.assert_called_once()

    @patch("domain_rdap.socket.getaddrinfo")
    def test_uk_registry(self,dns):
        dns.return_value = []
        for domain in ("example.uk","example.co.uk","example.org.uk","example.me.uk"):
            dns.reset_mock()
            self.assertIsNone(lookup(domain))
            dns.assert_called_once_with("rdap.nominet.uk",443,2,1)
