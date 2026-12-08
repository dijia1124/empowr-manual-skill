"""Render one manual page (watermark removed) to PNG and print the PNG path.

  .venv/bin/python -I scripts/page.py "<册>/<章>.md" <PDF页号>                 # whole page
  .venv/bin/python -I scripts/page.py "<册>/<章>.md" <PDF页号> --grid 2x2 --cell 3  # zoom a quadrant
  .venv/bin/python -I scripts/page.py "<册>/<章>.md" <PDF页号> --region 0.5,0,1,0.5

The first argument may be a kb .md path, a "<册>/<章>" stem, or a PDF path.
Cells are numbered row-major from 1; neighbouring cells overlap by 10%.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pymupdf  # noqa: E402

import empowr_kb as kb  # noqa: E402

OUT_DIR = Path(tempfile.gettempdir()) / "empowr_pages"


def resolve_pdf(arg):
    p = Path(arg)
    if p.suffix.lower() == ".pdf" and p.is_file():
        return p.resolve()
    stem = p.name[:-3] if p.name.endswith(".md") else p.name
    cand = kb.MANUAL_ROOT / p.parent.name / (stem + ".pdf")
    if cand.is_file():
        return cand
    raise SystemExit(f"找不到对应的 PDF：{arg}")


def clip_rect(rect, grid=None, cell=None, region=None, overlap=0.1):
    if region:
        x0, y0, x1, y1 = region
        return pymupdf.Rect(rect.x0 + x0 * rect.width, rect.y0 + y0 * rect.height,
                            rect.x0 + x1 * rect.width, rect.y0 + y1 * rect.height)
    if grid:
        cols, rows = grid
        r, c = divmod(cell - 1, cols)
        w, h = rect.width / cols, rect.height / rows
        return pymupdf.Rect(rect.x0 + max(c * w - overlap * w, 0), rect.y0 + max(r * h - overlap * h, 0),
                            rect.x0 + min((c + 1) * w + overlap * w, rect.width),
                            rect.y0 + min((r + 1) * h + overlap * h, rect.height))
    return rect


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("page", type=int, help="PDF 页号（标记里的 PDF p.N）")
    ap.add_argument("--grid", help="如 2x2、3x2（列x行）")
    ap.add_argument("--cell", type=int, default=1)
    ap.add_argument("--region", help="x0,y0,x1,y1，0~1 的比例")
    ap.add_argument("--px", type=int, default=1568, help="输出图长边像素")
    a = ap.parse_args()
    if a.page < 1:
        ap.error("page must be >= 1")
    pdf = resolve_pdf(a.target)
    doc = pymupdf.open(pdf)
    kb.strip_watermark(doc)
    if a.page > len(doc):
        ap.error(f"PDF has only {len(doc)} pages")
    page = doc[a.page - 1]
    grid = tuple(map(int, a.grid.lower().split("x"))) if a.grid else None
    region = tuple(map(float, a.region.split(","))) if a.region else None
    if grid and (len(grid) != 2 or min(grid) < 1 or not 1 <= a.cell <= grid[0] * grid[1]):
        ap.error("invalid grid/cell")
    if region and (len(region) != 4 or not 0 <= region[0] < region[2] <= 1 or not 0 <= region[1] < region[3] <= 1):
        ap.error("invalid region")
    clip = clip_rect(page.rect, grid, a.cell, region)
    zoom = a.px / max(clip.width, clip.height)
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
    OUT_DIR.mkdir(exist_ok=True)
    suffix = f"_g{a.grid}c{a.cell}" if grid else ("_r" + a.region.replace(",", "-") if region else "")
    out = OUT_DIR / f"{pdf.parent.name}_{pdf.stem}_p{a.page:03d}{suffix}.png".replace(" ", "_")
    pix.save(out)
    print(out)


if __name__ == "__main__":
    main()
