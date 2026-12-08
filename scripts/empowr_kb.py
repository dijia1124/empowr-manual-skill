"""Convert the EmpowR service-manual PDFs into a grep-friendly Markdown knowledge base.

Two page kinds exist in the corpus:
  * vector pages (text layer present) — the reseller watermark is a separate Form
    XObject drawn last on the page; blanking it removes the overlay text and QR code.
  * full-page raster scans (no text layer) — watermark is baked in, so we OCR and
    drop watermark fragments by string match.
"""
import re
import unicodedata
from pathlib import Path

import pymupdf

MANUAL_ROOT = Path(__file__).resolve().parent.parent / "collections" / "technical" / "pdfs"

WM_SENTENCES = [
    "汽修帮手在线资料库,每周更新",
    "会员仅168/年，微信qxbs1688",
    "汽修帮手在线资料库会员168/年，全球车型资料免费查询（扫码右边二维码即可查看）",
    "扫码查询全球车型资料",
    "仅需168/年，每周更新",
]
_WM_STRONG = re.compile(r"汽修帮手|qxbs|扫码|二维码|资料库")
FOOTER_RE = re.compile(r"^广汽传祺\s*2022$")
HEADING_RE = re.compile(r"^(\d+(?:\.\d+)+)\s*(\S.*)$")
LABEL_RE = re.compile(r"(?<![\d.\-])\d{1,2}-\d{1,4}(?![\d\-])")
NAVY = 0x000080
# Starts of lines/cell segments that begin a new item rather than continue a wrapped line.
LIST_RE = re.compile(r"^(\d+[、)）]|\d+\.(?!\d)|[（(]\d+[)）]|[A-Z](\s|、|\.(?!\d))|[-•·●▪]|步骤\s*\d|注意|警告|提示|小心)")


def _norm(s):
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[\W_]+", "", s)


_WM_NORM = [_norm(s) for s in WM_SENTENCES]


def is_watermark_fragment(text):
    """True if text is (a piece of) the reseller watermark/advert."""
    if _WM_STRONG.search(unicodedata.normalize("NFKC", text)):
        return True
    n = _norm(text)
    return len(n) >= 4 and any(n in w for w in _WM_NORM)


# OCR misreads the baked-in watermark ("仅雷166/车", "会员根168/年", "汽修邦手") so exact
# matching misses it; these patterns cut the pieces out and keep the rest of the line.
# "仅需" alone is common manual wording, so it only counts when followed by digits.
_WM_FUZZY = [re.compile(p) for p in (
    r"会员\S{0,2}\s*(\d{1,4}\s*[/／]?\s*[年车42]?[，,。]?)?",
    r"仅[需雷]\s*\d{1,4}\s*[/／]?\s*[年车42]?[，,。]?",
    r"每周?[更再]新\S?",
    r"[每母]周[更再]新?",
    r"周[更再]新",
    r"微信\S*",
    r"(?<![\d\-])[A-Za-z]{0,4}1688(?!\d)(版权)?",  # not figure IDs like RMA65-02-1688
    r"手在\S{0,2}资",
    r"又168(?!\d)",
    r"[汽气久]?修[帮邦书春]手?",
    r"汽修\S{0,2}手(在线)?(资料库)?",
    r"汽修[帮邦春][于手]?",
    r"在线资料?库?",
    r"(?<!\S)[线找]资(?!\S)",
    r"[科料]库[，,]?",
    r"(全球)?车型资料(免费查询)?",
)]


def scrub_ocr_line(text):
    """Remove (garbled) watermark pieces from an OCR line; '' if nothing real is left."""
    out = text
    for p in _WM_FUZZY:
        out = p.sub(" ", out)
    out = re.sub(r"\s+", " ", out).strip()
    if out != text.strip() and len(_norm(out)) <= 2:
        return ""
    return "" if is_watermark_fragment(out) else out


def strip_watermark(doc):
    """Blank the watermark Form XObject(s) in-place. Returns how many were blanked."""
    blanked = set()
    for page in doc:
        xobjs = page.get_xobjects()  # (xref, name, invoker, bbox)
        top = {name: xref for xref, name, invoker, _ in xobjs if invoker == 0}
        content = b"".join(doc.xref_stream(x) or b"" for x in page.get_contents())
        names = re.findall(rb"/([^\s/\[\]<>()]+)\s+Do\b", content)
        if not names:
            continue
        xref = top.get(names[-1].decode("latin-1"))
        if xref is None or xref in blanked:
            continue
        children = [n for _, n, inv, _ in xobjs if inv == xref]
        if children and all(n.startswith("KSPX") for n in children):
            doc.update_stream(xref, b"")
            blanked.add(xref)
    return len(blanked)


def is_raster_page(page):
    if page.get_text().strip():
        return False
    area = page.rect.width * page.rect.height
    return any(pymupdf.Rect(i["bbox"]).get_area() >= 0.8 * area for i in page.get_image_info())


def _portrait(page):
    return page.rect.height > page.rect.width


def _spans(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["text"].strip():
                    out.append(s)
    return out


def _is_header(s, page):
    y0, y1 = s["bbox"][1], s["bbox"][3]
    if _portrait(page):
        return y1 <= 57 or y0 >= 784
    return y0 >= page.rect.height - 35


def page_label(page):
    """Printed page label: '2-585' from a portrait header, '130' from a wiring-diagram footer."""
    marg = [s for s in _spans(page) if _is_header(s, page)]
    if _portrait(page):
        for s in marg:
            if s["bbox"][3] <= 57 and LABEL_RE.fullmatch(s["text"].strip()):
                return s["text"].strip()
        m = LABEL_RE.search("".join(s["text"] for s in marg if s["bbox"][3] <= 57))
        return m.group(0) if m else None
    for s in sorted(marg, key=lambda s: s["bbox"][0]):
        if s["text"].strip().isdigit():
            return s["text"].strip()
    return None


def _glue(a, b):
    """Concatenate two wrapped fragments: no space for CJK, a space between ASCII words."""
    if a and b and a[-1].isascii() and a[-1].isalnum() and b[0].isascii() and b[0].isalnum():
        return a + " " + b
    return a + b


def join_cell_lines(text):
    """Undo line wrapping inside a table cell; keep list items on separate <br> lines."""
    out = ""
    for seg in (s.strip() for s in text.split("\n")):
        if not seg:
            continue
        if not out:
            out = seg
        elif LIST_RE.match(seg):
            out += "<br>" + seg
        else:
            out = _glue(out, seg)
    return out


# --- page → blocks ---------------------------------------------------------

def _center_in(s, rect):
    return rect.contains(pymupdf.Point((s["bbox"][0] + s["bbox"][2]) / 2, (s["bbox"][1] + s["bbox"][3]) / 2))


def _cell_text(spans, bbox):
    if bbox is None:
        return ""
    r = pymupdf.Rect(bbox)
    return join_cell_lines("\n".join(l["text"] for l in _lines([s for s in spans if _center_in(s, r)])))


def _is_heading_line(l):
    return l["navy"] and l["size"] >= 11.5 and _heading(l["text"]) is not None


def _tables(page, spans):
    # Cell text comes from our own span→line clustering: Table.extract() splits CJK
    # punctuation (、，) onto separate lines because their glyph boxes are shorter.
    if not _portrait(page):
        return []  # wiring diagrams: boxes are not tables
    head_ys = [(l["y0"] + l["y1"]) / 2 for l in _lines(spans) if _is_heading_line(l)]
    keep = []
    for t in page.find_tables().tables:
        # find_tables can fuse a step box, the next section heading and its DTC table
        # into one grid: cut at heading rows and leave the heading to the text flow.
        groups = [[]]
        for row in t.rows:
            rb = pymupdf.Rect(row.bbox)
            if any(rb.y0 - 1 <= y <= rb.y1 + 1 for y in head_ys):
                groups.append([])
            else:
                groups[-1].append(row)
        for g in filter(None, groups):
            rows = [[_cell_text(spans, c) for c in row.cells] for row in g]
            used = [i for i in range(len(rows[0])) if any(r[i] for r in rows)]
            rows = [[r[i] for i in used] for r in rows]
            cells = [c for r in rows for c in r]
            if len(used) < 2 or sum(bool(c) for c in cells) < 0.4 * len(cells):
                continue
            bbox = pymupdf.Rect(g[0].bbox)
            for row in g[1:]:
                bbox |= pymupdf.Rect(row.bbox)
            keep.append({"bbox": bbox, "rows": rows})
    return keep


def _lines(spans):
    """Cluster spans into visual lines (top-to-bottom, left-to-right)."""
    lines = []
    for s in sorted(spans, key=lambda s: ((s["bbox"][1] + s["bbox"][3]) / 2, s["bbox"][0])):
        yc = (s["bbox"][1] + s["bbox"][3]) / 2
        if lines and abs(yc - lines[-1]["yc"]) <= 0.5 * min(s["size"], lines[-1]["size"]):
            lines[-1]["spans"].append(s)
        else:
            lines.append({"yc": yc, "size": s["size"], "spans": [s]})
    out = []
    for ln in lines:
        sp = sorted(ln["spans"], key=lambda s: s["bbox"][0])
        text = sp[0]["text"].strip()
        for prev, s in zip(sp, sp[1:]):
            gap = s["bbox"][0] - prev["bbox"][2]
            spaced = s["text"][:1].isspace() or prev["text"][-1:].isspace()
            text += (" " if gap > 0.8 * s["size"] or spaced else "") + s["text"].strip()
        out.append({
            "x0": sp[0]["bbox"][0], "x1": max(s["bbox"][2] for s in sp),
            "y0": min(s["bbox"][1] for s in sp), "y1": max(s["bbox"][3] for s in sp),
            "size": max(s["size"] for s in sp),
            "navy": all(s["color"] == NAVY for s in sp), "text": text,
        })
    return out


def _heading(text):
    m = HEADING_RE.match(text)
    if not m or re.search(r"[.…]{4,}\s*\d+-\d+", text):  # TOC entry: dot leader + page label
        return None
    level = min(max(m.group(1).count("."), 1), 6)
    return {"kind": "heading", "level": level, "text": f"{m.group(1)} {m.group(2).strip()}"}


def page_blocks(page):
    """Blocks of a (watermark-stripped) vector page, in reading order."""
    body = [s for s in _spans(page) if not _is_header(s, page)]
    tables = _tables(page, body)
    lines = _lines([s for s in body if not any(_center_in(s, t["bbox"]) for t in tables)])
    right = max((l["x1"] for l in lines), default=0)
    items = [(l["y0"], "line", l) for l in lines] + [(t["bbox"].y0, "table", t) for t in tables]
    blocks, prev = [], None
    for _, kind, it in sorted(items, key=lambda x: x[0]):
        if kind == "table":
            blocks.append({"kind": "table", "rows": it["rows"]})
            prev = None
            continue
        text = it["text"]
        if not _portrait(page) and it["y0"] < 32:
            blocks.append({"kind": "heading", "level": 2, "text": text})
            prev = None
            continue
        if _is_heading_line(it):
            blocks.append(_heading(text))
            prev = None
            continue
        if it["navy"] and it["size"] >= 11.5:
            blocks.append({"kind": "text", "text": f"**{text}**"})
            prev = None
            continue
        if (prev and blocks and blocks[-1]["kind"] == "text"
                and prev["x1"] >= right - 1.5 * prev["size"]
                and it["x0"] <= prev["x0"] + 3 * it["size"]
                and not LIST_RE.match(text)):
            blocks[-1]["text"] = _glue(blocks[-1]["text"], text)
        else:
            blocks.append({"kind": "text", "text": text})
        prev = it
    return blocks


def ocr_blocks(lines, chapter):
    """Blocks from OCR lines of a raster page; headings only if they belong to this chapter."""
    blocks = []
    for text in lines:
        text = text.strip()
        if not text or is_watermark_fragment(text) or FOOTER_RE.match(text):
            continue
        h = _heading(text)
        if h and chapter and (h["text"].split()[0] + ".").startswith(chapter + ".") \
                and re.match(r"[一-鿿]", h["text"].split(" ", 1)[1]):
            blocks.append(h)
        else:
            blocks.append({"kind": "text", "text": text})
    return blocks


# --- document ------------------------------------------------------------

def _merge_continuation(prev_rows, rows):
    """A table at the top of a page continuing the previous page's table: fold a leading
    row with empty first cell into the previous last row (mutating prev_rows).
    Returns the rows still to render here, or None if only a header is left."""
    if len(prev_rows[0]) != len(rows[0]):
        return rows
    repeated = rows[0] == prev_rows[0]
    start = 1 if repeated else 0
    if start < len(rows) and not rows[start][0] and any(rows[start]):
        last = prev_rows[-1]
        for i, c in enumerate(rows[start]):
            if c:
                last[i] = (last[i] + "<br>" + c) if (last[i] and LIST_RE.match(c)) else _glue(last[i], c)
        rest = rows[start + 1:]
        return [list(prev_rows[0])] + rest if rest else None
    return None if repeated and len(rows) == 1 else rows


def _render_table(rows):
    esc = [[c.replace("|", "\\|") for c in r] for r in rows]
    if len(esc) == 1:
        return " ".join(c for c in esc[0] if c)
    out = ["| " + " | ".join(esc[0]) + " |", "|" + " --- |" * len(esc[0])]
    out += ["| " + " | ".join(r) + " |" for r in esc[1:]]
    return "\n".join(out)


def convert_pdf(path, ocr=None, pages=None):
    """Return Markdown for one manual PDF. `ocr(page) -> [line, ...]` handles raster pages;
    `pages` optionally limits conversion to these 1-based PDF page numbers."""
    path = Path(path)
    doc = pymupdf.open(path)
    strip_watermark(doc)
    chapter = path.stem.split()[0] if re.fullmatch(r"\d+(\.\d+)*", path.stem.split()[0]) else None
    ocr = ocr or rapid_ocr
    out = [f"> 来源：`{path.parent.name}/{path.name}`（共 {len(doc)} 页）"]
    last_table = None  # rows of the last block emitted, if it was a table
    for pno in pages or range(1, len(doc) + 1):
        page = doc[pno - 1]
        if is_raster_page(page):
            lines = [c for c in map(scrub_ocr_line, ocr(page)) if c]
            label = None
            for i, l in enumerate(lines[:2]):
                m = LABEL_RE.search(l)
                if m:
                    label = m.group(0)
                    if len(l) <= 20:
                        lines = lines[:i] + lines[i + 1:]
                    break
            blocks = ocr_blocks(lines, chapter)
            marker = f"〔页 {label}｜PDF p.{pno}｜扫描页 OCR〕" if label else f"〔PDF p.{pno}｜扫描页 OCR〕"
        else:
            label = page_label(page)
            blocks = page_blocks(page)
            marker = f"〔页 {label}｜PDF p.{pno}〕" if label else f"〔PDF p.{pno}〕"
        if blocks and blocks[0]["kind"] == "table" and last_table:
            rows = _merge_continuation(last_table, blocks[0]["rows"])
            if rows is None:
                blocks = blocks[1:]
            else:
                blocks[0]["rows"] = rows
        out.append({"kind": "text", "text": marker})
        out.extend(blocks)
        if blocks:
            last_table = blocks[-1]["rows"] if blocks[-1]["kind"] == "table" else None
    # Render only at the end: continuation merges mutate earlier pages' table rows.
    return "\n\n".join(_render(b) for b in out) + "\n"


def _render(b):
    if isinstance(b, str):
        return b
    if b["kind"] == "heading":
        return "#" * b["level"] + " " + b["text"]
    if b["kind"] == "table":
        return _render_table(b["rows"])
    return b["text"]


# --- OCR -------------------------------------------------------------------

_ENGINE = None


def rapid_ocr(page, dpi=200):
    """OCR a raster page with RapidOCR; returns text lines with wrapped prose re-joined."""
    global _ENGINE
    import numpy as np
    if _ENGINE is None:
        import logging
        from rapidocr import RapidOCR
        _ENGINE = RapidOCR()
        logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    pix = page.get_pixmap(dpi=dpi)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)[:, :, 2::-1]
    r = _ENGINE(np.ascontiguousarray(img))
    if r.boxes is None:
        return []
    boxes = []
    for box, txt in zip(r.boxes, r.txts):
        txt = scrub_ocr_line(txt)
        if not txt:
            continue
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        boxes.append({"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), "text": txt})
    rows = []
    for b in sorted(boxes, key=lambda b: ((b["y0"] + b["y1"]) / 2, b["x0"])):
        yc, h = (b["y0"] + b["y1"]) / 2, b["y1"] - b["y0"]
        if rows and abs(yc - rows[-1]["yc"]) <= 0.5 * min(h, rows[-1]["h"]):
            rows[-1]["boxes"].append(b)
        else:
            rows.append({"yc": yc, "h": h, "boxes": [b]})
    right = max((b["x1"] for b in boxes), default=0)
    lines, prev = [], None
    for row in rows:
        bs = sorted(row["boxes"], key=lambda b: b["x0"])
        text = bs[0]["text"]
        for a, b in zip(bs, bs[1:]):
            text += (" " if b["x0"] - a["x1"] > 0.8 * row["h"] else "") + b["text"]
        cur = {"x0": bs[0]["x0"], "x1": bs[-1]["x1"], "h": row["h"]}
        if (prev and prev["x1"] >= right - 2 * prev["h"] and cur["x0"] <= prev["x0"] + 3 * cur["h"]
                and not LIST_RE.match(text) and not HEADING_RE.match(text)):
            lines[-1] = _glue(lines[-1], text)
        else:
            lines.append(text)
        prev = cur
    return lines
