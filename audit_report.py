"""Build plain-text recommendations from offline audit results."""
from website_audit import assess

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
    result = assess(html, headers)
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
