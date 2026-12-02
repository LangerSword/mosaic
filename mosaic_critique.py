"""Mosaic Critique: a design-specific text critique.

This is deliberately not a visual QA tool. It reads a local source string and
checks the things that can be known from text: generic copy, heading structure,
token discipline, focus/reduced-motion paths and the content-slot contract.
A browser screenshot and a human eye still decide whether the result is accurate.
"""
from __future__ import annotations

import re
from pathlib import Path

try:
    from .mosaic_audit import TEXT_SUFFIXES, audit_source
except ImportError:  # standalone CLI / tests
    from mosaic_audit import TEXT_SUFFIXES, audit_source

MAX_CHARS = 300_000


def _path_source(path: str) -> tuple[str | None, str]:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        return None, f"not a file: {p}"
    if p.suffix.lower() not in TEXT_SUFFIXES:
        return None, f"unsupported text suffix: {p.suffix or '<none>'}"
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:MAX_CHARS], str(p)
    except OSError as exc:
        return None, f"read failed: {exc}"


def _unique_count(source: str, pattern: str) -> int:
    values = {match.strip().lower() for match in re.findall(pattern, source, re.I | re.M)}
    return len(values)


# --- Scan test and house-style checks --------------------------------------
# A real Mosaic-built portfolio was read as "an AI template": readers recognised
# the style before the person. These checks look for that failure in text.

# Section names a visitor already knows how to scan.
PLAIN_SECTIONS = re.compile(
    r"^\s*(experience|work|projects?|open source|about( me)?|contact|writing|blog|skills|"
    r"education|publications|talks|resume|cv|services|pricing|features|faq|docs?|team)\s*\.?\s*$", re.I)
# Mosaic's own vocabulary used as section names: reads as a design system talking.
INVENTED_LABELS = re.compile(
    r"\b(specimen|signal|index|ledger|field|method|programme|dossier|chapter|manifest|colophon|"
    r"almanac|atlas|observatory|transmission|dispatch)\b", re.I)
# Signatures of the current "tasteful AI portfolio" house style.
HOUSE_SIGNATURES = {
    "accent period after a name": r"<span[^>]*class=\"[^\"]*\b(dot|accent|period)\b[^\"]*\"[^>]*>\s*\.\s*</span>",
    "figure/catalog labels": r"\bFIG\.?\s*\d+|\bNo\.\s*\d+\b|\b\d+\s+(PINNED|SELECTED|ITEMS?)\b",
    "zero-padded section serials": r">\s*0\d\s+[A-Z][A-Z ]{3,}\s*<",
    "mono uppercase micro-labels": r"text-transform\s*:\s*uppercase",
}
ORNAMENTS = re.compile(
    r"\b(ascii|grain|noise|doodle|magnetic|peek|marquee|glass|blob|particles?|cursor-follow|scanline)\b", re.I)
DATED_CLAIM = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+20\d\d\b|\b20\d\d\s*[–-]\s*(20\d\d|present)\b",
    re.I)
PROOF_LINK = re.compile(r"href=\"https?://(?:github\.com|gitlab\.com|arxiv\.org|doi\.org|[\w.-]+/(?:pull|issues|commit)/)", re.I)


def _headings(source: str) -> list[str]:
    raw = re.findall(r"<h2\b[^>]*>(.*?)</h2>", source, re.I | re.S)
    return [re.sub(r"<[^>]+>|\s+", " ", h).strip() for h in raw if h.strip()]


def scan_checks(source: str) -> dict:
    """What a visitor scanning for 10 seconds would or would not find."""
    heads = _headings(source)
    plain = [h for h in heads if PLAIN_SECTIONS.match(h)]
    invented = [h for h in heads if INVENTED_LABELS.search(h) or (h and not PLAIN_SECTIONS.match(h))]
    signatures = [name for name, pat in HOUSE_SIGNATURES.items()
                  if len(re.findall(pat, source, re.I)) >= (3 if "uppercase" in pat else 1)]
    ornaments = sorted({m.lower() for m in ORNAMENTS.findall(source)})
    # "Near the top" means near the top of what a visitor sees: built pages often
    # start with a large inline <style>, so measure from <body>, not byte 0.
    body_at = source.lower().find("<body")
    body = source[body_at:] if body_at >= 0 else source
    head = body[: max(2000, len(body) // 3)]
    return {
        "headings": heads,
        "plain_sections": plain,
        "invented_sections": invented,
        "house_signatures": signatures,
        "ornaments": ornaments,
        "dated_claims": len(DATED_CLAIM.findall(source)) + len(re.findall(r'data-slot="date"', source)),
        "proof_link_early": bool(PROOF_LINK.search(head) or re.search(r'data-slot="proof-link"', head)),
    }


def critique_source(source: str, brief: str = "", label: str = "<source>") -> dict:
    source = source[:MAX_CHARS]
    audit = audit_source(source, label=label)
    findings = []
    strengths = []

    def add(rule: str, note: str, fix: str, sample: str = "") -> None:
        findings.append({"rule": rule, "note": note, "fix": fix, "sample": sample[:180]})

    if re.search(r"\b(seamless|unlock|empower|revolutionary|next[ -]generation|world[ -]class|cutting[ -]edge|game[ -]changing|effortless|supercharge)\b", source, re.I):
        add("generic-copy", "Generic product copy is doing the work of a specific claim.",
            "Replace it with the product's actual action, object and evidence.", "")
    else:
        strengths.append("Avoids generic product copy")

    if re.search(r"<h1[^>]*>[^<]*(portfolio for|who needs|that needs|for a [^<]{0,40} who)", source, re.I):
        add("prompt-leak", "The headline repeats the brief instead of addressing a visitor.",
            "Write a client-facing headline; keep the brief in the content contract, not the h1.", "")
    else:
        strengths.append("Headline is not the raw brief")

    if len(re.findall(r"<h1\b", source, re.I)) > 1:
        add("heading-count", "More than one h1 makes the page hierarchy ambiguous.",
            "Keep one h1; use h2/h3 for sections.", "")
    elif source.strip():
        strengths.append("Keeps one primary heading")

    if "focus-visible" not in source and "<button" in source:
        add("no-focus-visible", "Interactive elements have no explicit focus-visible treatment.",
            "Add a visible focus ring and verify it against the actual ground colour.", "")
    elif "focus-visible" in source:
        strengths.append("Has a focus-visible path")

    if "<html" in source and "data-slot" not in source:
        add("no-slot-contract", "The page has no content-slot contract.",
            "Mark editable content slots so the design can be filled with real content without guessing.", "")
    elif "data-slot" in source:
        strengths.append("Has a visible content contract")

    if "prefers-reduced-motion" in source:
        strengths.append("Has a reduced-motion path")
    if "--" in source and re.search(r":root\s*\{", source):
        strengths.append("Uses named colour tokens")

    radius_values = _unique_count(source, r"border-radius\s*:\s*([^;}]+)")
    if radius_values > 3:
        add("radius-noise", f"{radius_values} distinct radius values are in play.",
            "Use one radius token per object family.", f"{radius_values} values")
    font_values = _unique_count(source, r"font-family\s*:\s*([^;}]+)")
    if font_values > 3:
        add("font-noise", f"{font_values} font-family declarations compete.",
            "Use one display face, one body face and one utility face.", f"{font_values} families")

    scan = scan_checks(source)
    if len(scan["house_signatures"]) >= 2:
        add("house-style", "The page wears the current AI-portfolio house style: "
            + ", ".join(scan["house_signatures"]) + ". Readers recognise the style before the person.",
            "Remove the signatures; keep at most one, and only if it carries meaning.",
            "; ".join(scan["house_signatures"]))
    if len(scan["ornaments"]) >= 3:
        add("ornament-stack", f"{len(scan['ornaments'])} decorative systems at once: "
            + ", ".join(scan["ornaments"]) + ".",
            "Keep one decorative system that says something about the subject; cut the rest.",
            ", ".join(scan["ornaments"]))
    if scan["headings"] and len(scan["invented_sections"]) > len(scan["plain_sections"]):
        add("invented-labels", "Most section names are invented vocabulary ("
            + ", ".join(scan["invented_sections"][:4]) + ") instead of names a visitor scans for.",
            "Use plain names: experience, projects, open source, writing, about, contact.",
            ", ".join(scan["invented_sections"][:4]))
    if "<html" in source or scan["headings"]:
        missing = []
        if len(scan["plain_sections"]) < 2:
            missing.append("recognisable sections")
        if scan["dated_claims"] == 0:
            missing.append("dated claims")
        if not scan["proof_link_early"]:
            missing.append("a proof link near the top")
        if len(missing) >= 2:
            add("no-scan-path", "A 10-second scan finds no " + " and no ".join(missing) + ".",
                "Lead with who, what you did (with dates) and one link someone else can verify.",
                ", ".join(missing))
        elif not missing:
            strengths.append("Passes the 10-second scan: plain sections, dated claims, early proof")

    # Existing generic-pattern audit remains useful; keep its findings separate.
    audit_findings = audit.get("findings", []) if audit.get("ok") else []
    score = max(0, round(100 - 9 * len(audit_findings) - 6 * len(findings)))
    if score >= 90:
        verdict = "pass"
    elif score >= 70:
        verdict = "revise"
    else:
        verdict = "reject"
    return {
        "ok": True,
        "label": label,
        "brief": brief.strip()[:2000],
        "score": score,
        "verdict": verdict,
        "findings": findings,
        "finding_count": len(findings),
        "audit_findings": audit_findings,
        "strengths": list(dict.fromkeys(strengths)),
        "scan": scan,
        "next_actions": [
            "Replace every data-slot with supplied content.",
            "Run a real browser pass at 1440x900 and 390x844.",
            "Check focus, keyboard and reduced-motion paths.",
            "Compare the rendered silhouette against the chosen concept; do not judge from source alone.",
        ],
        "note": "Heuristic text critique only. It cannot prove visual accuracy, contrast or motion quality.",
    }


def critique_path(path: str, brief: str = "") -> dict:
    source, label = _path_source(path)
    if source is None:
        return {"ok": False, "error": label}
    return critique_source(source, brief, label)