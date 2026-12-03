import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from mosaic_data import MOODS
from mosaic_design import _tokens
from mosaic_forge import KINDS
from mosaic_tools import (TOOL_SPECS, h_audit, h_components, h_critique, h_design, h_forge,
                         h_index, h_invent, h_recipe, h_score, h_stacks, h_study, h_taste, h_visual)
from mosaic_taste import taste_source, _path_source
from mosaic_url_safety import (is_allowed_visual_subresource, is_allowed_visual_url,
                               is_loopback_url, local_page_root)
from mosaic_visual import _data_root, _target


class IndexTests(unittest.TestCase):
    def test_index_has_thirteen_families(self):
        out = json.loads(h_index({}))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["families"]), 13)
        self.assertIn("paper-ink", [f["id"] for f in out["families"]])
        self.assertEqual(len(out["methods"]), 6)

    def test_tool_specs_are_named(self):
        self.assertEqual([s["name"] for s in TOOL_SPECS],
                         ["mosaic_index", "mosaic_study", "mosaic_design", "mosaic_components",
                          "mosaic_stacks", "mosaic_forge", "mosaic_invent", "mosaic_recipe",
                          "mosaic_taste", "mosaic_visual", "mosaic_audit", "mosaic_critique", "mosaic_score"])

    def test_components_filter(self):
        out = json.loads(h_components({"family": "press"}))
        self.assertTrue(out["ok"])
        self.assertGreater(out["count"], 3)
        self.assertTrue(all(c["family"] == "press" for c in out["components"]))
        self.assertIn("hold-to-confirm", [c["id"] for c in out["components"]])


class ForgeTests(unittest.TestCase):
    def test_forge_emits_distinct_files_for_all_stacks(self):
        out = json.loads(h_forge({"kind": "swipe-confirm", "stack": "all", "motion": "gsap"}))
        self.assertTrue(out["ok"])
        paths = [f["path"] for f in out["files"]]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertIn("swipe-confirm.js", paths)
        self.assertIn("index.svelte", paths)
        self.assertIn("index.vue", paths)
        self.assertIn("index.astro", paths)
        self.assertIn("gsap", out["deps"])

    def test_forge_has_no_unresolved_placeholders(self):
        out = json.loads(h_forge({"kind": "paper-plane", "stack": "next", "motion": "gsap"}))
        core = next(f["content"] for f in out["files"] if f["path"].endswith(".js"))
        self.assertIn("customElements.define('mosaic-paper-plane'", core)
        self.assertNotIn("{tag}", core)
        self.assertNotIn("{{", core)
        self.assertIn('"use client"', next(f["content"] for f in out["files"] if f["path"] == "index.tsx"))

    def test_forge_rejects_unknown_target(self):
        with self.assertRaises(ValueError):
            h_forge({"kind": "hold", "stack": "angular"})

    def test_stacks_are_indexed(self):
        out = json.loads(h_stacks({}))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["stacks"]), 6)
        self.assertEqual(len(out["kinds"]), 11)


class InventTests(unittest.TestCase):
    def test_invent_is_deterministic_and_unique(self):
        args = {"brief": "A quiet onboarding for a design tool", "count": 3, "seed": 7}
        one = json.loads(h_invent(args))
        two = json.loads(h_invent(args))
        self.assertEqual(one, two)
        self.assertEqual(len(one["candidates"]), 3)
        self.assertEqual(len({c["id"] for c in one["candidates"]}), 3)
        self.assertEqual(len({c["input"] for c in one["candidates"]}), 3)

    def test_invent_scores_and_forge_kind(self):
        out = json.loads(h_invent({"brief": "A banking app where a transfer feels deliberate", "count": 3}))
        for candidate in out["candidates"]:
            self.assertEqual(set(candidate["scores"]), {"coherence", "legibility", "novelty", "restraint", "fit"})
            self.assertGreaterEqual(candidate["overall"], 0)
            self.assertLessEqual(candidate["overall"], 10)
            self.assertIn(candidate["forge_kind"], KINDS)

    def test_invent_respects_no_hover(self):
        out = json.loads(h_invent({"brief": "A quiet keyboard-first archive", "constraints": "no hover", "count": 3}))
        self.assertTrue(all(c["input"] != "hover" for c in out["candidates"]))

    def test_invent_rejects_short_brief(self):
        with self.assertRaises(ValueError):
            h_invent({"brief": "short"})


class RecipeTests(unittest.TestCase):
    def test_card_brief_picks_cards(self):
        out = json.loads(h_recipe({"brief": "A collectible card deck for a racing game"}))
        self.assertTrue(out["ok"])
        self.assertIn("cards", [m["id"] for m in out["signature_moves"]])
        self.assertIn("--paper", out["tokens"])
        self.assertIn("--display", out["tokens"])
        self.assertIn("face-card", out["component_candidates"])

    def test_agent_brief_picks_loading(self):
        out = json.loads(h_recipe({"brief": "An agent that streams its work while it reads files"}))
        self.assertIn("loading", [m["id"] for m in out["signature_moves"]])

    def test_recipe_is_deterministic(self):
        args = {"brief": "A quiet portfolio for a type designer", "mood": "editorial"}
        self.assertEqual(h_recipe(args), h_recipe(args))

    def test_bad_mood_is_rejected(self):
        with self.assertRaises(ValueError):
            h_recipe({"brief": "A page", "mood": "loud"})

    def test_recipe_has_two_distinct_moves(self):
        out = json.loads(h_recipe({"brief": "A collectible deck for a racing game", "mood": "tactile"}))
        ids = [m["id"] for m in out["signature_moves"]]
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)

    def test_recipe_has_verification(self):
        out = json.loads(h_recipe({"brief": "A tactile pricing page"}))
        self.assertGreaterEqual(len(out["acceptance"]), 6)
        self.assertIn("reduced", " ".join(out["acceptance"]).lower())


class DesignTests(unittest.TestCase):
    brief = "A quiet portfolio for a type designer who needs clients to trust the process"

    def test_design_proposes_distinct_concepts_and_chooses_one(self):
        out = json.loads(h_design({"brief": self.brief}))
        self.assertTrue(out["ok"])
        self.assertEqual(len(out["concepts"]), 3)
        self.assertEqual(len({c["id"] for c in out["concepts"]}), 3)
        self.assertIn(out["chosen"]["id"], {c["id"] for c in out["concepts"]})
        self.assertGreaterEqual(out["chosen"]["scores"]["overall"], 7)
        self.assertIn("--field", out["system"]["tokens"])
        self.assertIn("ink_on_field", out["system"]["contrast"])

    def test_design_is_deterministic(self):
        args = {"brief": self.brief, "audience": "independent studio founders", "seed": 12}
        self.assertEqual(h_design(args), h_design(args))

    def test_reference_observations_are_required_for_principles(self):
        bare = json.loads(h_study({"reference": "https://example.com/reference"}))
        self.assertEqual(bare["status"], "needs_observations")
        self.assertEqual(bare["confidence"], "low")
        studied = json.loads(h_study({
            "reference": {
                "name": "DIA",
                "observations": {
                    "layout": "index and specimen split",
                    "what_works": "the index is the navigation",
                },
            }
        }))
        self.assertEqual(studied["status"], "studied")
        self.assertTrue(studied["principles"])

    def test_page_mode_emits_a_content_contract_not_unresolved_tokens(self):
        out = json.loads(h_design({"brief": self.brief, "mode": "page"}))
        page = out["page"]["files"][0]
        self.assertEqual(page["path"], "index.html")
        self.assertNotIn("{{", page["content"])
        self.assertIn("data-slot", page["content"])
        self.assertIn("--field", page["content"])
        self.assertIn("layout-", page["content"])
        self.assertIn("prefers-reduced-motion", page["content"])

    def test_tokens_meet_text_contrast_for_every_mood(self):
        for mood in MOODS:
            contrast = _tokens(mood, {})["--contrast"]
            self.assertGreaterEqual(contrast["ink_on_field"], 4.5, mood)
            self.assertGreaterEqual(contrast["signal_on_field"], 4.5, mood)
            self.assertGreaterEqual(contrast["signal_on_surface"], 4.5, mood)
            self.assertGreaterEqual(contrast["muted_on_field"], 4.5, mood)

    def test_design_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            h_design({"brief": "short"})
        with self.assertRaises(ValueError):
            h_design({"brief": self.brief, "mode": "magic"})
        with self.assertRaises(ValueError):
            h_design({"brief": self.brief, "mood": "loud"})


class CritiqueTests(unittest.TestCase):
    def test_critique_flags_generic_copy_and_missing_focus(self):
        source = "<html><body><h1>We unlock seamless growth</h1><button>Start</button></body></html>"
        out = json.loads(h_critique({"source": source}))
        self.assertTrue(out["ok"])
        rules = {f["rule"] for f in out["findings"]}
        self.assertIn("generic-copy", rules)
        self.assertIn("no-focus-visible", rules)
        self.assertIn(out["verdict"], {"revise", "reject"})

    def test_critique_passes_the_generated_page(self):
        page = json.loads(h_design({"brief": DesignTests.brief, "mode": "page"}))["page"]["files"][0]["content"]
        out = json.loads(h_critique({"source": page}))
        self.assertEqual(out["verdict"], "pass")
        self.assertNotIn("no-slot-contract", {f["rule"] for f in out["findings"]})


class MaterialTests(unittest.TestCase):
    def test_index_exposes_ascii_and_glass(self):
        out = json.loads(h_index({}))
        ids = {family["id"] for family in out["families"]}
        self.assertIn("ascii", ids)
        self.assertIn("glass", ids)

    def test_ascii_forge_is_interactive_and_has_fallback(self):
        out = json.loads(h_forge({"kind": "ascii-field", "stack": "html", "motion": "css"}))
        js = next(f["content"] for f in out["files"] if f["path"].endswith(".js"))
        self.assertIn("mosaic-ascii-field", js)
        self.assertIn("requestAnimationFrame", js)
        self.assertIn("prefers-reduced-motion", js)
        self.assertIn("IntersectionObserver", js)

    def test_glass_forge_has_a_real_fallback(self):
        out = json.loads(h_forge({"kind": "glass-stack", "stack": "html", "motion": "css"}))
        js = next(f["content"] for f in out["files"] if f["path"].endswith(".js"))
        self.assertIn("backdrop-filter", js)
        self.assertIn("@supports not (backdrop-filter", js)
        self.assertIn("aria-pressed", js)

    def test_new_kinds_keep_pointer_and_reduced_motion_fallbacks(self):
        for kind, tag in (("magnetic-link", "mosaic-magnetic-link"), ("cursor-lens", "mosaic-cursor-lens")):
            out = json.loads(h_forge({"kind": kind, "stack": "html", "motion": "css"}))
            js = next(f["content"] for f in out["files"] if f["path"].endswith(".js"))
            self.assertIn(f"customElements.define('{tag}'", js)
            self.assertIn("prefers-reduced-motion", js)

    def test_download_ring_uses_a_full_circle(self):
        out = json.loads(h_forge({"kind": "download-ring", "stack": "html", "motion": "css"}))
        js = next(f["content"] for f in out["files"] if f["path"].endswith(".js"))
        self.assertIn("calc(var(--p) * 360deg)", js)
        self.assertNotIn("calc(var(--p) * 3.6deg)", js)


class VisualTests(unittest.TestCase):
    def test_target_accepts_a_local_html_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "page.html"
            path.write_text("<h1>Read the room.</h1>", encoding="utf-8")
            url, label = _target(str(path))
            self.assertTrue(url.startswith("file://"))
            self.assertEqual(label, str(path.resolve()))

    def test_target_accepts_loopback_dev_server(self):
        url, label = _target("http://127.0.0.1:4322/")
        self.assertEqual(url, "http://127.0.0.1:4322/")
        self.assertEqual(label, url)

    def test_target_rejects_remote_and_metadata_hosts(self):
        for target in ("https://example.com/", "http://169.254.169.254/latest/meta-data/",
                       "http://localhost.evil.test/", "http://10.0.0.1/"):
            with self.assertRaises(ValueError):
                _target(target)

    def test_visual_url_policy_allows_local_and_blocks_remote_subresources(self):
        self.assertTrue(is_loopback_url("http://localhost:4321/"))
        self.assertTrue(is_loopback_url("https://127.0.0.1:4321/"))
        self.assertTrue(is_allowed_visual_url("file:///tmp/page.html"))
        self.assertTrue(is_allowed_visual_url("data:text/html,<h1>x</h1>"))
        self.assertFalse(is_loopback_url("https://example.com/"))
        self.assertFalse(is_allowed_visual_url("https://cdn.example.com/font.woff2"))
        self.assertFalse(is_allowed_visual_url("http://169.254.169.254/latest/meta-data/"))

    def test_data_root_follows_hermes_home(self):
        with tempfile.TemporaryDirectory() as env_home, tempfile.TemporaryDirectory() as profile_home:
            fake = types.ModuleType("hermes_constants")
            setattr(fake, "get_hermes_home", lambda: profile_home)
            with patch.dict(os.environ, {"HERMES_HOME": env_home}), patch.dict(sys.modules, {"hermes_constants": fake}):
                self.assertEqual(_data_root(), Path(profile_home) / "plugin-data" / "mosaic" / "visual")

    def test_visual_subresources_stay_inside_the_page_folder(self):
        with tempfile.TemporaryDirectory() as site_dir, tempfile.TemporaryDirectory() as outside_dir:
            site = Path(site_dir)
            outside = Path(outside_dir)
            page = site / "index.html"
            page.write_text("<h1>Read the room.</h1>", encoding="utf-8")
            local_css = site / "local.css"
            local_css.write_text(".local { color: #17181a; }", encoding="utf-8")
            outside_css = outside / "outside.css"
            outside_css.write_text(".outside { color: #ff0000; }", encoding="utf-8")

            root = local_page_root(page.as_uri())
            self.assertIsNotNone(root)
            self.assertTrue(is_allowed_visual_subresource(local_css.as_uri(), root))
            self.assertFalse(is_allowed_visual_subresource(outside_css.as_uri(), root))
            self.assertTrue(is_allowed_visual_subresource("data:text/css,.x{}", root))

    def test_visual_tool_description_names_only_local_targets(self):
        spec = next(s for s in TOOL_SPECS if s["name"] == "mosaic_visual")
        self.assertIn("loopback", spec["description"].lower())
        self.assertIn("local .html", spec["description"].lower())
        target = spec["schema"]["properties"]["target"]["description"].lower()
        self.assertIn("local .html", target)
        self.assertIn("loopback", target)
        self.assertNotIn("public http", target)

    def test_taste_reads_only_css_inside_the_page_folder(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            site = root / "site"
            site.mkdir()
            (site / "local.css").write_text(".local { color: #17181a; }", encoding="utf-8")
            (root / "outside.css").write_text(".outside { color: #ff0000; }", encoding="utf-8")
            (site / "index.html").write_text(
                '<link rel="stylesheet" href="local.css">'
                '<link rel="stylesheet" href="../outside.css">'
                '<link rel="stylesheet" href="https://example.com/remote.css">',
                encoding="utf-8",
            )
            source, _ = _path_source(str(site / "index.html"))
            self.assertIsNotNone(source)
            assert source is not None
            self.assertIn(".local", source)
            self.assertNotIn(".outside", source)
            self.assertNotIn(".remote", source)

    def test_target_rejects_non_html(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "notes.txt"
            path.write_text("not a page", encoding="utf-8")
            with self.assertRaises(ValueError):
                _target(str(path))

    def test_visual_requires_one_input(self):
        with self.assertRaises(ValueError):
            h_visual({})
        with self.assertRaises(ValueError):
            h_visual({"target": "https://example.com", "source": "<h1>x</h1>"})


class TasteTests(unittest.TestCase):
    def test_taste_is_deterministic_and_never_a_verdict(self):
        page = json.loads(h_design({"brief": DesignTests.brief, "mode": "page"}))["page"]["files"][0]["content"]
        one = json.loads(h_taste({"source": page, "brief": DesignTests.brief}))
        two = json.loads(h_taste({"source": page, "brief": DesignTests.brief}))
        self.assertEqual(one, two)
        self.assertEqual(set(one["dimensions"]), {"hierarchy", "rhythm", "craft", "restraint", "specificity", "tension", "fit", "originality"})
        self.assertIn(one["confidence"], {"low", "medium"})
        self.assertEqual(one["calibration"]["status"], "unpaired")
        self.assertIn("not a universal", one["calibration"]["note"].lower())

    def test_generic_copy_reduces_specificity_and_originality(self):
        page = json.loads(h_design({"brief": DesignTests.brief, "mode": "page"}))["page"]["files"][0]["content"]
        generic = "<html><body><h1>We unlock seamless growth</h1><p>World-class next-generation platform.</p><button>Start</button></body></html>"
        good = taste_source(page, DesignTests.brief)
        bad = taste_source(generic, "A growth product")
        self.assertGreater(good["dimensions"]["specificity"], bad["dimensions"]["specificity"])
        self.assertGreater(good["dimensions"]["originality"], bad["dimensions"]["originality"])


class ScoreTests(unittest.TestCase):
    def test_score_passes_a_strong_generated_page(self):
        page = json.loads(h_design({"brief": DesignTests.brief, "mode": "page"}))["page"]["files"][0]["content"]
        out = json.loads(h_score({"source": page, "brief": DesignTests.brief}))
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(out["overall"], 8.0)
        self.assertIn(out["verdict"], {"ship", "revise"})
        self.assertFalse(out["blockers"])

    def test_score_rejects_generic_copy_and_missing_states(self):
        source = "<html><body><h1>We unlock seamless growth</h1><button>Start</button></body></html>"
        out = json.loads(h_score({"source": source, "brief": "A quiet archive"}))
        self.assertLess(out["overall"], 8)
        self.assertIn(out["verdict"], {"revise", "reject"})
        self.assertIn("No focus-visible path.", out["blockers"])

    def test_score_accepts_a_path(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "page.html"
            path.write_text("<h1>Read the room.</h1><p data-slot=\"body\">One real note.</p>", encoding="utf-8")
            out = json.loads(h_score({"path": str(path), "brief": "An archive"}))
            self.assertTrue(out["ok"])
            self.assertIn("scores", out)


class AuditTests(unittest.TestCase):
    def test_clean_source_has_no_findings(self):
        out = json.loads(h_audit({"source": "body { color: #17181a; }"}))
        self.assertTrue(out["ok"])
        self.assertEqual(out["finding_count"], 0)

    def test_generic_patterns_are_flagged(self):
        src = """
        .x { transition: all 200ms ease; font-family: Inter, sans-serif; }
        .y { background: linear-gradient(135deg, #667eea, #764ba2); }
        .z { backdrop-filter: blur(20px); }
        """
        out = json.loads(h_audit({"source": src}))
        rules = {f["rule"] for f in out["findings"]}
        self.assertIn("transition-all", rules)
        self.assertIn("generic-inter", rules)
        self.assertIn("purple-gradient", rules)
        self.assertIn("glass-overload", rules)
        self.assertIn("no-reduced-motion", rules)
        self.assertLess(out["score"], 100)

    def test_path_read_and_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.css"
            p.write_text(".a { transition: all 1s; }\n", encoding="utf-8")
            out = json.loads(h_audit({"path": str(p)}))
            self.assertTrue(out["ok"])
            self.assertEqual(out["findings"][0]["rule"], "transition-all")
        missing = json.loads(h_audit({"path": str(Path(d) / "nope.css")}))
        self.assertFalse(missing["ok"])

    def test_audit_requires_one_input(self):
        with self.assertRaises(ValueError):
            h_audit({})
        with self.assertRaises(ValueError):
            h_audit({"path": "a.css", "source": "body{}"})


if __name__ == "__main__":
    unittest.main()
