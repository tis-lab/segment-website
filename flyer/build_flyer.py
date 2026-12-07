"""Build the one-page SEGMENT Genomics eConsults flyer.

index.html is the flyer. Its header (logo, title box, tagline and green line) is header.svg,
cut from the team's draft PDF so it stays exactly as drafted.

    pip install pymupdf segno
    python3 build_flyer.py                       # index.html -> segment-econsult-flyer.pdf and .png
    python3 build_flyer.py --url https://...     # point the QR code and the printed web address somewhere new
    python3 build_flyer.py --header draft.pdf    # re-cut header.svg from a new draft (everything above its green line)

Needs Google Chrome (for printing to PDF) and an internet connection (for the Source Sans 3 font).
"""
import argparse
import pathlib
import re
import subprocess
import tempfile

import fitz  # PyMuPDF
import segno

HERE = pathlib.Path(__file__).resolve().parent
PAGE = HERE / "index.html"
HEADER = HERE / "header.svg"
OUT_PDF = HERE / "segment-econsult-flyer.pdf"
OUT_PNG = HERE / "segment-econsult-flyer.png"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CUT_PT = 168  # the draft's 3pt green line is centered 164.7pt from the top; keep everything above 168pt


def set_url(url):
    """Rewrite the QR code and the printed web address in index.html."""
    qr = segno.make(url, error="m")
    # omitsize gives a viewBox and no width/height, so CSS can scale it
    svg = qr.svg_inline(scale=1, border=4, dark="#131231", light="#ffffff", omitsize=True)
    svg = svg.replace(' class="segno"', ' shape-rendering="crispEdges" role="img" aria-label="QR code for ' + url + '" class="segno"', 1)
    html = PAGE.read_text(encoding="utf-8")
    html, n = re.subn(r"<!-- qr:start -->.*?<!-- qr:end -->", lambda m: f"<!-- qr:start -->{svg}<!-- qr:end -->", html, flags=re.S)
    assert n == 1, "QR markers not found in index.html"
    shown = re.sub(r"^https?://", "", url).rstrip("/")
    html, n = re.subn(r'(<span class="url" id="site-url">).*?(</span>)', lambda m: m.group(1) + shown + m.group(2), html)
    assert n == 1, "web address not found in index.html"
    PAGE.write_text(html, encoding="utf-8")


def cut_header(draft_pdf):
    """Save everything above the draft's green line as header.svg, removing the rest for real first."""
    doc = fitz.open(draft_pdf)
    page = doc[0]
    page.add_redact_annot(fitz.Rect(0, CUT_PT, page.rect.width, page.rect.height), fill=False)
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE, graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED)
    svg = page.get_svg_image(text_as_path=True)
    w = page.rect.width
    svg, n = re.subn(r'width="[\d.]+" height="[\d.]+" viewBox="[\d. ]+"',
                     f'width="{w:g}" height="{CUT_PT}" viewBox="0 0 {w:g} {CUT_PT}"', svg, count=1)
    assert n == 1, "unexpected SVG header from PyMuPDF"
    HEADER.write_text(svg, encoding="utf-8")


def build():
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
             f"--user-data-dir={pathlib.Path(t) / 'chrome'}", "--virtual-time-budget=8000",
             f"--print-to-pdf={OUT_PDF}", PAGE.as_uri()],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    doc = fitz.open(OUT_PDF)
    if len(doc) != 1:
        raise SystemExit(f"The flyer ran to {len(doc)} pages; tighten index.html so it fits on one.")
    doc[0].get_pixmap(dpi=150).save(OUT_PNG)
    doc.close()
    meta = fitz.open(OUT_PDF)
    meta.set_metadata({"title": "SEGMENT Genomics eConsults: for health care providers", "author": "SEGMENT"})
    meta.saveIncr()
    print(f"wrote {OUT_PDF.name} and {OUT_PNG.name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", help="web address for the QR code and the footer")
    ap.add_argument("--header", metavar="DRAFT_PDF", help="re-cut header.svg from this draft PDF")
    args = ap.parse_args()
    if args.header:
        cut_header(args.header)
    if args.url:
        set_url(args.url)
    build()
