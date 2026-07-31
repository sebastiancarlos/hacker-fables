#!/usr/bin/env -S uv run python
"""Test suite for Hacker Fables HTML output."""

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from hacker_press.common import Context

_hp = Context(Path(__file__).resolve().parent / "source.text.md")
BASENAME = _hp.basename
META = _hp.meta

HERE = Path(__file__).resolve().parent
OUTPUT_DIR = HERE / "output-documents"

# ── Novella-specific ──────────────────────────────────────────────────
CHAPTERS_PER_PART = {1: 7, 2: 9, 3: 7}
PARTS = len(CHAPTERS_PER_PART)
FRONTMATTER_SECTIONS = [
    "titlepage",
    "blurbs",
    "foreword",
    "license",
    "privacy-policy",
    "whitespace",
]
FRONTMATTER_TOC = len(FRONTMATTER_SECTIONS) - 1  # all except whitespace appear in TOC
FRONTMATTER_SECTION_LABELS = [
    "Titlepage",
    "Blurbs",
    "Foreword",
    "License",
    "Privacy Policy",
]

HRS_PER_SECTION = {
    "titlepage": 2,
    "chapter-1-5": 2,
    "chapter-2-1": 4,
    "chapter-2-2": 1,
    "chapter-2-3": 1,
    "chapter-2-4": 5,
    "chapter-2-5": 1,
    "chapter-2-8": 5,
    "chapter-2-9": 4,
    "chapter-3-1": 2,
    "chapter-3-7": 2,
}

IMAGES = [
    "./assets/hacker-fables-cover.jpeg",
    "./assets/chicken-diagram-1.png",
    "./assets/chicken-diagram-2.png",
    "./assets/chicken-web-app-screenshot.png",
    "./assets/chicken-web-app-github-issue.png",
]


FOOTNOTE_REFS = {
    "chapter-2-2": 2,
    "chapter-2-8": 6,
    "chapter-2-9": 1,
}

FOOTNOTE_DLS = {
    "chapter-2-2": 1,
    "chapter-2-8": 5,
    "chapter-2-9": 1,
}
# ── End novella-specific ──────────────────────────────────────────────


class TestHackerFables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run(["./build.sh"], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"build failed:\n{result.stderr}")
        cls.html = (OUTPUT_DIR / f"{BASENAME}.html").read_text()
        cls.soup = BeautifulSoup(cls.html, "lxml")
        cls.man = (OUTPUT_DIR / f"{BASENAME}.man").read_text()
        cls.md_lines = (OUTPUT_DIR / f"{BASENAME}.md").read_text().splitlines()
        cls.md_text = "\n".join(cls.md_lines)
        cls.texi = (OUTPUT_DIR / f"{BASENAME}.texi").read_text()
        audio_source_path = HERE / "intermediate-build-assets" / "audio-source.txt"
        cls.audio_source = audio_source_path.read_text() if audio_source_path.exists() else ""

    # --- basics ---
    def test_doctype(self):  # generic
        self.assertTrue(self.html.lstrip().lower().startswith("<!doctype html>"))

    def test_title(self):  # generic
        t = self.soup.title
        assert isinstance(t, Tag)
        self.assertEqual(t.text, META["title"])

    # --- all required sections ---
    def _check_section(self, sid, heading_tag):  # generic (helper)
        el = self.soup.select_one(f"section#{sid}")
        self.assertIsNotNone(el, f'<section id="{sid}"> not found')
        assert isinstance(el, Tag)
        self.assertIsNotNone(
            el.select_one(f"hgroup {heading_tag}"), f"{heading_tag} missing in #{sid}"
        )
        return el

    def test_only_first_header_in_hgroup(self):  # generic
        for sec in self.soup.select("section"):
            assert isinstance(sec, Tag)
            sid = sec.get("id", "")
            hgroups = sec.select(":scope > hgroup")
            self.assertLessEqual(len(hgroups), 1, f"#{sid} has {len(hgroups)} hgroups")
            all_headers = sec.find_all(["h1", "h2", "h3", "h4"], recursive=True)
            if hgroups and all_headers:
                in_hgroup = hgroups[0].find_all(["h1", "h2", "h3", "h4"], recursive=True)
                self.assertEqual(
                    all_headers[0],
                    in_hgroup[0] if in_hgroup else None,
                    f"#{sid}: first header not inside hgroup",
                )

    def test_frontmatter_sections(self):  # novella-specific
        for sid in FRONTMATTER_SECTIONS:
            self._check_section(sid, "h2" if sid != "titlepage" else "h1")

    def test_section_parts(self):  # novella-specific
        for pid in ["part-1", "part-2", "part-3"]:
            sec = self._check_section(pid, "h2")
            self.assertIsNotNone(sec.select_one("hgroup p"), f"title p missing in #{pid}")

    def test_chapter_sections(self):  # novella-specific
        for part, count in CHAPTERS_PER_PART.items():
            for n in range(1, count + 1):
                sid = f"chapter-{part}-{n}"
                sec = self._check_section(sid, "h3")
                self.assertIsNotNone(sec.select_one("hgroup p"), f"title p missing in #{sid}")

    def test_titlepage_shape(self):  # novella-specific
        tp = self._check_section("titlepage", "h1")
        self.assertIsNotNone(tp.select_one("img[src='./assets/hacker-fables-cover.jpeg']"))
        h1 = tp.select_one("hgroup > h1")
        self.assertIsNotNone(h1)
        assert isinstance(h1, Tag)
        self.assertEqual(h1.get_text(strip=True), "Hacker Fables")
        lines = [p.get_text(strip=True) for p in tp.select("hgroup > p")]
        self.assertEqual(lines, ["BY", "Sebastian Carlos", "2026"])

    # --- structure ---
    def test_chapter_count(self):  # novella-specific
        self.assertEqual(
            len(self.soup.select("section[id^=chapter-]")),
            sum(CHAPTERS_PER_PART.values()),
        )

    # --- TOC ---
    def test_toc_link_count(self):  # novella-specific
        nav = self.soup.select_one("nav#toc")
        self.assertIsNotNone(nav)
        assert isinstance(nav, Tag)
        links = nav.select("a")
        expected = FRONTMATTER_TOC + PARTS + sum(CHAPTERS_PER_PART.values())
        self.assertEqual(len(links), expected)

    # --- content features ---
    def test_cursor_blinks(self):  # generic
        self.assertGreaterEqual(len(self.soup.select(".cursor-blink")), 4)

    def test_no_figures(self):  # generic
        self.assertEqual(len(self.soup.select("figure")), 0)
        self.assertEqual(len(self.soup.select("figcaption")), 0)

    def test_footnote_ref(self):  # generic
        sups = [s for s in self.soup.select("sup") if s.string == "[1]"]
        self.assertTrue(sups)

    def test_blockquotes(self):  # novella-specific
        bq = self.soup.select("blockquote")
        self.assertEqual(len(bq), 8)

    def test_blurbs_shape(self):  # novella-specific
        sec = self.soup.select_one("#blurbs")
        self.assertIsNotNone(sec)
        assert isinstance(sec, Tag)
        self.assertEqual(len(sec.select(":scope > p")), 10)

    def test_mccarthy_blockquote_lists(self):  # novella-specific
        bq = [b for b in self.soup.select("blockquote") if "John McCarthy" in str(b)]
        self.assertEqual(len(bq), 1)
        bq = bq[0]
        ols = bq.select(":scope > ol")
        self.assertEqual(len(ols), 2)
        self.assertEqual(ols[0]["type"], "1")
        self.assertEqual(len(ols[0].select("li")), 9)
        self.assertEqual(ols[1]["type"], "a")
        self.assertEqual(len(ols[1].select("li")), 2)

    def test_blur_lyrics_lines(self):  # novella-specific
        bq = [b for b in self.soup.select("blockquote") if "Girls and Boys" in str(b)]
        self.assertEqual(len(bq), 1)
        self.assertIsNotNone(bq[0].select_one("p"))
        self.assertEqual(len(bq[0].select("p br")), 4)

    def test_pre_code_blocks(self):  # novella-specific
        self.assertEqual(len(self.soup.select("pre:has(code)")), 39)

    def test_pre_ini_blocks(self):  # novella-specific
        self.assertEqual(len(self.soup.select("pre.ini")), 4)

    def test_prechapters(self):  # novella-specific
        self.assertEqual(len(self.soup.select(".prechapter")), CHAPTERS_PER_PART[2])

    def test_footnote_refs_per_chapter(self):  # novella-specific
        for sid, expected in FOOTNOTE_REFS.items():
            sec = self.soup.select_one(f"#{sid}")
            self.assertIsNotNone(sec, f"section #{sid} not found")
            assert isinstance(sec, Tag)
            n = len(sec.select("sup"))
            self.assertEqual(n, expected, f"sup count mismatch in #{sid}")

    def test_footnote_dls_per_chapter(self):  # novella-specific
        for sid, expected in FOOTNOTE_DLS.items():
            sec = self.soup.select_one(f"#{sid}")
            self.assertIsNotNone(sec, f"section #{sid} not found")
            assert isinstance(sec, Tag)
            dls = sec.select("dl.footnotes")
            self.assertEqual(len(dls), expected, f"footnote dl count mismatch in #{sid}")
            for dl in dls:
                for dd in dl.select("dd"):
                    self.assertIsNotNone(
                        dd.select_one("a[href^='#fnref-']"),
                        f"missing back-link in {sid} footnote dd",
                    )

    def test_chapter_2_1_footnote_class(self):  # novella-specific
        ch = self.soup.select_one("#chapter-2-1")
        self.assertIsNotNone(ch)
        assert isinstance(ch, Tag)
        self.assertIsNotNone(ch.select_one("p.small-p"))

    def test_question_mark_highlight(self):  # novella-specific
        el = self.soup.select_one('#part-2 pre code code[style="color: blueviolet"]')
        self.assertIsNotNone(el)
        assert isinstance(el, Tag)
        self.assertIn("⸮⸮", el.get_text())

    def test_chroot_highlight(self):  # novella-specific
        el = self.soup.select_one('#chapter-2-3 code[style="color: orangered"]')
        self.assertIsNotNone(el)
        assert isinstance(el, Tag)
        self.assertIn("chroot", el.get_text())

    def test_images(self):  # novella-specific
        found = [img.get("src") for img in self.soup.select("img")]
        for src in IMAGES:
            self.assertIn(src, found, f"missing image: {src}")

    def test_section_topology(self):  # novella-specific
        roots = self.soup.select("main > section")
        self.assertEqual(len(roots), len(FRONTMATTER_SECTIONS) + PARTS)

        for pid in ("part-1", "part-2", "part-3"):
            part = self.soup.select_one(f"#{pid}")
            self.assertIsNotNone(part)
            assert isinstance(part, Tag)
            self.assertEqual(
                len(part.select(":scope > section")),
                CHAPTERS_PER_PART[int(pid[-1])],
            )

    def test_hrs_per_section(self):  # novella-specific
        for sec in self.soup.select("section"):
            sid = sec.get("id")
            if not isinstance(sid, str):
                continue
            expected = HRS_PER_SECTION.get(sid, 0)
            n = len(sec.select(":scope > hr"))
            self.assertEqual(n, expected, f"HR count mismatch in #{sid}")

    # --- audio-only text must not leak into visual outputs ---
    def test_no_audio_only_text_in_html(self):  # generic
        self.assertNotIn('Start of "prolog" code block.', self.html)
        self.assertNotIn('Start of "lisp" code block.', self.html)
        self.assertNotIn('Start of "haskell" code block.', self.html)

    def test_no_audio_only_text_in_md(self):  # generic
        self.assertNotIn('Start of "prolog" code block.', self.md_text)
        self.assertNotIn('Start of "lisp" code block.', self.md_text)
        self.assertNotIn('Start of "haskell" code block.', self.md_text)

    def test_no_pandoc_attributes_in_md(self):  # generic
        self.assertNotIn("{style=", self.md_text)

    def test_no_escaped_dollars_in_md(self):  # generic
        self.assertNotIn("\\$", self.md_text)

    # --- man page ---
    def test_man_no_ansi_markers(self):  # generic
        for tag in ("@BLUE@", "@GREEN@", "@RESET@", "@BLINK@"):
            self.assertNotIn(tag, self.man, f"man output contains {tag}")

    def test_man_footnote_refs(self):  # generic
        self.assertIn("[1]", self.man)
        self.assertIn(".SS [1]", self.man)

    def test_man_no_image_placeholders(self):  # generic
        self.assertNotIn("[IMAGE:", self.man)

    def test_man_section_name(self):  # generic
        self.assertIn(".SH NAME", self.man)
        self.assertIn(f"{META['title']} \\- {META['author']}", self.man)

    def test_man_section_frontmatter(self):  # novella-specific
        for name in ("BLURBS", "FOREWORD", "LICENSE", "PRIVACY POLICY"):
            self.assertIn(f".SH {name}", self.man)

    def test_man_section_parts_count(self):  # novella-specific
        self.assertEqual(self.man.count(".SH PART "), 3)

    def test_man_section_chapters_count(self):  # novella-specific
        self.assertEqual(self.man.count(".SS Chapter "), sum(CHAPTERS_PER_PART.values()))

    def test_man_whitespace_br_count(self):  # novella-specific
        self.assertEqual(self.man.count("<br>"), 20)

    def test_man_toc_shape(self):  # novella-specific
        toc_start = self.man.index(".SH TABLE OF CONTENTS")
        toc_end = self.man.index(".SH BLURBS")
        toc_section = self.man[toc_start:toc_end]

        for part in ("Part I", "Part II", "Part III"):
            self.assertIn(part, toc_section)

        part_bullets = toc_section.count(".IP \\(bu 2")
        self.assertEqual(part_bullets, 3 + sum(CHAPTERS_PER_PART.values()))

        for label in FRONTMATTER_SECTION_LABELS:
            self.assertNotIn(label, toc_section, f"frontmatter '{label}' found in man TOC")

    # --- markdown ---
    def test_md_no_ansi_markers(self):  # generic
        md = "\n".join(self.md_lines)
        for tag in ("@BLUE@", "@GREEN@", "@RESET@", "@BLINK@"):
            self.assertNotIn(tag, md, f"md output contains {tag}")

    def test_md_code_block_no_attributes(self):  # generic
        md = "\n".join(self.md_lines)
        for line in md.splitlines():
            if line.startswith("```") and "{" in line:
                self.fail(f"code block has attribute section: {line}")

    def test_md_no_trailing_backslash_on_blockquote(self):  # generic
        for i, line in enumerate(self.md_lines):
            stripped = line.lstrip()
            if stripped.startswith(">"):
                self.assertFalse(stripped.endswith("\\"), f"line {i} ends with backslash: {line!r}")

    def test_md_image_urls_absolute(self):  # generic
        md = "\n".join(self.md_lines)
        for line in md.splitlines():
            m = re.match(r"!\[\]\((.+)\)", line)
            if m:
                self.assertTrue(
                    m.group(1).startswith("https://"),
                    f"image URL not absolute: {m.group(1)}",
                )

    def test_md_title_page(self):  # novella-specific
        self.assertEqual(self.md_lines[0], "# Hacker Fables")
        self.assertEqual(self.md_lines[1], "")
        self.assertEqual(self.md_lines[2], "By Sebastian Carlos")
        self.assertEqual(
            self.md_lines[4],
            "![](https://sebastiancarlos.github.io/hacker-fables/assets/hacker-fables-cover.jpeg)",
        )

    def test_md_toc_shape(self):  # novella-specific
        lines = self.md_lines
        toc_idx = lines.index("# Table of Contents")
        blurbs_idx = lines.index("## Blurbs")
        toc_body = [line for line in lines[toc_idx + 1 : blurbs_idx] if line.strip()]

        parts = [line for line in toc_body if line.startswith("- ") and not line.startswith("  -")]
        self.assertEqual(len(parts), 3)

        chapters = [line for line in toc_body if line.startswith("  -")]
        self.assertEqual(len(chapters), sum(CHAPTERS_PER_PART.values()))

        toc_text = "\n".join(toc_body)
        for label in FRONTMATTER_SECTION_LABELS:
            self.assertNotIn(label, toc_text, f"frontmatter '{label}' found in TOC")

    def test_md_footnote_refs_and_defs_count(self):  # novella-specific
        md = "\n".join(self.md_lines)
        refs = len(re.findall(r"\[\^(\d+)\](?!:)", md))
        defs = len(re.findall(r"\[\^(\d+)\]: ", md))
        self.assertEqual(refs, 9)
        self.assertEqual(defs, 9)

    # --- texinfo ---
    def test_texi_no_ansi_markers(self):  # generic
        for tag in ("@BLUE@", "@GREEN@", "@RESET@", "@BLINK@"):
            self.assertNotIn(tag, self.texi, f"texi output contains {tag}")

    def test_texi_no_images(self):  # generic
        self.assertNotIn("@image", self.texi)

    def test_texi_no_toc_node(self):  # generic
        self.assertNotIn("@node Table of Contents", self.texi)

    def test_texi_footnotes(self):  # novella-specific
        self.assertEqual(self.texi.count("@footnote{"), 0)
        self.assertEqual(len(re.findall(r"\[\d+\]:", self.texi)), 9)

    def test_texi_title(self):  # novella-specific
        self.assertIn("@top Hacker Fables", self.texi)

    def test_texi_top_has_menu(self):  # novella-specific
        top_end = self.texi.index("@node Blurbs")
        top_section = self.texi[:top_end]
        self.assertIn("@menu", top_section, "Top node should have @menu")
        self.assertIn("* Blurbs::", top_section)
        self.assertIn("* Foreword::", top_section)

    def test_texi_chapters_are_chapters(self):  # novella-specific
        for sect in ("Blurbs", "Foreword", "License", "Part I: The Seven Keys"):
            self.assertIn(f"@chapter {sect}", self.texi)

    # --- audio build outputs ---
    def test_utterance_id_tags_present(self):  # generic
        tags = self.soup.find_all(attrs={"data-utterance-id": True})
        self.assertGreater(len(tags), 0, "no data-utterance-id tags found in HTML")

    def test_utterance_id_tags_contiguous(self):  # generic
        tags = self.soup.find_all(attrs={"data-utterance-id": True})
        ids = sorted(int(t["data-utterance-id"]) for t in tags)
        self.assertEqual(ids, list(range(1, len(ids) + 1)))

    def test_audio_source_utterance_markers(self):  # generic
        if not self.audio_source:
            self.skipTest("audio-source.txt not found (audio not built)")
        markers = re.findall(r"@@UTTERANCE:(\d+)@@", self.audio_source)
        ids = [int(m) for m in markers]
        self.assertGreater(len(ids), 0, "no @@UTTERANCE:N@@ markers in audio-source.txt")
        self.assertEqual(ids, list(range(1, len(ids) + 1)))

    def test_audio_source_no_empty_speakable_utterances(self):  # generic
        if not self.audio_source:
            self.skipTest("audio-source.txt not found (audio not built)")
        utterances = re.split(r"@@UTTERANCE:\d+@@\n", self.audio_source)
        utterances = [u.strip() for u in utterances if u.strip()]
        for i, u in enumerate(utterances, 1):
            self.assertTrue(u, f"utterance {i} has empty content after its marker")

    def test_audio_map_json_format(self):  # generic
        map_path = HERE / "intermediate-build-assets" / "audio-map.json"
        if not map_path.exists():
            self.skipTest("audio-map.json not generated (no audio build)")
        data = json.loads(map_path.read_text())
        self.assertIsInstance(data, dict)
        self.assertGreater(len(data), 0)

        ids = sorted(int(k) for k in data.keys())
        self.assertEqual(ids, list(range(1, len(ids) + 1)))

        for key, entry in data.items():
            self.assertIn("start", entry, f"entry {key} missing 'start'")
            self.assertIn("end", entry, f"entry {key} missing 'end'")
            self.assertIsInstance(entry["start"], (int, float))
            self.assertIsInstance(entry["end"], (int, float))

        vals = list(data.values())
        for i in range(len(vals) - 1):
            self.assertLessEqual(
                vals[i]["start"],
                vals[i + 1]["start"],
                f"start times not monotonically increasing at entry {i}",
            )

    # --- subtitles (SRT) ---
    def test_srt_file_exists(self):  # generic
        srt_path = OUTPUT_DIR / f"{BASENAME}.srt"
        self.assertTrue(srt_path.exists(), "SRT file not generated")

    def test_srt_format(self):  # generic
        srt_path = OUTPUT_DIR / f"{BASENAME}.srt"
        if not srt_path.exists():
            self.skipTest("SRT file not generated (subtitles not built)")
        text = srt_path.read_text()
        entries = [e.strip() for e in text.strip().split("\n\n") if e.strip()]
        self.assertGreater(len(entries), 0, "SRT file is empty")
        for entry in entries:
            lines = entry.splitlines()
            self.assertGreaterEqual(len(lines), 3, f"SRT entry too short: {entry[:80]}")
            self.assertTrue(lines[0].isdigit(), f"Expected number, got: {lines[0]}")
            self.assertIn(" --> ", lines[1], f"Missing timestamp: {lines[1]}")


class TestDebugBuild(unittest.TestCase):
    """Tests the --debug flag produces valid pandoc JSON AST."""

    @classmethod
    def setUpClass(cls):
        result = subprocess.run(["./build.sh", "--debug"], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"debug build failed:\n{result.stderr}")

    # ── Novella-specific ──────────────────────────────────────────────
    def test_debug_json_exists(self):
        json_path = OUTPUT_DIR / f"{BASENAME}.json"
        self.assertTrue(json_path.exists(), "debug JSON not generated")

    def test_debug_json_valid(self):
        json_path = OUTPUT_DIR / f"{BASENAME}.json"
        if not json_path.exists():
            self.skipTest("debug JSON not generated")
        data = json.loads(json_path.read_text())
        self.assertIn("pandoc-api-version", data)
        self.assertIn("blocks", data)

    # ── End novella-specific ──────────────────────────────────────────


class TestWebsiteAssembly(unittest.TestCase):
    """Tests that assemble.py correctly merges output-documents/ + public/."""

    @classmethod
    def setUpClass(cls):
        result = subprocess.run([sys.executable, "assemble.py"], capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(f"assemble failed:\n{result.stderr}")

    def _rel_files(self, root: Path) -> set[Path]:
        return {f.relative_to(root) for f in root.rglob("*") if f.is_file()}

    def test_all_output_docs_present(self):  # generic
        files = self._rel_files(HERE / "output-documents")
        dest_files = self._rel_files(HERE / "output-website")
        for rel in files:
            self.assertIn(rel, dest_files, f"output-documents/{rel} missing from output-website")

    def test_all_public_files_present(self):  # generic
        public = HERE / "public"
        files = self._rel_files(public)
        dest_files = self._rel_files(HERE / "output-website")
        for rel in files:
            self.assertIn(rel, dest_files, f"public/{rel} missing from output-website")

    def test_public_takes_precedence(self):  # generic
        public = HERE / "public"
        dest = HERE / "output-website"
        for f in public.rglob("*"):
            if not f.is_file():
                continue
            rel = f.relative_to(public)
            dest_file = dest / rel
            self.assertTrue(dest_file.exists(), f"{rel} not in output-website")
            if rel == Path("index.html"):
                continue
            self.assertEqual(
                f.read_bytes(),
                dest_file.read_bytes(),
                f"{rel} content differs — public version should have won",
            )

    def test_index_html_templated(self):  # generic
        index = (HERE / "output-website" / "index.html").read_text()
        self.assertNotIn("{{ url }}", index)

    def test_thumbnails_generated(self):  # novella-specific
        assets = HERE / "output-website" / "assets"
        self.assertTrue((assets / "hacker-fables-cover-thumb.jpeg").exists())


if __name__ == "__main__":
    unittest.main()
