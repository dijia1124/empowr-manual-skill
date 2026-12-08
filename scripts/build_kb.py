"""Build the Markdown knowledge base from the manual PDFs.

Writes kb/<册>/<章>.md, then regenerates kb/CATALOG.md (one line per file) and
kb/INDEX.md (every heading with file:line and printed page) from what is in kb/.

  .venv/bin/python -I scripts/build_kb.py                  # all volumes
  .venv/bin/python -I scripts/build_kb.py --only 技术增页（第五册）
  .venv/bin/python -I scripts/build_kb.py --files "电路图/02 电器盒"
  .venv/bin/python -I scripts/build_kb.py --index-only
"""
import argparse
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import empowr_kb as kb  # noqa: E402

KB_ROOT = Path(__file__).resolve().parent.parent / "collections" / "technical" / "kb"
MARKER_RE = re.compile(r"^〔(?:页 (\S+)｜)?PDF p\.(\d+)")
MD_HEADING_RE = re.compile(r"^(#{1,6}) (.+)$")


def natural_key(p):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", p.name)]


def _convert(pdf, out):
    t = time.time()
    md = kb.convert_pdf(pdf)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    return pdf, md.count("扫描页 OCR〕"), time.time() - t


def _md_files(root):
    return [f for d in sorted((d for d in root.iterdir() if d.is_dir()), key=natural_key)
            for f in sorted(d.glob("*.md"), key=natural_key)]


def index_lines(root):
    """Heading lines for INDEX.md: '<indent>- <heading> — <册>/<章>.md:<line> · 页 <label>'."""
    out = []
    for f in _md_files(root):
        rel = f"{f.parent.name}/{f.name}"
        label = None
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = MARKER_RE.match(line)
            if m:
                label = m.group(1) or f"PDF p.{m.group(2)}"
                continue
            h = MD_HEADING_RE.match(line)
            if h:
                indent = "  " * (len(h.group(1)) - 1)
                out.append(f"{indent}- {h.group(2)} — {rel}:{n}" + (f" · 页 {label}" if label else ""))
    return out


def catalog_lines(root):
    out, vol = [], None
    for f in _md_files(root):
        if f.parent.name != vol:
            vol = f.parent.name
            out += ["", f"## {vol}", ""]
        text = f.read_text(encoding="utf-8")
        labels = [m.group(1) for m in map(MARKER_RE.match, text.splitlines()) if m and m.group(1)]
        pages = re.search(r"共 (\d+) 页", text)
        ocr = text.count("扫描页 OCR〕")
        span = f"页 {labels[0]} ~ {labels[-1]}" if labels else "无印刷页码"
        out.append(f"- {f.stem} — `{f.parent.name}/{f.name}` · {pages.group(1) if pages else '?'} 页 · {span}"
                   + (f" · 含 {ocr} 页扫描 OCR" if ocr else ""))
    return out


def write_indexes(root):
    (root / "INDEX.md").write_text(
        "# EmpowR 维修手册 · 标题索引\n\n"
        "自动生成。每行：标题 — <册>/<章>.md:<行号> · 印刷页码。用 grep 搜关键词，再用 Read 的 offset 跳到该行。\n\n"
        + "\n".join(index_lines(root)) + "\n", encoding="utf-8")
    (root / "CATALOG.md").write_text(
        "# EmpowR 维修手册 · 文件目录\n\n自动生成。每个 PDF 章节一行。\n"
        + "\n".join(catalog_lines(root)) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=kb.MANUAL_ROOT)
    ap.add_argument("--out", type=Path, default=KB_ROOT)
    ap.add_argument("--only", nargs="*", help="volume directory names to (re)build")
    ap.add_argument("--files", nargs="*", help='"<册>/<章>" stems to (re)build, e.g. "电路图/02 电器盒"')
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--index-only", action="store_true")
    a = ap.parse_args()
    if a.jobs < 1:
        ap.error("--jobs must be positive")
    if not a.index_only and not any(a.src.glob("*/*.pdf")):
        ap.error("no chapter PDFs found; download the technical module first")
    a.out.mkdir(parents=True, exist_ok=True)
    if not a.index_only:
        # largest first so the 400+ page chapters don't start last and stretch the run
        pdfs = sorted((p for p in a.src.glob("*/*.pdf")
                       if (not a.only or p.parent.name in a.only)
                       and (not a.files or f"{p.parent.name}/{p.stem}" in {f.removesuffix(".md") for f in a.files})),
                      key=lambda p: -p.stat().st_size)
        with ProcessPoolExecutor(a.jobs) as ex:
            futs = [ex.submit(_convert, p, a.out / p.parent.name / (p.stem + ".md")) for p in pdfs]
            for i, fut in enumerate(as_completed(futs), 1):
                pdf, ocr, dt = fut.result()
                print(f"[{i}/{len(pdfs)}] {dt:6.1f}s ocr={ocr:3d} {pdf.parent.name}/{pdf.name}", flush=True)
    write_indexes(a.out)
    print("wrote", a.out / "INDEX.md", a.out / "CATALOG.md")


if __name__ == "__main__":
    main()
