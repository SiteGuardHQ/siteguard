import tempfile
import unittest
from pathlib import Path
from accounts import create_account
from sessions import create_session
from customer_sites import add_site, list_sites, remove_site, normalize_url, MAX_SITES

class CustomerSitesTests(unittest.TestCase):
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"
            a = create_session(path, create_account(path, "a@example.com", "long test password"))
            b = create_session(path, create_account(path, "b@example.com", "long test password"))
            site = add_site(path, a, "https://example.com")
            self.assertEqual(list_sites(path, b), [])
            self.assertFalse(remove_site(path, b, site))
            for i in range(MAX_SITES-1):
                add_site(path, a, f"https://example.com/{i}")
            with self.assertRaises(ValueError):
                add_site(path, a, "https://example.org")
            self.assertTrue(remove_site(path, a, site))
            with self.assertRaises(PermissionError):
                list_sites(path, None)

    def test_invalid_urls(self):
        for url in ("file:///etc/passwd", "http://127.0.0.1", "http://[::1]", "http://localhost", "http://a.local", "https://user@example.com", "https://example.com:8080"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_url(url)

    def test_strict_hostname_validation(self):
        for url in ("https://a..com", "https://-a.com", "https://a-.com", "https://a_b.com", "https://example.com..", "http://127.1", "https://a.onion", "https://router.home.arpa", "https://example.com/%zz", "https://example.com/é"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_url(url)
        self.assertEqual(normalize_url("https://EXAMPLE.COM.:443/a%20b"), "https://example.com/a%20b")
        self.assertEqual(normalize_url("https://bücher.de"), "https://xn--bcher-kva.de/")
