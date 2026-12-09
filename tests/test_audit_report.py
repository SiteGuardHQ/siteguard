import unittest
from audit_report import build_report, render_text

class AuditReportTests(unittest.TestCase):
    def test_prioritizes_indexing_review(self):
        report = build_report('<head><meta name="robots" content="noindex"></head>', {})
        self.assertEqual(report["recommendations"][0]["priority"], "review_first")
        self.assertEqual(report["assessment"]["passed"], 0)

    def test_missing_indicators(self):
        report = build_report("", {})
        self.assertEqual(len(report["recommendations"]), 8)
        self.assertIn("0/7", render_text(report))

    def test_no_raw_input_in_report(self):
        report = build_report("<head><title>PRIVATE_SENTINEL</title></head>", {})
        self.assertNotIn("PRIVATE_SENTINEL", render_text(report))
