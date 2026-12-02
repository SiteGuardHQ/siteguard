import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from siteguard import check

class CheckTests(unittest.TestCase):
    @patch("siteguard.urlopen")
    def test_success(self, request):
        request.return_value.__enter__.return_value.status = 200
        self.assertTrue(check("https://example.com")["healthy"])

    @patch("siteguard.urlopen")
    def test_http_error(self, request):
        request.side_effect = HTTPError("https://example.com", 503, "Unavailable", {}, None)
        result = check("https://example.com")
        self.assertEqual(result["status"], 503)
        self.assertFalse(result["healthy"])

    @patch("siteguard.urlopen")
    def test_network_error(self, request):
        request.side_effect = URLError("offline")
        self.assertFalse(check("https://example.com")["healthy"])
