import unittest
from website_audit import assess, MAX_HTML

class WebsiteAuditTests(unittest.TestCase):
    def test_complete(self):
        result = assess('<head><title>Example</title><meta name="description" content="Example"><meta name="viewport" content="width=device-width"><link rel="canonical" href="https://example.com/"></head>', {"Strict-Transport-Security": "max-age=3600", "Content-Security-Policy": "default-src 'self'", "X-Content-Type-Options": "nosniff"})
        self.assertEqual(result["presence_score"], 100)
        self.assertEqual(result["passed"], 7)

    def test_empty(self):
        self.assertEqual(assess("", {})["presence_score"], 0)

    def test_blank_and_body_metadata(self):
        result = assess('<head><title> </title><meta name="description" content=" "><link rel="canonical"></head><body><title>Ignored</title></body>', {"Content-Security-Policy": " "})
        self.assertEqual(result["passed"], 0)

    def test_case_insensitive(self):
        result = assess('<HEAD><TITLE>Test</TITLE><META NAME="DESCRIPTION" CONTENT="x"></HEAD>', {"X-CONTENT-TYPE-OPTIONS": "NoSniff"})
        self.assertEqual(result["passed"], 3)

    def test_limits(self):
        with self.assertRaises(ValueError):
            assess("x" * (MAX_HTML + 1), {})
        with self.assertRaises(ValueError):
            assess("", {"x": "x" * 8193})

    def test_no_external_fetch(self):
        result = assess('<head><link rel="canonical" href="http://127.0.0.1/"></head>', {})
        self.assertTrue(result["checks"]["canonical"])
        self.assertEqual(result["passed"], 1)

    def test_discovery_signals(self):
        result = assess('<head><script type="application/ld+json">{}</script><meta name="robots" content="noindex, follow"></head>', {})
        self.assertEqual(result["discovery"], {"jsonld_tag_present": True, "possible_noindex": True})
        self.assertEqual(result["passed"], 0)

    def test_header_directive(self):
        self.assertTrue(assess("", {"X-Robots-Tag": "googlebot: noindex"})["discovery"]["possible_noindex"])
        self.assertFalse(assess("", {})["discovery"]["possible_noindex"])
