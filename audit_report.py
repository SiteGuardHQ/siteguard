"""Build plain-text recommendations from offline audit results."""
from website_audit import assess
from customer_audits import clean_result

ACTIONS = {
    "page_title": ("SEO", "Add a descriptive page title."),
    "meta_description": ("SEO", "Add a relevant meta description."),
    "canonical": ("SEO", "Review the preferred canonical URL."),
    "viewport": ("Mobile", "Review responsive layout and viewport settings."),
    "hsts_present": ("Security", "Review HTTPS readiness before enabling HSTS."),
    "csp_present": ("Security", "Design and test a suitable Content Security Policy."),
    "nosniff_present": ("Security", "Review X-Content-Type-Options: nosniff."),
}

def build_report(html, headers):
    return report_from_assessment(assess(html, headers))


def report_from_assessment(result):
    result = clean_result({'state': 'assessed', 'assessment': result})['assessment']
    recommendations = []
    if result["discovery"]["possible_noindex"]:
        recommendations.append({"priority": "review_first", "category": "Discovery",
                                "action": "Check whether detected indexing restrictions are intentional."})
    for key, (category, action) in ACTIONS.items():
        if not result["checks"][key]:
            recommendations.append({"priority": "review", "category": category, "action": action})
    if not result["discovery"]["jsonld_tag_present"]:
        recommendations.append({"priority": "optional", "category": "Discovery",
                                "action": "Consider relevant, accurate structured data where appropriate."})
    return {"assessment": result, "recommendations": recommendations,
            "limitations": "Presence checks only; not a security certification, indexing test or ranking prediction."}

def render_text(report):
    assessment = report["assessment"]
    lines = ["SiteGuardHQ | Offline website assessment",
             f"Indicators present: {assessment['passed']}/{assessment['total']}",
             report["limitations"], "", "Recommended actions:"]
    lines.extend(f"- [{item['priority']}] {item['category']}: {item['action']}"
                 for item in report["recommendations"])
    if not report["recommendations"]:
        lines.append("- No recommendations from these limited checks.")
    return "\n".join(lines) + "\n"


def report_from_saved_audit(entry):
    """Build a report from validated stored indicators, without network access."""
    result = clean_result(entry)
    if result["state"] == "unavailable":
        return {"state": "unavailable", "assessment": None, "recommendations": [],
                "limitations": "Assessment unavailable; no conclusions can be drawn."}
    return {"state": "assessed", **report_from_assessment(result["assessment"])}
