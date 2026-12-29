#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-dependency pure Python 3.12 schema validator & styled OOXML Word (.docx)
report exporter for the `bazi-ziping-pro` and `bazi-ziping-life` plugins.

Features:
  1. --strict validation against each skill's exact frozen heading skeleton,
     required subheadings, non-medical disclaimer (for Life natal), and
     zero meta-leakage rules (rejecting drifted chapters such as "原局格局深析").
  2. Publication-grade .docx output (Ziping Gold #C89B3C & Deep Slate #1E293B,
     微软雅黑 typography, gold-accented section bars, shaded callout quote boxes,
     crisp alternating tables, bold/italic/code inline runs, A4 page + footer).
  3. Zero third-party dependencies (pure Python stdlib).
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------------------
# Frozen Heading Contracts (1-to-1 with all 6 SKILL.md files)
# ---------------------------------------------------------------------------

META_LEAK_PHRASES = (
    "压缩包",
    "参考文档要求",
    "脚本要求",
    "四态分类要求",
    "按照压缩包",
    "已读取你提供的",
)

SCHEMAS: dict[str, dict[str, Any]] = {
    "bazi-natal-life": {
        "edition_label": "子平八字命理 · 大众取象故事版 (Life)",
        "h3": [
            "0. 你的命盘气象画像",
            "一、你的核心天赋与内在卡点",
            "二、六大人生切片实景批断",
            "三、善格 · 你的平行人生故事",
            "四、结语与「个人命盘档案卡」",
        ],
        "h4_exact": [
            "1. 性格与情绪机制",
            "2. 学业与思维方式",
            "3. 事业赛道与组织角色",
            "4. 财运与消费习性",
            "5. 亲密关系与六亲相处",
            "6. 身心状态与作息提醒",
        ],
        "h4_prefixes": [
            "剧本 A｜",
            "剧本 B｜",
            "避坑切片｜",
            "生活化地元小贴士",
            "个人命盘档案卡",
        ],
        "require_any_text": ("不构成", "不属于医学诊断", "绝非医学"),
    },
    "bazi-luck-life": {
        "edition_label": "子平八字命理 · 大众取象故事版 (Life)",
        "h3": [
            "0. 你的排运基本信息",
            "一、一生大运起伏地图",
            "二、你当下正处的这十年“天气季节”",
            "三、回看校准与未来 3–5 年逐年行动指南",
            "四、这几年的生活与环境微调建议",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-synastry-life": {
        "edition_label": "子平八字命理 · 大众取象故事版 (Life)",
        "h3": [
            "0. 双盘基本画像与边界提醒",
            "一、你们各自真正需要什么",
            "二、凑在一起会发生什么",
            "三、总评定性与避坑相处/分工协议",
            "四、温和作结",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-natal-pro": {
        "edition_label": "子平八字命理 · 专业评注版 (Pro)",
        "h3": [
            "盘面铁证",
            "调候与定格取相",
            "病药成败与盲派点象",
            "善格与地元直断",
            "原局状态锚点卡",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-luck-pro": {
        "edition_label": "子平八字命理 · 专业评注版 (Pro)",
        "h3": [
            "锚点与排运",
            "一生大运鸟瞰",
            "当前大运直断",
            "前事校准与近 3–5 年应期精断",
            "动态善格收束",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-synastry-pro": {
        "edition_label": "子平八字命理 · 专业评注版 (Pro)",
        "h3": [
            "双盘铁证与边界",
            "单盘接口直断",
            "四维交互与大运同频",
            "总评定性与三层冲突直断",
            "总论收束",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-full-pro": {
        "edition_label": "子平八字命理 · 专业评注全书 (Pro)",
        "h3": [
            "盘面铁证",
            "调候与定格取相",
            "病药成败与盲派点象",
            "善格与地元直断",
            "原局状态锚点卡",
            "锚点与排运",
            "一生大运鸟瞰",
            "当前大运直断",
            "前事校准与近 3–5 年应期精断",
            "动态善格收束",
        ],
        "h4_exact": [],
        "h4_prefixes": [],
        "require_any_text": (),
    },
    "bazi-full-life": {
        "edition_label": "子平八字命理 · 大众取象全书 (Life)",
        "h3": [
            "0. 你的命盘气象画像",
            "一、你的核心天赋与内在卡点",
            "二、六大人生切片实景批断",
            "三、善格 · 你的平行人生故事",
            "四、结语与「个人命盘档案卡」",
            "0. 你的排运基本信息",
            "一、一生大运起伏地图",
            "二、你当下正处的这十年“天气季节”",
            "三、回看校准与未来 3–5 年逐年行动指南",
            "四、这几年的生活与环境微调建议",
        ],
        "h4_exact": [
            "1. 性格与情绪机制",
            "2. 学业与思维方式",
            "3. 事业赛道与组织角色",
            "4. 财运与消费习性",
            "5. 亲密关系与六亲相处",
            "6. 身心状态与作息提醒",
        ],
        "h4_prefixes": [
            "剧本 A｜",
            "剧本 B｜",
            "避坑切片｜",
            "生活化地元小贴士",
            "个人命盘档案卡",
        ],
        "require_any_text": ("不构成", "不属于医学诊断", "绝非医学"),
    },
}

# ---------------------------------------------------------------------------
# Strict Schema Validator
# ---------------------------------------------------------------------------

def _strip_code_fences(md_text: str) -> list[tuple[int, str]]:
    """Return non-fenced (lineno, line) pairs."""
    in_fence = False
    out: list[tuple[int, str]] = []
    for idx, line in enumerate(md_text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((idx, line))
    return out


def validate_markdown(md_text: str, skill: str) -> list[str]:
    if skill not in SCHEMAS:
        return [f"未知 skill '{skill}'，支持: {', '.join(sorted(SCHEMAS))}"]

    schema = SCHEMAS[skill]
    errors: list[str] = []
    lines = _strip_code_fences(md_text)

    h1_lines: list[tuple[int, str]] = []
    h2_lines: list[tuple[int, str]] = []
    h3_lines: list[tuple[int, str]] = []
    h4_lines: list[tuple[int, str]] = []

    for lineno, line in lines:
        s = line.strip()
        m = re.match(r"^(#{1,4})\s+(.+?)\s*$", s)
        if not m:
            continue
        level, title = len(m.group(1)), m.group(2).strip()
        if level == 1:
            h1_lines.append((lineno, title))
        elif level == 2:
            h2_lines.append((lineno, title))
        elif level == 3:
            h3_lines.append((lineno, title))
        elif level == 4:
            h4_lines.append((lineno, title))

    # Optional single `# Document Title` allowed at top; no extra H1 or H2 chapters
    if len(h1_lines) > 1:
        errors.append(f"最多允许 1 个文档总标题 `#`，实际检测到 {len(h1_lines)} 个: {[t for _, t in h1_lines]}")
    if h2_lines:
        errors.append(f"严禁使用多余的 `##` 顶层章节（请严格使用模板 `###` 标题）: {[t for _, t in h2_lines]}")

    actual_h3 = [t for _, t in h3_lines]
    expected_h3 = schema["h3"]
    if actual_h3 != expected_h3:
        errors.append(
            "三级标题（`###`）与模板不完全一致：\n"
            f"  期望: {expected_h3}\n"
            f"  实际: {actual_h3}"
        )

    actual_h4 = [t for _, t in h4_lines]
    for req_exact in schema["h4_exact"]:
        if req_exact not in actual_h4:
            errors.append(f"缺少必需的四级标题 `#### {req_exact}`")
    for req_prefix in schema["h4_prefixes"]:
        if not any(t.startswith(req_prefix) for t in actual_h4):
            errors.append(f"缺少必需的四级标题前缀 `#### {req_prefix}...`")

    req_any = schema["require_any_text"]
    if req_any and not any(tok in md_text for tok in req_any):
        errors.append(f"缺少非医疗免责声明关键词（须至少包含其一）: {list(req_any)}")

    for phrase in META_LEAK_PHRASES:
        if phrase in md_text:
            errors.append(f"检测到系统元话语穿帮词：'{phrase}'（严禁写入报告正文）")

    return errors


# ---------------------------------------------------------------------------
# OOXML Word (.docx) Generator (Pure Stdlib)
# ---------------------------------------------------------------------------

FONT_NAME = "微软雅黑"
COLOR_SLATE = "1E293B"
COLOR_GOLD = "C89B3C"
COLOR_BRONZE = "8C6A24"
COLOR_TEXT = "2D3748"
COLOR_MUTED = "64748B"
COLOR_CODE_BG = "F1F5F9"
COLOR_QUOTE_BG = "FBF8F1"
COLOR_ROW_ALT = "F8FAFC"
COLOR_BORDER = "CBD5E1"


def _rpr(
    size_pt: float = 10.5,
    color: str = COLOR_TEXT,
    bold: bool = False,
    italic: bool = False,
    highlight_hex: str | None = None,
) -> str:
    sz = int(round(size_pt * 2))
    parts = [
        f'<w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:eastAsia="{FONT_NAME}" w:cs="{FONT_NAME}"/>',
    ]
    if bold:
        parts.append("<w:b/>")
    if italic:
        parts.append("<w:i/>")
    parts.append(f'<w:color w:val="{color}"/>')
    parts.append(f'<w:sz w:val="{sz}"/>')
    parts.append(f'<w:szCs w:val="{sz}"/>')
    if highlight_hex:
        parts.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{highlight_hex}"/>')
    return "<w:rPr>" + "".join(parts) + "</w:rPr>"


def _run(
    text: str,
    size_pt: float = 10.5,
    color: str = COLOR_TEXT,
    bold: bool = False,
    italic: bool = False,
    highlight_hex: str | None = None,
) -> str:
    esc = xml_escape(text)
    return (
        "<w:r>"
        + _rpr(size_pt=size_pt, color=color, bold=bold, italic=italic, highlight_hex=highlight_hex)
        + f'<w:t xml:space="preserve">{esc}</w:t></w:r>'
    )


INLINE_TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)")


def _inline_runs(
    text: str,
    size_pt: float = 10.0,
    color: str = COLOR_TEXT,
    base_bold: bool = False,
    base_italic: bool = False,
) -> str:
    pos = 0
    out: list[str] = []
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            out.append(_run(text[pos:m.start()], size_pt, color, base_bold, base_italic))
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            out.append(_run(tok[2:-2], size_pt, COLOR_SLATE, True, base_italic))
        elif tok.startswith("`") and tok.endswith("`"):
            out.append(_run(tok[1:-1], size_pt - 0.5, COLOR_BRONZE, False, False, COLOR_CODE_BG))
        elif tok.startswith("*") and tok.endswith("*"):
            out.append(_run(tok[1:-1], size_pt, color, base_bold, True))
        pos = m.end()
    if pos < len(text):
        out.append(_run(text[pos:], size_pt, color, base_bold, base_italic))
    return "".join(out) if out else _run("", size_pt, color, base_bold, base_italic)


def _para(
    runs_xml: str,
    before: int = 0,
    after: int = 100,
    line: int = 340,
    align: str = "left",
    keep_next: bool = False,
    left_indent: int = 0,
    hanging: int = 0,
    p_borders: str = "",
    shading: str = "",
) -> str:
    ppr_parts: list[str] = []
    if keep_next:
        ppr_parts.append("<w:keepNext/>")
    if p_borders:
        ppr_parts.append(f"<w:pBdr>{p_borders}</w:pBdr>")
    if shading:
        ppr_parts.append(f'<w:shd w:val="clear" w:color="auto" w:fill="{shading}"/>')
    ppr_parts.append(f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>')
    if left_indent or hanging:
        ind_attrs = f'w:left="{left_indent}"'
        if hanging:
            ind_attrs += f' w:hanging="{hanging}"'
        ppr_parts.append(f"<w:ind {ind_attrs}/>")
    if align != "left":
        ppr_parts.append(f'<w:jc w:val="{align}"/>')
    return f"<w:p><w:pPr>{''.join(ppr_parts)}</w:pPr>{runs_xml}</w:p>"


def _render_banner(title: str, subtitle: str | None, edition_label: str) -> str:
    blocks: list[str] = []
    today_str = datetime.now().strftime("%Y-%m-%d")
    badge_text = edition_label + f"  ·  生成日期 {today_str}"
    blocks.append(
        _para(
            _run(badge_text, size_pt=8.5, color=COLOR_BRONZE, bold=True),
            before=0, after=60, line=240, align="left",
            shading=COLOR_QUOTE_BG,
            p_borders=f'<w:top w:val="single" w:sz="18" w:space="6" w:color="{COLOR_GOLD}"/>'
                      f'<w:left w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>'
                      f'<w:right w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>',
        )
    )
    blocks.append(
        _para(
            _run(title, size_pt=20.0, color=COLOR_SLATE, bold=True),
            before=40, after=(60 if subtitle else 160), line=360, align="left",
            shading=COLOR_QUOTE_BG,
            p_borders=f'<w:left w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>'
                      f'<w:right w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>'
                      + ("" if subtitle else f'<w:bottom w:val="single" w:sz="12" w:space="8" w:color="{COLOR_GOLD}"/>'),
        )
    )
    if subtitle:
        blocks.append(
            _para(
                _run(subtitle, size_pt=10.0, color=COLOR_MUTED, italic=False),
                before=0, after=220, line=280, align="left",
                shading=COLOR_QUOTE_BG,
                p_borders=f'<w:left w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>'
                          f'<w:right w:val="single" w:sz="12" w:space="10" w:color="{COLOR_QUOTE_BG}"/>'
                          f'<w:bottom w:val="single" w:sz="12" w:space="8" w:color="{COLOR_GOLD}"/>',
            )
        )
    return "".join(blocks)


def _render_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    ncols = max(len(r) for r in rows)
    total_w = 9026  # A4 11906 - 2*1440 margins
    col_w = total_w // ncols
    grid_cols = "".join(f'<w:gridCol w:w="{col_w}"/>' for _ in range(ncols))

    tbl_pr = (
        "<w:tblPr>"
        f'<w:tblW w:w="{total_w}" w:type="dxa"/>'
        "<w:tblBorders>"
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{COLOR_SLATE}"/>'
        f'<w:left w:val="none"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{COLOR_GOLD}"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{COLOR_BORDER}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        "</w:tblBorders>"
        "<w:tblCellMar>"
        '<w:top w:w="90" w:type="dxa"/><w:left w:w="120" w:type="dxa"/>'
        '<w:bottom w:w="90" w:type="dxa"/><w:right w:w="120" w:type="dxa"/>'
        "</w:tblCellMar>"
        "</w:tblPr>"
    )

    tr_xmls: list[str] = []
    for ridx, row in enumerate(rows):
        padded = row + [""] * (ncols - len(row))
        is_hdr = ridx == 0
        fill = COLOR_SLATE if is_hdr else (COLOR_ROW_ALT if ridx % 2 == 0 else "FFFFFF")
        tcs: list[str] = []
        for cell in padded:
            tc_pr = (
                f'<w:tcPr><w:tcW w:w="{col_w}" w:type="dxa"/>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
                '<w:vAlign w:val="center"/></w:tcPr>'
            )
            if is_hdr:
                runs = _run(re.sub(r"\*\*([^*]+)\*\*", r"\1", cell.strip()), size_pt=9.5, color="FFFFFF", bold=True)
            else:
                runs = _inline_runs(cell.strip(), size_pt=9.2, color=COLOR_TEXT)
            tcs.append(f"<w:tc>{tc_pr}{_para(runs, before=20, after=20, line=270)}</w:tc>")
        tr_pr = "<w:trPr><w:cantSplit/></w:trPr>"
        if is_hdr:
            tr_pr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>"
        tr_xmls.append(f"<w:tr>{tr_pr}{''.join(tcs)}</w:tr>")

    spacer = _para(_run("", size_pt=4.0), before=0, after=120, line=120)
    return f"<w:tbl>{tbl_pr}<w:tblGrid>{grid_cols}</w:tblGrid>{''.join(tr_xmls)}</w:tbl>{spacer}"


def _markdown_to_body_xml(
    md_text: str,
    title_override: str | None,
    subtitle: str | None,
    edition_label: str,
) -> str:
    raw_lines = md_text.splitlines()
    doc_title = title_override
    body_blocks: list[str] = []

    i = 0
    n = len(raw_lines)
    # Extract leading `# Title` if present
    while i < n and not raw_lines[i].strip():
        i += 1
    if i < n and raw_lines[i].strip().startswith("# ") and not raw_lines[i].strip().startswith("## "):
        parsed_t = raw_lines[i].strip()[2:].strip()
        if not doc_title:
            doc_title = parsed_t
        i += 1

    if not doc_title:
        doc_title = "子平八字命理分析报告"

    body_blocks.append(_render_banner(doc_title, subtitle, edition_label))

    in_code = False
    code_buf: list[str] = []
    quote_buf: list[str] = []
    table_buf: list[list[str]] = []

    def flush_quote() -> None:
        if not quote_buf:
            return
        text = " ".join(x.strip() for x in quote_buf if x.strip())
        quote_buf.clear()
        body_blocks.append(
            _para(
                _inline_runs(text, size_pt=9.2, color=COLOR_BRONZE, base_italic=True),
                before=60, after=110, line=310,
                left_indent=200,
                shading=COLOR_QUOTE_BG,
                p_borders=f'<w:left w:val="single" w:sz="18" w:space="10" w:color="{COLOR_GOLD}"/>'
                          f'<w:top w:val="single" w:sz="4" w:space="6" w:color="{COLOR_QUOTE_BG}"/>'
                          f'<w:bottom w:val="single" w:sz="4" w:space="6" w:color="{COLOR_QUOTE_BG}"/>'
                          f'<w:right w:val="single" w:sz="4" w:space="8" w:color="{COLOR_QUOTE_BG}"/>',
            )
        )

    def flush_table() -> None:
        if not table_buf:
            return
        rows = [
            r for r in table_buf
            if not all(re.fullmatch(r":?-+:?", c.strip()) for c in r if c.strip())
        ]
        table_buf.clear()
        body_blocks.append(_render_table(rows))

    while i < n:
        line = raw_lines[i]
        s = line.strip()
        i += 1

        if s.startswith("```"):
            flush_quote()
            flush_table()
            if in_code:
                for cl in code_buf:
                    body_blocks.append(
                        _para(
                            _run(cl, size_pt=8.8, color=COLOR_SLATE),
                            before=10, after=10, line=240,
                            left_indent=240, shading=COLOR_CODE_BG,
                        )
                    )
                code_buf.clear()
                in_code = False
            else:
                in_code = True
            continue

        if in_code:
            code_buf.append(line.rstrip())
            continue

        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            flush_quote()
            cells = [c.strip() for c in s.strip("|").split("|")]
            table_buf.append(cells)
            continue
        else:
            flush_table()

        if s.startswith(">"):
            quote_buf.append(s.lstrip(">").strip())
            continue
        else:
            flush_quote()

        if not s:
            continue

        if re.fullmatch(r"-{3,}|\*{3,}", s):
            body_blocks.append(
                _para(
                    _run("", size_pt=2.0),
                    before=60, after=100, line=100,
                    p_borders=f'<w:bottom w:val="single" w:sz="4" w:space="1" w:color="E2E8F0"/>',
                )
            )
            continue

        m_h = re.match(r"^(#{2,4})\s+(.+?)\s*$", s)
        if m_h:
            lvl = len(m_h.group(1))
            htxt = m_h.group(2).strip()
            if lvl <= 3:
                body_blocks.append(
                    _para(
                        _inline_runs(htxt, size_pt=13.0, color=COLOR_SLATE, base_bold=True),
                        before=170, after=75, line=290, keep_next=True,
                        p_borders=f'<w:bottom w:val="single" w:sz="12" w:space="4" w:color="{COLOR_GOLD}"/>',
                    )
                )
            else:
                body_blocks.append(
                    _para(
                        _inline_runs(htxt, size_pt=10.5, color=COLOR_BRONZE, base_bold=True),
                        before=115, after=45, line=270, keep_next=True,
                        left_indent=60,
                        p_borders=f'<w:left w:val="single" w:sz="16" w:space="8" w:color="{COLOR_GOLD}"/>',
                    )
                )
            continue

        m_ul = re.match(r"^[-*]\s+(.+)$", s)
        if m_ul:
            item_txt = m_ul.group(1).strip()
            bullet_xml = _run("▪  ", size_pt=9.2, color=COLOR_GOLD, bold=True) + _inline_runs(
                item_txt, size_pt=9.6, color=COLOR_TEXT
            )
            body_blocks.append(
                _para(bullet_xml, before=20, after=48, line=295, left_indent=300, hanging=190)
            )
            continue

        m_ol = re.match(r"^(\d+\.)\s+(.+)$", s)
        if m_ol:
            num_xml = _run(m_ol.group(1) + " ", size_pt=9.6, color=COLOR_BRONZE, bold=True) + _inline_runs(
                m_ol.group(2).strip(), size_pt=9.6, color=COLOR_TEXT
            )
            body_blocks.append(
                _para(num_xml, before=20, after=48, line=295, left_indent=300, hanging=210)
            )
            continue

        body_blocks.append(
            _para(_inline_runs(s, size_pt=9.6, color=COLOR_TEXT), before=18, after=62, line=305)
        )

    flush_quote()
    flush_table()
    return "".join(body_blocks)


def write_docx(
    md_text: str,
    output_path: Path,
    title: str | None,
    subtitle: str | None,
    edition_label: str,
) -> None:
    body_xml = _markdown_to_body_xml(md_text, title, subtitle, edition_label)

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/footer1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        "</Types>"
    )

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
        'Target="footer1.xml"/>'
        "</Relationships>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:docDefaults><w:rPrDefault><w:rPr>"
        f'<w:rFonts w:ascii="{FONT_NAME}" w:hAnsi="{FONT_NAME}" w:eastAsia="{FONT_NAME}" w:cs="{FONT_NAME}"/>'
        f'<w:color w:val="{COLOR_TEXT}"/>'
        '<w:sz w:val="20"/><w:szCs w:val="20"/>'
        "</w:rPr></w:rPrDefault></w:docDefaults>"
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
        '<w:name w:val="Normal"/></w:style>'
        "</w:styles>"
    )

    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:p><w:pPr>"
        f'<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="E2E8F0"/></w:pBdr>'
        '<w:spacing w:before="40" w:after="0"/><w:jc w:val="center"/></w:pPr>'
        + _run(f"{edition_label}  |  传统命理文化参考  |  第 ", size_pt=8.0, color=COLOR_MUTED)
        + '<w:fldSimple w:instr=" PAGE "><w:r>'
        + _rpr(size_pt=8.0, color=COLOR_MUTED)
        + "<w:t>1</w:t></w:r></w:fldSimple>"
        + _run(" 页", size_pt=8.0, color=COLOR_MUTED)
        + "</w:p></w:ftr>"
    )

    sect_pr = (
        "<w:sectPr>"
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1320" w:right="1440" w:bottom="1320" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/>'
        "</w:sectPr>"
    )

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{body_xml}{sect_pr}</w:body></w:document>"
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels.encode("utf-8"))
        zf.writestr("word/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("word/footer1.xml", footer_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate Ziping BaZi Markdown against frozen heading schemas and export styled .docx."
    )
    parser.add_argument("--skill", choices=sorted(SCHEMAS), help="Target skill schema name.")
    parser.add_argument("--input", required=True, help="Input Markdown file path.")
    parser.add_argument("--output", help="Output .docx file path (omit with --validate-only).")
    parser.add_argument("--title", help="Optional cover title override.")
    parser.add_argument("--subtitle", help="Optional cover subtitle line.")
    parser.add_argument("--strict", action="store_true", help="Enforce frozen headings & no meta-leakage.")
    parser.add_argument("--validate-only", action="store_true", help="Validate without generating .docx.")
    args = parser.parse_args()

    in_path = Path(args.input).resolve()
    if not in_path.is_file():
        print(f"ERROR: input file not found: {in_path}", file=sys.stderr)
        return 2

    md_text = in_path.read_text(encoding="utf-8")

    if args.strict or args.validate_only:
        if not args.skill:
            print("ERROR: --skill is required when using --strict or --validate-only.", file=sys.stderr)
            return 2
        errors = validate_markdown(md_text, args.skill)
        if errors:
            print(f"SCHEMA VALIDATION FAILED ({args.skill}):", file=sys.stderr)
            for idx, err in enumerate(errors, 1):
                print(f"  [{idx}] {err}", file=sys.stderr)
            return 1
        print(f"OK: schema validation passed for {args.skill}")

    if args.validate_only:
        return 0

    if not args.output:
        print("ERROR: --output is required unless --validate-only is set.", file=sys.stderr)
        return 2

    edition_label = (
        SCHEMAS[args.skill]["edition_label"]
        if args.skill and args.skill in SCHEMAS
        else "子平八字命理 · Ziping BaZi"
    )
    out_path = Path(args.output).resolve()
    write_docx(md_text, out_path, args.title, args.subtitle, edition_label)
    print(f"OK: exported styled Word report -> {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
