import unittest
from audit_report import build_report, render_text, report_from_saved_audit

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

    def test_complete_indicators(self):
        html = '<head><title>Example</title><meta name="description" content="Example"><meta name="viewport" content="width=device-width"><link rel="canonical" href="/"><script type="application/ld+json">{}</script></head>'
        report = build_report(html, {"Strict-Transport-Security": "max-age=60", "Content-Security-Policy": "default-src 'self'", "X-Content-Type-Options": "nosniff"})
        self.assertEqual(report["assessment"]["passed"], 7)
        self.assertEqual(report["recommendations"], [])
        self.assertIn("No recommendations", render_text(report))

    def test_saved_audit_recalculates_score_and_strips_extra_data(self):
        original = build_report("", {})
        assessment = dict(original["assessment"], passed=99, presence_score=100, private="PRIVATE_SENTINEL")
        saved = report_from_saved_audit({"state": "assessed", "assessment": assessment})
        self.assertEqual(saved["state"], "assessed")
        self.assertEqual(saved["assessment"], original["assessment"])
        self.assertEqual(saved["recommendations"], original["recommendations"])
        self.assertNotIn("PRIVATE_SENTINEL", str(saved))

    def test_unavailable_audit_has_no_conclusions(self):
        report = report_from_saved_audit({"state": "unavailable"})
        self.assertIsNone(report["assessment"])
        self.assertEqual(report["recommendations"], [])
        self.assertEqual(report["state"], "unavailable")

    def test_invalid_saved_indicators_rejected(self):
        assessment = build_report("", {})["assessment"]
        assessment["checks"]["page_title"] = 1
        with self.assertRaises(ValueError):
            report_from_saved_audit({"state": "assessed", "assessment": assessment})

    def test_header_indexing_restriction_prioritized(self):
        report = build_report("", {"X-Robots-Tag": "noindex"})
        self.assertEqual(report["recommendations"][0]["priority"], "review_first")
        self.assertEqual(report["recommendations"][-1]["priority"], "optional")
