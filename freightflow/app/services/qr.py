"""Inline SVG QR code generation.

Uses reportlab's built-in QR widget (reportlab is already a project
dependency) rendered to SVG, so no extra package install and no raster
backend (Cairo/Pillow-PDF) is required. SVG also prints crisply at any
size, which matters for a label meant to be printed and stuck on cargo.
"""
import re
from io import StringIO

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderSVG
from markupsafe import Markup


def qr_svg(data: str, size: int = 220) -> Markup:
    """Return a self-contained <svg>...</svg> string encoding `data`,
    safe to embed directly inline in a template with `| safe`."""
    widget = QrCodeWidget(data)
    x0, y0, x1, y1 = widget.getBounds()
    w, h = x1 - x0, y1 - y0
    drawing = Drawing(size, size, transform=[size / w, 0, 0, size / h, 0, 0])
    drawing.add(widget)

    buf = StringIO()
    renderSVG.drawToFile(drawing, buf, showBoundary=0)
    svg = buf.getvalue()

    # Strip the XML declaration/DOCTYPE so it can be embedded inline in HTML.
    svg = re.sub(r"^.*?(?=<svg)", "", svg, flags=re.S)
    # Drop the title/desc placeholder tags reportlab always inserts.
    svg = re.sub(r"<title>.*?</title>\s*<desc>.*?</desc>", "", svg, flags=re.S)
    return Markup(svg)
