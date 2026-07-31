#! /usr/bin/env -S uv run python
"""
Assemble public/ and output-documents/ into output-website/.

Merges the built documents and web content, injects YAML frontmatter
into {{ key }} placeholders in the landing page, and generates
web-optimized thumbnails for images.
"""

import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE_DOCS = HERE / "output-documents"
SOURCE_PUBLIC = HERE / "public"
DEST = HERE / "output-website"
SOURCE_MD = HERE / "source.text.md"

THUMBNAIL_MAX_SIZE = (400, 400)
THUMBNAIL_IMAGES = [
    "hacker-fables-cover.jpeg",
]

FAVICON_SIZES = {
    "favicon-32x32.png": 32,
    "apple-touch-icon.png": 180,
}


def extract_frontmatter(md_path: Path) -> dict[str, str]:
    """Extract flat YAML frontmatter as a {key: value} dict.

    Handles both ``key: "value"`` and ``key: value`` forms.  Complex
    YAML structures (lists, nested dicts) are silently ignored — this
    is intentional for a lightweight, regex-only parser.
    """
    content = md_path.read_text(encoding="utf-8")
    match = re.search(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not match:
        return {}

    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        m = re.match(r'^([a-z-]+):\s*(?:"(.*?)"|(.*))$', line)
        if m:
            key = m.group(1)
            val = m.group(2) if m.group(2) is not None else m.group(3)
            data[key] = val.strip()
    return data


def template_html(html_path: Path, context: dict[str, str]) -> None:
    """Replace ``{{ key }}`` placeholders with values from *context*.

    Unrecognised keys are left untouched so the page degrades gracefully
    when new placeholders are added before the frontmatter is updated.
    """
    text = html_path.read_text(encoding="utf-8")
    for key, value in context.items():
        pattern = re.compile(r"\{\{\s*" + re.escape(key) + r"\s*\}\}")
        text = pattern.sub(value, text)
    html_path.write_text(text, encoding="utf-8")


def generate_thumbnails(assets_dir: Path) -> None:
    """Create ``-thumb`` variants for each file in ``THUMBNAIL_IMAGES``.

    Pillow's ``thumbnail()`` preserves aspect ratio and only shrinks.
    """
    if not assets_dir.exists():
        return

    for name in THUMBNAIL_IMAGES:
        img_path = assets_dir / name
        if not img_path.exists():
            continue
        thumb_path = img_path.with_name(f"{img_path.stem}-thumb{img_path.suffix}")
        with Image.open(img_path) as img:
            img.thumbnail(THUMBNAIL_MAX_SIZE)
            img.save(thumb_path)
            print(f"Generated thumbnail: {thumb_path.name}")


def generate_favicons(assets_dir: Path) -> None:
    """Render PNG favicons from the SVG favicon with ``rsvg-convert``.

    Requires the ``rsvg-convert`` binary (librsvg).  Skips with a
    warning when unavailable so the assemble step degrades gracefully.
    """
    svg_path = assets_dir / "favicon.svg"
    if not svg_path.exists():
        return
    if shutil.which("rsvg-convert") is None:
        print("Warning: rsvg-convert not found; skipping PNG favicons.")
        return

    for name, size in FAVICON_SIZES.items():
        out_path = assets_dir / name
        result = subprocess.run(
            [
                "rsvg-convert",
                "-w",
                str(size),
                "-h",
                str(size),
                "-o",
                str(out_path),
                str(svg_path),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"Failed to generate {name}: {result.stderr.strip()}")
        else:
            print(f"Generated favicon: {name} ({size}x{size})")


def main() -> None:
    if DEST.exists():
        shutil.rmtree(DEST)

    # 1. Copy output-documents/ (generated book outputs + assets)
    if SOURCE_DOCS.exists():
        shutil.copytree(SOURCE_DOCS, DEST, symlinks=True)

    # 2. Merge public/ on top, overwriting any collisions
    if SOURCE_PUBLIC.exists():
        for src in SOURCE_PUBLIC.rglob("*"):
            rel = src.relative_to(SOURCE_PUBLIC)
            dst = DEST / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    # 3. Template the landing page with YAML frontmatter values
    index_path = DEST / "index.html"
    if index_path.exists():
        frontmatter = extract_frontmatter(SOURCE_MD)
        template_html(index_path, frontmatter)
        print("Templated index.html with source YAML frontmatter.")

    # 3b. Template the 404 page with the site base path so relative links
    # resolve correctly no matter how deep the broken URL is
    not_found_path = DEST / "404.html"
    if not_found_path.exists():
        base = urlparse(frontmatter.get("url", "")).path or "/"
        if not base.endswith("/"):
            base += "/"
        template_html(not_found_path, {"base": base})
        print("Templated 404.html with site base path.")

    # 4. Generate thumbnails for web assets
    generate_thumbnails(DEST / "assets")

    # 5. Generate PNG favicons from the SVG
    generate_favicons(DEST / "assets")

    print(f"Assembled {DEST}")


if __name__ == "__main__":
    main()
