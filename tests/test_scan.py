"""Mosaic must reward pages a visitor can scan, not pages that use Mosaic's words.

Regression for a real failure: a portfolio built with Mosaic read as a generic
AI template ("FIG. 01 / LIVE INDEX", "the specimen follows the row", a colored
period after the name, mono-uppercase labels everywhere). The score rewarded
the words "specimen", "signal" and "ascii" as originality and proof.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mosaic_critique import critique_source  # noqa: E402
from mosaic_score import score_source  # noqa: E402

CSS = """<style>
:root { --ink: #111; --paper: #f1eee6; }
a:focus-visible { outline: 2px solid var(--ink); }
@media (prefers-reduced-motion: reduce) { * { animation: none; } }
%s
</style>"""

TROPE = """<html><head>""" + CSS % """
.status, .kicker, .nav a, .meta, .fig { font-family: var(--mono); text-transform: uppercase; letter-spacing: .08em; }
.grain { background: url(grain.png); } .ascii-sky {} .bg-doodle {} .magnetic {} .peek {}
""" + """</head><body data-slot="page">
<header><a class="brand">lakshaya<span class="dot">.</span></a></header>
<section><p class="status">+ open to internships</p>
<h1><span>lakshaya</span><span>sharma<span class="dot">.</span></span></h1>
<p>i build harnesses. the systems around the model.</p>
<div class="fig">FIG. 01 / LIVE INDEX</div><div class="meta">6 PINNED / 0 SELECTED</div>
<span class="kicker">01 RACE WEEKENDS</span><span class="kicker">02 LINUX</span></section>
<section><span class="kicker">selected work</span><h2>work that runs.</h2>
<p>filter the index by domain; the specimen follows the row.</p></section>
<section><h2>the signal.</h2></section>
<section><h2>a working method.</h2></section>
<section><h2>say hello.</h2></section>
<div class="ascii-sky"></div><div class="grain"></div><div class="bg-doodle"></div><div class="peek">boop</div>
</body></html>"""

PLAIN = """<html><head>""" + CSS % "" + """</head><body data-slot="page">
<header><a class="brand">lakshaya sharma</a></header>
<section><h1>lakshaya sharma</h1>
<p>i build harnesses and evals for ai agents.</p>
<ol><li><a href="https://github.com/NousResearch/hermes-agent/pull/123">hermes-agent: tty plugin</a> merged nov 2026</li></ol>
<a class="btn" href="#experience">experience</a></section>
<section id="experience"><h2>experience</h2>
<h3>Hush Networks</h3><p>open source developer intern, Apr 2026 – Aug 2026</p></section>
<section><h2>open source</h2></section>
<section><h2>projects</h2></section>
<section><h2>about</h2></section>
<section><h2>contact</h2></section>
</body></html>"""


def rules(source: str) -> set[str]:
    return {f["rule"] for f in critique_source(source)["findings"]}


class ScanTests(unittest.TestCase):
    def test_trope_page_is_flagged_for_house_style(self) -> None:
        found = rules(TROPE)
        self.assertIn("house-style", found)
        self.assertIn("ornament-stack", found)
        self.assertIn("invented-labels", found)

    def test_trope_page_fails_the_scan_test(self) -> None:
        self.assertIn("no-scan-path", rules(TROPE))

    def test_plain_proof_first_page_passes_these_checks(self) -> None:
        found = rules(PLAIN)
        for rule in ("house-style", "ornament-stack", "invented-labels", "no-scan-path"):
            self.assertNotIn(rule, found, rule)

    def test_plain_page_outscores_the_trope_page(self) -> None:
        self.assertGreater(score_source(PLAIN)["overall"], score_source(TROPE)["overall"])

    def test_vocabulary_is_not_originality_or_proof(self) -> None:
        base = PLAIN.replace("<p>i build", "<p>the specimen follows the signal; ascii programme. i build")
        a, b = score_source(PLAIN), score_source(base)
        self.assertLessEqual(b["scores"]["creativity"], a["scores"]["creativity"])
        self.assertLessEqual(b["scores"]["originality"], a["scores"]["originality"])

    def test_early_proof_is_measured_from_the_body_not_the_inline_css(self) -> None:
        bloated = PLAIN.replace("</style>", "/*" + "x" * 60000 + "*/</style>")
        self.assertTrue(score_source(bloated)["evidence"]["proof_or_provenance"])

    def test_a_real_proof_link_counts_as_proof(self) -> None:
        self.assertTrue(score_source(PLAIN)["evidence"]["proof_or_provenance"])
        no_link = PLAIN.replace("https://github.com/NousResearch/hermes-agent/pull/123", "#")
        self.assertFalse(score_source(no_link)["evidence"]["proof_or_provenance"])


if __name__ == "__main__":
    unittest.main()
