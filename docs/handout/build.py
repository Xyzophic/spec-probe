# SPDX-License-Identifier: MIT
"""Build with Python 3.10+, reportlab, Inkscape, fontconfig and Liberation fonts.

From the repository root, run python3 docs/handout/build.py.
An optional --verify flag decodes the rendered QR with pdftoppm, Pillow and zxing-cpp.
"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

DOCS = Path(__file__).resolve().parents[1]
WEB = DOCS.parent / "playground"
PDF = DOCS / "retry-challenge.pdf"
URL = "https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/#retry"
INK, RED, GRAY, HAIR, STOCK = map(HexColor, ("#24251f", "#b6321f", "#585a51", "#aeafa5", "#f6f5ed"))
W, H = letter
L, R = 44, W - 44


def build(tmp):
    for family, style in (("Serif", "Regular"), ("Serif", "Italic"), ("Sans", "Regular"), ("Sans", "Bold")):
        target = f"Liberation {family}:style={style}"
        path = subprocess.check_output(["fc-match", target, "-f", "%{file}"], text=True)
        if "Liberation" not in Path(path).name:
            raise RuntimeError(f"Please install {target}")
        registerFont(TTFont(f"{family}-{style}", path))
    raw = (WEB / "cases.js").read_text(encoding="utf-8")
    records = json.loads(raw.split("=", 1)[1].strip().removesuffix(";"))
    retry = next(item for item in records if item["slug"] == "retry")
    if retry["draft"] != "((0 < x) × (result ≡ x)) ⊎ ((x ≡ 0) × (result ≡ y))":
        raise ValueError("Update the printed pseudocode for the new retry rule.")
    if len(retry["samples"]) != 3 or retry["expected"] != (
        "((0 < x) × (result ≡ x)) ⊎ ((x ≡ 0) × (((0 < y) × (result ≡ y)) ⊎ ((y ≡ 0) × (result ≡ 3))))"
    ):
        raise ValueError("Check the printed policy and number of sample rows.")
    image = tmp / "instrument.png"
    subprocess.run(["inkscape", WEB / "instrument.svg", "--export-width=820",
                    f"--export-filename={image}"], check=True)
    c = Canvas(str(PDF), pagesize=letter, invariant=1, pageCompression=1)
    c.setTitle("One pair in 65,536 | Spec Probe")
    c.setCreator("Spec Probe")
    c.setAuthor("Spec Probe contributors")
    c.setSubject("A printable test design challenge. MIT license.")

    def text(x, y, line, size=12, font="Sans-Regular", color=INK, align="left"):
        c.setFillColor(color)
        c.setFont(font, size)
        draw = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}
        draw[align](x, H - y, line)

    def rule(y, start=L, end=R, color=HAIR, weight=0.55):
        c.setStrokeColor(color)
        c.setLineWidth(weight)
        c.line(start, H - y, end, H - y)

    def label(x, y, line, color=GRAY, align="left"):
        text(x, y, line, 10, "Courier-Bold", color, align)

    # Registration mark and the engraved instrument from the browser edition.
    c.setLineWidth(1)
    c.setStrokeColor(INK)
    c.circle(54, H - 42, 7)
    for angle in range(0, 360, 90):
        c.saveState()
        c.translate(54, H - 42)
        c.rotate(angle)
        c.line(4, 0, 10, 0)
        c.restoreState()
    c.setFillColor(RED)
    c.circle(54, H - 42, 2.1, stroke=0, fill=1)
    text(71, 47, "Spec Probe", 16, "Sans-Bold")
    label(R, 46, "TEST DESIGN    /    RETRY POLICY", align="right")
    rule(60, color=INK, weight=1)
    c.saveState()
    c.translate(375, H - 161)
    c.rotate(8)
    c.drawImage(ImageReader(str(image)), 0, 0, width=191, height=191 * 236 / 540, mask="auto")
    c.setStrokeColor(RED)
    c.setLineWidth(1.1)
    c.ellipse(32, 46, 56, 60)
    c.restoreState()

    text(L, 108, "One pair in 65,536", 40, "Serif-Regular")
    c.setStrokeColor(RED)
    c.setLineWidth(1.5)
    c.bezier(233, H - 116, 275, H - 111, 322, H - 115, 344, H - 114)
    text(L, 137, "Three sample tests pass. Exactly one pair of inputs", 14, "Serif-Italic")
    text(L, 154, "exposes a mistake. Can you find it?", 14, "Serif-Italic")

    rule(174, color=INK)
    text(L, 199, "The policy", 20, "Serif-Regular")
    text(L, 220, "A service retries a failed request three times by default. A positive global limit overrides")
    text(L, 237, "the default. A positive local limit takes priority over both. Each limit is an integer from 0 to 255.")

    c.setFillColor(STOCK)
    c.rect(L, H - 317, R - L, 63, stroke=0, fill=1)
    c.setFillColor(RED)
    c.rect(L, H - 317, 2, 63, stroke=0, fill=1)
    label(L + 13, 273, "PROPOSED RULE", RED)
    label(R - 13, 273, "x = local limit     y = global limit", align="right")
    text(L + 13, 300, "if x > 0 then return x else return y", 15, "Courier")

    text(L, 348, "Sample tests", 20, "Serif-Regular")
    label(R, 347, "ALL THREE PASS", align="right")
    rule(359, color=INK)
    cols = [L + (R - L) * (i + 0.5) / 4 for i in range(4)]
    for x, header in zip(cols, ("LOCAL (x)", "GLOBAL (y)", "PROPOSED", "INTENDED")):
        label(x, 375, header, align="center")
    rule(382)
    for i, (x, y, z) in enumerate(retry["samples"]):
        proposed, intended = x or y, x or y or 3
        if not proposed == intended == z:
            raise ValueError("Printed sample no longer passes.")
        for pos, val in zip(cols, (x, y, proposed, intended)):
            text(pos, 399 + 23 * i, str(val), 13, "Courier", align="center")
        rule(406 + 23 * i, color=INK if i == 2 else HAIR)

    text(L, 483, "Your prediction", 20, "Serif-Regular")
    text(L, 503, "Choose a pair that makes the proposed rule disagree with the policy. Fill in both results.")
    for pos, header in zip(cols, ("LOCAL (x)", "GLOBAL (y)", "PROPOSED", "INTENDED")):
        label(pos, 528, header, RED, "center")
        rule(560, pos - 54, pos + 54, INK)
    text(L, 590, "How would you rewrite the rule so it works for every pair?", 15, "Serif-Italic")
    for y in (620, 647):
        rule(y)

    rule(669, color=INK, weight=1)
    size = 85
    qr = Drawing(size, size)
    qr.add(QrCodeWidget(URL, barWidth=size, barHeight=size, barLevel="Q", barBorder=4))
    renderPDF.draw(qr, c, R - size + 5, H - 762)
    text(L, 696, "Check your prediction", 18, "Serif-Regular")
    text(L, 715, "Scan or open the link to run all 65,536 pairs in your browser.", 11)
    text(L, 731, "Which single test would you add to catch this mistake next time?", 11)
    text(L, 752, URL, 10, "Courier", RED)
    c.linkURL(URL, (L, H - 756, L + 6 * len(URL), H - 742), relative=0)
    c.linkURL(URL, (R - size, H - 763, R + 5, H - 678), relative=0)
    c.showPage()
    c.save()


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        temp = Path(directory)
        build(temp)
        if "--verify" in sys.argv:
            import zxingcpp
            from PIL import Image
            for dpi in (120, 300):
                subprocess.run(["pdftoppm", "-r", str(dpi), "-singlefile", "-png",
                                PDF, temp / "page"], check=True)
                with Image.open(temp / "page.png") as page:
                    code = zxingcpp.read_barcode(page)
                    if not code or code.text != URL:
                        raise ValueError(f"Could not decode the retry challenge at {dpi} dpi")
        print(PDF)
