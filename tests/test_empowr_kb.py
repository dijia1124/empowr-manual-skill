"""Tests for empowr_kb, run against the real manual PDFs (read-only).

Run:  ~/.venvs/empowr/bin/python -I -m pytest -q   (from tools/)
"""
import re
from pathlib import Path

import pymupdf
import pytest

import empowr_kb as kb

MANUAL = Path(__file__).resolve().parent.parent / "collections" / "technical" / "pdfs"
DOOR_LOCK = MANUAL / "技术增页（第五册）/2.14 门锁系统.pdf"
ENGINE_CTRL = MANUAL / "4B20J3发动机（下册）/1.2 控制系统.pdf"
WIRING = MANUAL / "电路图/09 各系统电路图.pdf"
ALIGNMENT = MANUAL / "技术增页（第二册）/3.3 四轮定位.pdf"

WM_MARKERS = ("汽修帮手", "qxbs1688", "扫码查询", "仅需168")


def _open_clean(path):
    doc = pymupdf.open(path)
    kb.strip_watermark(doc)
    return doc


def _real_text(page):
    """Page text minus watermark spans, judged by style (SimSun + red/orange)."""
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["font"] == "SimSun" and s["color"] in (0xFF0000, 0xDD6210):
                    continue
                out.append(s["text"])
    return "".join(out)


# --- watermark layer -------------------------------------------------------

@pytest.mark.parametrize("path,pno", [(DOOR_LOCK, 10), (ENGINE_CTRL, 100), (WIRING, 50)])
def test_strip_watermark_removes_overlay_and_keeps_content(path, pno):
    before = pymupdf.open(path)[pno - 1]
    expected = _real_text(before)
    doc = _open_clean(path)
    text = doc[pno - 1].get_text()
    assert not any(m in text for m in WM_MARKERS)
    assert "".join(text.split()) == "".join(expected.split())


def test_strip_watermark_reports_count():
    doc = pymupdf.open(DOOR_LOCK)
    assert kb.strip_watermark(doc) >= 1


# --- page classification / labels ----------------------------------------

def test_raster_page_detection():
    assert kb.is_raster_page(_open_clean(ALIGNMENT)[0])
    assert not kb.is_raster_page(_open_clean(DOOR_LOCK)[9])


def test_page_label_portrait_header():
    assert kb.page_label(_open_clean(DOOR_LOCK)[9]) == "2-585"
    assert kb.page_label(_open_clean(ENGINE_CTRL)[2]) == "1-7"


def test_page_label_landscape_wiring_footer():
    assert kb.page_label(_open_clean(WIRING)[49]) == "130"


# --- text helpers ---------------------------------------------------------

def test_join_cell_lines_joins_chinese_wraps():
    assert kb.join_cell_lines("初始化运行范\n围超限") == "初始化运行范围超限"


def test_join_cell_lines_keeps_list_items_apart():
    assert kb.join_cell_lines("1、检查弹簧是否脱落\n2、检查弹簧位\n置") == \
        "1、检查弹簧是否脱落<br>2、检查弹簧位置"


@pytest.mark.parametrize("frag", ["每周更新", "信qxbs1688", "汽修帮手在线资料库会员168/年", "扫码查询全球车型资料"])
def test_watermark_fragment_detected(frag):
    assert kb.is_watermark_fragment(frag)


@pytest.mark.parametrize("text", ["前舱电器盒", "7.5A", "UB-R07_87", "168", "2.15.1.1 诊断说明"])
def test_real_text_not_watermark(text):
    assert not kb.is_watermark_fragment(text)


# --- conversion -----------------------------------------------------------

@pytest.fixture(scope="module")
def door_md():
    return kb.convert_pdf(DOOR_LOCK, ocr=lambda page: [])


@pytest.fixture(scope="module")
def engine_md():
    return kb.convert_pdf(ENGINE_CTRL, ocr=lambda page: [], pages=range(96, 101))


def test_convert_has_no_watermark(door_md, engine_md):
    for md in (door_md, engine_md):
        assert not any(m in md for m in WM_MARKERS)


def test_convert_emits_numbered_headings(door_md):
    assert "\n### 2.14.1.7 左前车门锁不工作\n" in door_md


def test_convert_emits_page_markers(door_md):
    assert "〔页 2-585｜PDF p.10〕" in door_md


def test_convert_joins_wrapped_paragraph_lines(door_md):
    assert "这样还有助于确定客户描述的状况" in door_md


def test_convert_dtc_table_row_is_clean(engine_md):
    row = next(l for l in engine_md.splitlines() if l.startswith("| P033664 |"))
    assert "曲轴传感器脉宽信号不合理" in row
    assert "资料库" not in row and "168" not in row


def test_convert_merges_table_row_split_across_pages(engine_md):
    row = next(l for l in engine_md.splitlines() if l.startswith("| P165000 |"))
    assert "弹簧脱落造成声学阀卡死" in row
    assert "| 成声学阀卡死 |" not in engine_md


def test_convert_table_cells_keep_cjk_punctuation_in_place(engine_md):
    row = next(l for l in engine_md.splitlines() if l.startswith("| P165000 |"))
    assert "1、左侧阀体卡死<br>2、左侧控制器" in row
    row = next(l for l in engine_md.splitlines() if l.startswith("| U045281 |"))
    assert "Checksum或Rolling Count故障" in row
    assert "1、SRS损坏，不能正常传输信号给ECU" in row


def test_convert_raster_page_uses_ocr_and_flags_it():
    md = kb.convert_pdf(ALIGNMENT, ocr=lambda page: ["四轮定位 3-28", "3.3 四轮定位", "每周更新", "前轮外倾角 -20'±45'"])
    assert "〔页 3-28｜PDF p.1｜扫描页 OCR〕" in md
    assert "前轮外倾角" in md
    assert "每周更新" not in md
    assert "\n# 3.3 四轮定位\n" in md


# --- index ----------------------------------------------------------------

def test_index_lines_point_to_heading_line_and_page(tmp_path):
    import build_kb
    vol = tmp_path / "技术增页（第五册）"
    vol.mkdir()
    (vol / "2.14 门锁系统.md").write_text(
        "> 来源：`x.pdf`（共 2 页）\n\n〔页 2-576｜PDF p.1〕\n\n# 2.14 门锁系统\n\n正文\n\n"
        "〔页 2-585｜PDF p.10〕\n\n### 2.14.1.7 左前车门锁不工作\n", encoding="utf-8")
    lines = build_kb.index_lines(tmp_path)
    assert "- 2.14 门锁系统 — 技术增页（第五册）/2.14 门锁系统.md:5 · 页 2-576" in lines
    assert "    - 2.14.1.7 左前车门锁不工作 — 技术增页（第五册）/2.14 门锁系统.md:11 · 页 2-585" in lines


def test_resolve_pdf_accepts_md_paths():
    import page as page_tool
    want = MANUAL / "技术增页（第五册）/2.14 门锁系统.pdf"
    assert page_tool.resolve_pdf("kb/技术增页（第五册）/2.14 门锁系统.md") == want
    assert page_tool.resolve_pdf("技术增页（第五册）/2.14 门锁系统") == want
    assert page_tool.resolve_pdf(str(want)) == want


def test_convert_keeps_space_after_bare_list_number(door_md):
    assert "\n1 检查可能影响中控门锁系统操作的售后加装装置。\n" in door_md


LDW = MANUAL / "技术增页（第五册）/2.5 车道偏移预警系统.pdf"


def test_heading_inside_detected_table_is_split_out():
    # find_tables merges "步骤7 诊断结束" box + next heading + DTC table into one grid
    md = kb.convert_pdf(ENGINE_CTRL, ocr=lambda page: [], pages=[419])
    assert re.search(r"\n### 1\.2\.5\.97 DTC ?：P165000，P165200", md)
    assert "| P165000 | 声品质功能阀1初始运行极限不在预期范围 |" in md
    assert "\n步骤7 诊断结束。\n" in md
    assert not re.search(r"^\| *1\.2\.5\.97", md, re.M)


def test_heading_as_first_table_row_is_split_out():
    md = kb.convert_pdf(LDW, ocr=lambda page: [], pages=[38])
    assert "\n### 2.5.1.19 DTC：B29964C\n" in md
    assert "| 故障诊断代码 | DTC定义 |\n| --- | --- |\n| B29964C | 摄像头内部温度过高 |" in md


@pytest.mark.parametrize("raw,clean", [
    ("仅雷168/年，每周更新", ""),
    ("仅需166/年。每周更新", ""),
    ("仅需168/车，每周更新", ""),
    ("仅需16车每更新", ""),
    ("G113 会员根168/年，", "G113"),
    ("会员员58/ 电阻标准值：小", "电阻标准值：小"),
    ("会员仅168/年，徒", ""),
    ("会员仅1687", ""),
    ("会员", ""),
    ("汽修邦手在线 每周再新", ""),
    ("科库，每周更新9", ""),
    ("仅需拆下固定螺栓即可", "仅需拆下固定螺栓即可"),
    ("标准电压：2.17~3.6V", "标准电压：2.17~3.6V"),
    ("8", "8"),
    ("汽修帮天窗关闭在线资", "天窗关闭"),
    ("汽修春 测量后风窗除雾加热器", "测量后风窗除雾加热器"),
    ("汽修帮 RMA65-11-1", "RMA65-11-1"),
    ("0 15AIG2 电源 汽修帮 30", "0 15AIG2 电源 30"),
    ("汽修帮 线资", ""),
    ("汽修帮于", ""),
    ("气修书手在线资", ""),
    ("修帮手在线资 每周更", ""),
    ("在线资 母周更新BCAN-H", "BCAN-H"),
    ("剂直接喷射到气道及阀板上在线资 (由于清洗剂是液体具有", "剂直接喷射到气道及阀板上 (由于清洗剂是液体具有"),
    ("每周检查轮胎气压", "每周检查轮胎气压"),
    ("B 微信", ""),
    ("微信xbs1688", ""),
    ("微信q51688", ""),
    ("微信qxos1688 9", ""),
    ("周更新确认电阻值是否符合标准值。", "确认电阻值是否符合标准值。"),
    ("A检查火花塞间隙是否过大。周更新", "A检查火花塞间隙是否过大。"),
    ("周更新否 从其它症状查找故障原因。", "否 从其它症状查找故障原因。"),
    ("周更新A1688版权", ""),
    ("手在身资 周更新又168 微信 S1688", ""),
    ("检查四周更换垫片", "检查四周更换垫片"),
    ("电阻 1680Ω", "电阻 1680Ω"),
    ("RMA65-02-1688", "RMA65-02-1688"),
    ("安装程序以倒序进行。bs1688", "安装程序以倒序进行。"),
])
def test_scrub_ocr_watermark(raw, clean):
    assert kb.scrub_ocr_line(raw) == clean


def test_convert_scrubs_garbled_watermark_in_ocr_lines():
    md = kb.convert_pdf(ALIGNMENT, ocr=lambda page: ["四轮定位 3-28", "仅雷168/年，每周更新", "G113 会员根168/年，"])
    assert "168" not in md and "\nG113\n" in md


def test_toc_entry_with_dot_leader_is_not_a_heading():
    assert kb._heading("1.1 警告和注意事项................................... 1-5 1.3.3 系统工作原理.......... 1-33") is None
    assert kb._heading("1.2.5.6 DTC：P049900，P049800......")["text"] == "1.2.5.6 DTC：P049900，P049800......"


def test_navy_toc_page_converts_without_dot_leader_headings():
    md = kb.convert_pdf(MANUAL / "4B20J3发动机（上册）/1.0 目录.pdf", ocr=lambda page: [], pages=[3])
    assert "1.1 警告和注意事项" in md
    assert not re.search(r"^#+ .*[.…]{4,}\s*\d+-\d+", md, re.M)


# --- cross-page table continuation (unit) ---------------------------------

def _prev():
    return [["H1", "H2"], ["a", "b"]]


def test_continuation_repeated_header_only_is_dropped():
    assert kb._merge_continuation(_prev(), [["H1", "H2"]]) is None


def test_continuation_row_folds_into_previous_page():
    prev = [["H1", "H2"], ["a", "弹簧脱落造"]]
    assert kb._merge_continuation(prev, [["H1", "H2"], ["", "成声学阀卡死"]]) is None
    assert prev[-1] == ["a", "弹簧脱落造成声学阀卡死"]


def test_single_row_box_after_a_table_is_kept():
    # e.g. a "步骤3 | 检查…" box at the top of a page whose previous page ended in a table
    assert kb._merge_continuation(_prev(), [["步骤3", "检查"]]) == [["步骤3", "检查"]]


def test_continuation_without_repeated_header_gets_header_back():
    assert kb._merge_continuation(_prev(), [["", "c"], ["d", "e"]]) == [["H1", "H2"], ["d", "e"]]
