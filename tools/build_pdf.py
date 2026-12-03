#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_pdf.py — 将 analysis.md 渲染为 analysis.pdf (reportlab + 中文字体)。
用法: python tools/build_pdf.py [src.md] [out.pdf]
打印 PAGES / BYTES 供日志记录。
"""
import os
import re
import sys

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak)

# 跨平台中文字体候选（路径, subfontIndex），按顺序取第一个存在的。
CJK_FONT_CANDIDATES = [
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 0),
    ("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc", 0),
    ("C:/Windows/Fonts/msyh.ttc", 0),
    ("C:/Windows/Fonts/simsun.ttc", 0),
    ("C:/Windows/Fonts/simhei.ttf", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
]

# 解析结果：实际使用的字体路径（供日志记录）
RESOLVED_FONT = None


def resolve_cjk_font():
    """按候选列表解析中文字体；环境变量 CJK_FONT_PATH 优先覆盖。"""
    env = os.environ.get("CJK_FONT_PATH")
    if env and os.path.exists(env):
        return env, 0
    for p, idx in CJK_FONT_CANDIDATES:
        if os.path.exists(p):
            return p, idx
    raise SystemExit(
        "no CJK font found; set CJK_FONT_PATH to a .ttc/.ttf with Chinese glyphs")


def register_cjk():
    global RESOLVED_FONT
    path, idx = resolve_cjk_font()
    if path.lower().endswith(".ttc"):
        pdfmetrics.registerFont(TTFont("CJK", path, subfontIndex=idx))
    else:
        pdfmetrics.registerFont(TTFont("CJK", path))
    RESOLVED_FONT = path
    return "CJK"


def parse_md(text):
    """返回 block 列表: (kind, payload)。kind in heading/para/quote/bullet/table/hr."""
    blocks = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            blocks.append(("blank", None))
            i += 1
            continue
        if s.startswith("### "):
            blocks.append(("h3", s[4:].strip()))
        elif s.startswith("## "):
            blocks.append(("h2", s[3:].strip()))
        elif s.startswith("# "):
            blocks.append(("h1", s[2:].strip()))
        elif s.startswith("> "):
            blocks.append(("quote", s[2:].strip()))
        elif s == "---":
            blocks.append(("hr", None))
        elif s.startswith("| "):
            # 收集连续表格行
            tbl = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                cells = [c.strip() for c in row.strip("|").split("|")]
                # 跳过分隔行 | --- |
                if all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                    i += 1
                    continue
                tbl.append(cells)
                i += 1
            blocks.append(("table", tbl))
            continue
        elif s.startswith("- ") or s.startswith("* "):
            blocks.append(("bullet", s[2:].strip()))
        elif re.match(r"^\d+\.\s+", s):
            blocks.append(("bullet", s))
        else:
            blocks.append(("para", s))
        i += 1
    return blocks


def build(md_path, pdf_path):
    with open(md_path, "r", encoding="utf-8") as f:
        text = f.read()
    font = register_cjk()

    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font,
                          fontSize=10.2, leading=16.5, spaceAfter=5)
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName=font,
                        fontSize=17, leading=23, spaceAfter=8, textColor=colors.HexColor("#1a3c6e"))
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=font,
                        fontSize=12.5, leading=18, spaceBefore=8, spaceAfter=4,
                        textColor=colors.HexColor("#24486f"))
    h3 = ParagraphStyle("h3", parent=styles["Heading3"], fontName=font,
                        fontSize=10.5, leading=16, spaceBefore=6, spaceAfter=3,
                        textColor=colors.HexColor("#333333"))
    quote = ParagraphStyle("quote", parent=body, fontName=font, fontSize=8.6,
                           leading=13, textColor=colors.HexColor("#555555"),
                           leftIndent=10, borderPadding=2)
    cell = ParagraphStyle("cell", parent=body, fontName=font, fontSize=8,
                          leading=11, spaceAfter=0)
    cellh = ParagraphStyle("cellh", parent=cell, fontName=font, fontSize=8.5,
                           leading=12, textColor=colors.white)

    def esc(t):
        return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def fmt(t):
        # 先转义, 再把 **粗体** 转为 <b>, `代码` 转为加粗
        s = esc(t)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"`([^`]+)`", r"<b>\1</b>", s)
        return s

    flow = []
    # ---- 封面页 ----
    cover_title = ParagraphStyle("cover_title", parent=styles["Title"], fontName=font,
                                 fontSize=25, leading=34, spaceBefore=120,
                                 textColor=colors.HexColor("#1a3c6e"))
    cover_sub = ParagraphStyle("cover_sub", parent=body, fontName=font,
                               fontSize=12.5, leading=22,
                               textColor=colors.HexColor("#41546b"))
    cover_meta = ParagraphStyle("cover_meta", parent=body, fontName=font,
                                fontSize=10, leading=17,
                                textColor=colors.HexColor("#666666"))
    flow.append(Paragraph("会员空间平台", cover_title))
    flow.append(Paragraph("商标注册类别分析报告", cover_title))
    flow.append(Spacer(1, 18))
    flow.append(Paragraph("第 9、35、41、42 类 · 群组 / 项目 / 业务场景 / 优先级", cover_sub))
    flow.append(Spacer(1, 60))
    flow.append(Paragraph("项目代号：S1-BRAND-015", cover_meta))
    flow.append(Paragraph("阶段：Stage i 蓝图与命名 · 模块：品牌：定位与主张", cover_meta))
    flow.append(Paragraph("文档类型：商标类别分析表 + 分批注册优先级建议", cover_meta))
    flow.append(Paragraph("依据：《类似商品和服务区分表》（基于尼斯分类）", cover_meta))
    flow.append(PageBreak())

    blocks = parse_md(text)
    # 封面已含标题与元信息, 正文页去掉重复的 H1 与"项目代号"行
    cleaned = []
    dropped_h1 = False
    for kind, payload in blocks:
        if kind == "h1" and not dropped_h1:
            dropped_h1 = True
            continue
        if kind == "quote" and payload.startswith("项目代号："):
            continue
        cleaned.append((kind, payload))
    blocks = cleaned
    for kind, payload in blocks:
        if kind == "h1":
            flow.append(Paragraph(fmt(payload), h1))
        elif kind == "h2":
            flow.append(Paragraph(fmt(payload), h2))
        elif kind == "h3":
            flow.append(Paragraph(fmt(payload), h3))
        elif kind == "quote":
            flow.append(Paragraph(fmt(payload), quote))
        elif kind == "bullet":
            prefix = "" if re.match(r"^\d+\.\s", payload) else "• "
            flow.append(Paragraph(prefix + fmt(payload), body))
        elif kind == "para":
            flow.append(Paragraph(fmt(payload), body))
        elif kind == "hr":
            flow.append(Spacer(1, 4))
        elif kind == "blank":
            flow.append(Spacer(1, 4))
        elif kind == "table":
            rows = payload
            if not rows:
                continue
            data = []
            for r, row in enumerate(rows):
                st = cellh if r == 0 else cell
                data.append([Paragraph(fmt(c), st) for c in row])
            ncol = max(len(r) for r in rows)
            # 规范化列数
            for d in data:
                while len(d) < ncol:
                    d.append(Paragraph("", cell))
            avail = A4[0] - 2 * 15 * mm
            if ncol == 5:
                widths = [0.09, 0.10, 0.30, 0.40, 0.11]
            else:
                widths = [1.0 / ncol] * ncol
            colw = [avail * w for w in widths]
            t = Table(data, colWidths=colw, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24486f")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#bbbbbb")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef3f8")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            flow.append(Spacer(1, 3))
            flow.append(t)
            flow.append(Spacer(1, 6))

    doc = SimpleDocTemplate(pdf_path, pagesize=A4,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=14 * mm, bottomMargin=14 * mm,
                            title="会员空间平台·商标注册类别分析",
                            author="ClawForge delivery")

    # 用 canvasmaker 统计页数
    from reportlab.pdfgen import canvas as _canvas

    class NumberedCanvas(_canvas.Canvas):
        def __init__(self, *a, **k):
            _canvas.Canvas.__init__(self, *a, **k)
            self._saved = []

        def showPage(self):
            self._saved.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._saved)
            for state in self._saved:
                self.__dict__.update(state)
                self._draw_footer(total)
                _canvas.Canvas.showPage(self)
            _canvas.Canvas.save(self)

        def _draw_footer(self, total):
            self.setFont(font, 8)
            self.setFillColor(colors.HexColor("#888888"))
            self.drawRightString(A4[0] - 15 * mm, 8 * mm,
                                 "第 %d / %d 页" % (self._pageNumber, total))

    doc.build(flow, canvasmaker=NumberedCanvas)

    size = os.path.getsize(pdf_path)
    # 统计页数
    pages = 0
    with open(pdf_path, "rb") as f:
        raw = f.read()
    m = re.search(rb"/Type\s*/Pages[^>]*?/Count\s+(\d+)", raw)
    if not m:
        m = re.search(rb"/Count\s+(\d+)", raw)
    if m:
        pages = int(m.group(1))
    return pages, size


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    md = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "analysis.md")
    pdf = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "analysis.pdf")
    pages, size = build(md, pdf)
    print("PDF: %s" % pdf)
    print("FONT: %s" % (RESOLVED_FONT or "unknown"))
    print("PAGES: %d" % pages)
    print("BYTES: %d" % size)
    print("BUILD: OK")


if __name__ == "__main__":
    main()
