"""Draw TekStudio's icon: assets/icon.svg (source), assets/icon/icon-<size>.png, assets/icon.png (256) and a
multi-size assets/icon.ico (16-256, PNG-compressed entries). Uses only Qt (QtSvg), no other dependency.

    python tools/make_icon.py

Motif: a gold-to-ember filmstrip cut in two by a clean diagonal slice, on a dark ember tile.
Small sizes (16-24 px) use a simplified drawing (no sprocket holes) so they stay crisp."""
from __future__ import annotations

import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256, 512)
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

DEFS = """
  <defs>
    <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2A170C"/><stop offset="1" stop-color="#0C0705"/>
    </linearGradient>
    <linearGradient id="film" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#F2C46A"/><stop offset="0.45" stop-color="#D9A441"/>
      <stop offset="1" stop-color="#E5573B"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.3" cy="0.2" r="0.9">
      <stop offset="0" stop-color="#E08A2E" stop-opacity="0.35"/><stop offset="1" stop-color="#E08A2E" stop-opacity="0"/>
    </radialGradient>
  </defs>"""


def svg(full: bool = True) -> str:
    holes_l = holes_r = frames = ""
    if full:
        for x in (98, 148, 198):
            holes_l += f'<rect x="{x}" y="168" width="26" height="22" rx="5" fill="#140C07"/>'
            holes_l += f'<rect x="{x - 12}" y="322" width="26" height="22" rx="5" fill="#140C07"/>'
        for x in (314, 364, 414):
            holes_r += f'<rect x="{x}" y="150" width="26" height="22" rx="5" fill="#140C07"/>'
            holes_r += f'<rect x="{x - 12}" y="304" width="26" height="22" rx="5" fill="#140C07"/>'
        frames = ('<rect x="92" y="204" width="128" height="104" rx="10" fill="#140C07" fill-opacity="0.55"/>'
                  '<rect x="306" y="186" width="122" height="104" rx="10" fill="#140C07" fill-opacity="0.55"/>')
    stroke = "" if full else ' stroke="#140C07" stroke-width="0"'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">{DEFS}
  <rect x="16" y="16" width="480" height="480" rx="108" fill="url(#tile)"/>
  <rect x="16" y="16" width="480" height="480" rx="108" fill="url(#glow)"/>
  <rect x="17.5" y="17.5" width="477" height="477" rx="106.5" fill="none" stroke="#E8B85A" stroke-opacity="0.28" stroke-width="3"/>
  <path d="M64 152 H268 L236 360 H64 Z" fill="url(#film)"{stroke}/>
  <path d="M292 134 H448 V342 H260 Z" fill="url(#film)"{stroke}/>
  {holes_l}{holes_r}{frames}
  <path d="M276 104 L244 392" stroke="#FFE7B0" stroke-width="7" stroke-linecap="round" stroke-opacity="0.9"/>
</svg>
"""


def render_png(svg_text: str, size: int) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    r = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    r.render(p, QRectF(0, 0, size, size))
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(path: str, pngs: dict[int, bytes]) -> None:
    sizes = sorted(pngs)
    head = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries, blobs = b"", b""
    for s in sizes:
        data = pngs[s]
        entries += struct.pack("<BBBBHHII", s if s < 256 else 0, s if s < 256 else 0, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    with open(path, "wb") as fh:
        fh.write(head + entries + blobs)


def main() -> int:
    from PySide6.QtGui import QGuiApplication
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841
    assets = os.path.join(ROOT, "assets")
    os.makedirs(os.path.join(assets, "icon"), exist_ok=True)
    big, small = svg(True), svg(False)
    with open(os.path.join(assets, "icon.svg"), "w", encoding="utf-8") as fh:
        fh.write(big)
    with open(os.path.join(assets, "icon", "icon-small.svg"), "w", encoding="utf-8") as fh:
        fh.write(small)
    pngs = {}
    for s in SIZES:
        data = render_png(small if s <= 24 else big, s)
        pngs[s] = data
        with open(os.path.join(assets, "icon", f"icon-{s}.png"), "wb") as fh:
            fh.write(data)
    with open(os.path.join(assets, "icon.png"), "wb") as fh:
        fh.write(pngs[256])
    write_ico(os.path.join(assets, "icon.ico"), {s: pngs[s] for s in ICO_SIZES})
    print("wrote assets/icon.svg, icon.png, icon.ico and", len(SIZES), "sizes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
