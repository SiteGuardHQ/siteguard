"""Offline, bounded HTML and HTTP-header assessment. Never performs network I/O."""
from html.parser import HTMLParser
from collections.abc import Mapping

MAX_HTML = 256_000

class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_title = False
        self.title = False
        self.meta = set()
        self.canonical = False
        self.jsonld = False
        self.robots = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "head":
            self.in_head = True
        if not self.in_head:
            return
        if tag == "title":
            self.in_title = True
        if tag == "script" and (attrs.get("type") or "").strip().lower() == "application/ld+json":
            self.jsonld = True
        if tag == "meta" and (attrs.get("name") or "").strip().lower() in {"robots", "googlebot", "bingbot", "oai-searchbot"}:
            self.robots.append((attrs.get("content") or "").lower())
        if tag == "meta" and (attrs.get("content") or "").strip():
            self.meta.add((attrs.get("name") or "").strip().lower())
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonical |= bool((attrs.get("href") or "").strip())

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "head":
            self.in_head = self.in_title = False

    def handle_data(self, data):
        if self.in_title and data.strip():
            self.title = True


def assess(html: str, headers: Mapping[str, str]) -> dict:
    """Check presence only; not policy validity, security or search ranking."""
    if not isinstance(html, str) or len(html) > MAX_HTML:
        raise ValueError("HTML exceeds input limit or is not text")
    if len(headers) > 128:
        raise ValueError("Too many headers")
    normalized = {}
    for name, value in headers.items():
        if not isinstance(name, str) or not isinstance(value, str) or len(name) > 256 or len(value) > 8192:
            raise ValueError("Invalid header input")
        normalized[name.lower().strip()] = value.strip()
    parser = PageMetadata()
    parser.feed(html)
    parser.close()
    checks = {
        "page_title": parser.title,
        "meta_description": "description" in parser.meta,
        "canonical": parser.canonical,
        "viewport": "viewport" in parser.meta,
        "hsts_present": bool(normalized.get("strict-transport-security")),
        "csp_present": bool(normalized.get("content-security-policy")),
        "nosniff_present": normalized.get("x-content-type-options", "").lower() == "nosniff",
    }
    directives = parser.robots + [normalized.get("x-robots-tag", "").lower()]
    import re
    discovery = {"jsonld_tag_present": parser.jsonld,
                 "possible_noindex": any(re.search(r"\b(?:noindex|none)\b", value) for value in directives)}
    passed = sum(checks.values())
    return {"discovery": discovery, "checks": checks, "passed": passed, "total": len(checks),
            "presence_score": round(100 * passed / len(checks))}
