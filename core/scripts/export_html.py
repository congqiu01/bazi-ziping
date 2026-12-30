#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-dependency pure Python 3.12 self-contained interactive HTML report exporter
for the `bazi-ziping-pro` and `bazi-ziping-life` plugins.

Features:
  1. Reuses `export_docx.SCHEMAS` and `export_docx.validate_markdown` for strict
     cross-model heading and zero meta-leakage checks (--strict).
  2. Dual bespoke visual themes (auto-selected from --skill):
       - Pro  (`theme-pro`):  Xuan paper (#FAF7F0) + Ink Slate + Ziping Gold + Seal stamp.
       - Life (`theme-life`): Modern card flow + soft 5-element palette + story cards.
  3. Deterministic SVG & interactive dashboard widgets rendered directly from JSON:
       - Four/three-pillar chart card (hidden stems, 湿/燥土, 天地自合, lunar/TST/alerts)
       - Five-element comparison bar chart SVG + Yin-Yang ring SVG
       - Interactive 10-year DaYun timeline (click to inspect collisions/透清/穿破)
       - Liunian badges + optional switchable 12-month solar-term Liuyue grid
       - Dual-chart synastry comparison & DaYun synchronicity table
  4. 100% offline single file (zero external CDNs/URLs) with crisp @media print CSS.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_docx import SCHEMAS, validate_markdown  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

STEM_ELEM_MAP = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
    "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
}
BRANCH_ELEM_MAP = {
    "寅": "木", "卯": "木", "巳": "火", "午": "火", "申": "金", "酉": "金",
    "亥": "水", "子": "水", "辰": "土", "戌": "土", "丑": "土", "未": "土",
}
ELEM_COLORS = {
    "木": ("#1F7A5C", "#E8F5F0"),
    "火": ("#C0392B", "#FDEEEB"),
    "土": ("#9E6B24", "#FBF4E6"),
    "金": ("#5B6B7F", "#EEF2F6"),
    "水": ("#215D8C", "#EBF3FA"),
}


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def _elem_cls(ch: str) -> str:
    e = STEM_ELEM_MAP.get(ch) or BRANCH_ELEM_MAP.get(ch) or "土"
    return {"木": "el-wood", "火": "el-fire", "土": "el-earth", "金": "el-metal", "水": "el-water"}[e]


def _inline_md(text: str) -> str:
    """Escape HTML first, then apply safe inline markdown formatting and rhythm pills."""
    out = _esc(text)
    out = re.sub(r"`([^`]+)`", r'<code class="chip-code">\1</code>', out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\*([^*\n]+)\*", r"<em>\1</em>", out)
    # Subtle semantic pill styling for standardized timing tags
    out = out.replace("顺势破局 · 适合冲", '<span class="pill pill-go">顺势破局 · 适合冲</span>')
    out = out.replace("暗蓄微调 · 适合攒", '<span class="pill pill-build">暗蓄微调 · 适合攒</span>')
    out = out.replace("收拢防冲 · 适合稳", '<span class="pill pill-hold">收拢防冲 · 适合稳</span>')
    out = re.sub(r"<strong>(顺势破局)</strong>", r'<span class="pill pill-go">\1</span>', out)
    out = re.sub(r"<strong>(暗蓄微调)</strong>", r'<span class="pill pill-build">\1</span>', out)
    out = re.sub(r"<strong>(收拢防冲)</strong>", r'<span class="pill pill-hold">\1</span>', out)
    out = out.replace("「顺势破局」", '<span class="pill pill-go">顺势破局</span>')
    out = out.replace("「暗蓄微调」", '<span class="pill pill-build">暗蓄微调</span>')
    out = re.sub(r"「(收拢防冲)」", r'<span class="pill pill-hold">\1</span>', out)
    return out


def _render_md_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    ncols = max(len(r) for r in rows)
    hdr = rows[0] + [""] * (ncols - len(rows[0]))
    thead = "<tr>" + "".join(f"<th>{_inline_md(c)}</th>" for c in hdr) + "</tr>"
    body_rows = []
    for r in rows[1:]:
        padded = r + [""] * (ncols - len(r))
        body_rows.append("<tr>" + "".join(f"<td>{_inline_md(c)}</td>" for c in padded) + "</tr>")
    return f'<div class="table-wrap"><table class="md-table"><thead>{thead}</thead><tbody>{"".join(body_rows)}</tbody></table></div>'


def _render_volume_divider(vol_id: str, vol_tag: str, title: str, subtitle: str) -> str:
    return (
        f'<div class="volume-divider" id="{_esc(vol_id)}">'
        '<div class="vol-main">'
        f'<span class="vol-tag">{_esc(vol_tag)}</span>'
        f'<span class="vol-title">{_esc(title)}</span>'
        '</div>'
        '<div class="vol-meta">'
        f'<span class="vol-sub">{_esc(subtitle)}</span>'
        '<span class="vol-rule" aria-hidden="true"></span>'
        '</div>'
        '</div>'
    )


def _markdown_to_html(
    md_text: str,
    skill: str | None,
    has_dash: bool = False,
) -> tuple[str, list[tuple[str, str]], str | None]:
    """Convert Markdown body to styled semantic HTML + TOC entries + extracted H1 title."""
    lines = md_text.splitlines()
    n = len(lines)
    i = 0
    doc_title: str | None = None
    while i < n and not lines[i].strip():
        i += 1
    if i < n and lines[i].strip().startswith("# ") and not lines[i].strip().startswith("## "):
        doc_title = lines[i].strip()[2:].strip()
        i += 1

    toc: list[tuple[str, str]] = []
    out: list[str] = []
    in_code = False
    code_buf: list[str] = []
    quote_buf: list[str] = []
    table_buf: list[list[str]] = []
    list_kind: str | None = None
    list_buf: list[str] = []
    section_open = False
    story_card_open = False
    is_full = bool(skill and skill.startswith("bazi-full-"))
    is_pro = not (skill and skill.endswith("-life"))
    h3_count = 0

    def close_story() -> None:
        nonlocal story_card_open
        if story_card_open:
            out.append("</div>")
            story_card_open = False

    def flush_list() -> None:
        nonlocal list_kind
        if not list_buf:
            return
        tag = list_kind or "ul"
        cls = "md-ul" if tag == "ul" else "md-ol"
        items = "".join(f"<li>{_inline_md(x)}</li>" for x in list_buf)
        out.append(f'<{tag} class="{cls}">{items}</{tag}>')
        list_buf.clear()
        list_kind = None

    def flush_quote() -> None:
        if not quote_buf:
            return
        text = " ".join(x.strip() for x in quote_buf if x.strip())
        quote_buf.clear()
        qcls = "md-quote disclaimer-box" if any(k in text for k in ("免责", "不构成", "温馨声明", "就医")) else "md-quote"
        out.append(f'<blockquote class="{qcls}">{_inline_md(text)}</blockquote>')

    def flush_table() -> None:
        if not table_buf:
            return
        rows = [
            r for r in table_buf
            if not all(re.fullmatch(r":?-+:?", c.strip()) for c in r if c.strip())
        ]
        table_buf.clear()
        if rows:
            out.append(_render_md_table(rows))

    def flush_all() -> None:
        flush_list()
        flush_quote()
        flush_table()

    while i < n:
        raw = lines[i]
        s = raw.strip()
        i += 1

        if s.startswith("```"):
            flush_all()
            if in_code:
                out.append(f'<pre class="md-code"><code>{_esc(chr(10).join(code_buf))}</code></pre>')
                code_buf.clear()
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append(raw.rstrip())
            continue

        if s.startswith("|") and s.endswith("|") and s.count("|") >= 2:
            flush_list()
            flush_quote()
            table_buf.append([c.strip() for c in s.strip("|").split("|")])
            continue
        else:
            flush_table()

        if s.startswith(">"):
            flush_list()
            quote_buf.append(s.lstrip(">").strip())
            continue
        else:
            flush_quote()

        if not s:
            flush_list()
            continue

        if re.fullmatch(r"-{3,}|\*{3,}", s):
            flush_all()
            close_story()
            if is_full and h3_count == 5:
                continue
            out.append('<hr class="md-hr">')
            continue

        m_h = re.match(r"^(#{2,4})\s+(.+?)\s*$", s)
        if m_h:
            flush_all()
            close_story()
            lvl = len(m_h.group(1))
            htxt = m_h.group(2).strip()
            if lvl <= 3:
                h3_count += 1
                if section_open:
                    out.append("</section>")
                    section_open = False
                if is_full and h3_count == 1:
                    if is_pro:
                        out.append(_render_volume_divider("vol-1", "卷一", "原局气象与格局评注", "盘面铁证 · 调候取相 · 病药盲派 · 善格锚点"))
                    else:
                        out.append(_render_volume_divider("vol-1", "卷一", "原局气象与人生实景", "命盘画像 · 天赋卡点 · 六大切片 · 平行故事"))
                elif is_full and h3_count == 6:
                    if is_pro:
                        out.append(_render_volume_divider("vol-2", "卷二", "大运流年与应期指南", "排运鸟瞰 · 当下直断 · 逐年精断 · 动态善格"))
                    else:
                        out.append(_render_volume_divider("vol-2", "卷二", "大运起伏与流年指南", "十年地图 · 当下季节 · 逐年行动 · 环境微调"))
                elif not is_full and has_dash and h3_count == 1:
                    if skill == "bazi-natal-pro":
                        out.append(_render_volume_divider("vol-1", "卷一", "原局气象与格局评注", "盘面铁证 · 调候取相 · 病药盲派 · 善格锚点"))
                    elif skill == "bazi-natal-life":
                        out.append(_render_volume_divider("vol-1", "卷一", "原局气象与人生实景", "命盘画像 · 天赋卡点 · 六大切片 · 平行故事"))
                    elif skill == "bazi-luck-pro":
                        out.append(_render_volume_divider("vol-1", "卷一", "大运流年与应期指南", "排运鸟瞰 · 当下直断 · 逐年精断 · 动态善格"))
                    elif skill == "bazi-luck-life":
                        out.append(_render_volume_divider("vol-1", "卷一", "大运起伏与流年指南", "十年地图 · 当下季节 · 逐年行动 · 环境微调"))
                    elif skill == "bazi-synastry-pro":
                        out.append(_render_volume_divider("vol-1", "卷一", "合盘格局与冲突直断", "双盘铁证 · 单盘接口 · 四维交互 · 总论收束"))
                    elif skill == "bazi-synastry-life":
                        out.append(_render_volume_divider("vol-1", "卷一", "合盘解读与相处协议", "基本画像 · 各自需求 · 交互实景 · 避坑协议"))
                    elif is_pro:
                        out.append(_render_volume_divider("vol-1", "卷一", "正文评注", "核心论断与结论收束"))
                    else:
                        out.append(_render_volume_divider("vol-1", "卷一", "正文解读", "核心解读与行动建议"))
                sec_id = f"sec-{h3_count}"
                toc.append((sec_id, htxt))
                card_cls = "report-section anchor-card" if ("锚点卡" in htxt or "档案卡" in htxt) else "report-section"
                out.append(f'<section class="{card_cls}" id="{sec_id}">')
                out.append(f'<h2 class="sec-title">{_inline_md(htxt)}</h2>')
                section_open = True
            else:
                if htxt.startswith(("剧本 A｜", "剧本 B｜")):
                    out.append('<div class="story-card story-good">')
                    story_card_open = True
                elif htxt.startswith("避坑切片｜"):
                    out.append('<div class="story-card story-warn">')
                    story_card_open = True
                elif htxt.startswith("个人命盘档案卡"):
                    out.append('<div class="story-card story-archive">')
                    story_card_open = True
                out.append(f'<h3 class="sub-title">{_inline_md(htxt)}</h3>')
            continue

        m_ul = re.match(r"^[-*]\s+(.+)$", s)
        if m_ul:
            if list_kind != "ul":
                flush_list()
                list_kind = "ul"
            list_buf.append(m_ul.group(1).strip())
            continue

        m_ol = re.match(r"^(\d+)\.\s+(.+)$", s)
        if m_ol:
            if list_kind != "ol":
                flush_list()
                list_kind = "ol"
            list_buf.append(m_ol.group(2).strip())
            continue

        flush_list()
        out.append(f'<p class="md-p">{_inline_md(s)}</p>')

    flush_all()
    close_story()
    if section_open:
        out.append("</section>")
    return "\n".join(out), toc, doc_title


def _render_element_bars_svg(wx: dict[str, Any]) -> str:
    order = ["木", "火", "土", "金", "水"]
    surf = wx.get("combined_stem_and_main_qi_counts", {})
    hid = wx.get("all_hidden_stem_counts", {})
    max_v = max([1] + [surf.get(e, 0) for e in order] + [hid.get(e, 0) for e in order])
    w, h = 400, 210
    pad_l, pad_r, pad_t, pad_b = 34, 18, 34, 34
    plot_w, plot_h = w - pad_l - pad_r, h - pad_t - pad_b
    group_w = plot_w / 5.0
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="五行分布图">',
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#CBD5E1" stroke-width="1"/>',
    ]
    for g in range(1, max_v + 1):
        gy = pad_t + plot_h - (g / max_v) * plot_h
        if max_v <= 6 or g % 2 == 0 or g == max_v:
            parts.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{w - pad_r}" y2="{gy:.1f}" stroke="#E2E8F0" stroke-dasharray="3,3" stroke-width="1"/>')
            parts.append(f'<text x="{pad_l - 8}" y="{gy + 3.5:.1f}" text-anchor="end" font-size="10" fill="#64748B">{g}</text>')
    for idx, e in enumerate(order):
        fg, bg = ELEM_COLORS[e]
        cx = pad_l + idx * group_w + group_w / 2.0
        sv, hv = surf.get(e, 0), hid.get(e, 0)
        sh = (sv / max_v) * plot_h
        hh = (hv / max_v) * plot_h
        bw = 20
        parts.append(f'<rect x="{cx - bw - 2:.1f}" y="{pad_t + plot_h - sh:.1f}" width="{bw}" height="{sh:.1f}" rx="4" fill="{fg}"/>')
        parts.append(f'<text x="{cx - bw/2 - 2:.1f}" y="{pad_t + plot_h - sh - 5:.1f}" text-anchor="middle" font-size="10.5" font-weight="600" fill="{fg}">{sv}</text>')
        parts.append(f'<rect x="{cx + 2:.1f}" y="{pad_t + plot_h - hh:.1f}" width="{bw}" height="{hh:.1f}" rx="4" fill="{bg}" stroke="{fg}" stroke-width="1.2"/>')
        parts.append(f'<text x="{cx + bw/2 + 2:.1f}" y="{pad_t + plot_h - hh - 5:.1f}" text-anchor="middle" font-size="10" fill="#475569">{hv}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{h - 12}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{fg}">{e}</text>')
    parts.append(f'<rect x="{w - 135}" y="4" width="10" height="8" rx="2" fill="#64748B"/><text x="{w - 121}" y="12" font-size="10" fill="#475569">明干+本气</text>')
    parts.append(f'<rect x="{w - 64}" y="4" width="10" height="8" rx="2" fill="#F1F5F9" stroke="#64748B" stroke-width="1"/><text x="{w - 50}" y="12" font-size="10" fill="#475569">含全藏干</text>')
    parts.append("</svg>")
    return "".join(parts)


def _render_yinyang_ring_svg(yy: dict[str, Any]) -> str:
    yang = int(yy.get("yang_count", 0))
    yin = int(yy.get("yin_count", 0))
    total = max(1, yang + yin)
    r = 44.0
    circ = 2.0 * 3.14159265 * r
    yang_len = (yang / total) * circ
    yin_len = circ - yang_len
    return (
        f'<svg viewBox="0 0 150 130" class="ring-svg" role="img" aria-label="阴阳比例环">'
        f'<g transform="translate(75,62)">'
        f'<circle r="{r}" fill="none" stroke="#E2E8F0" stroke-width="16"/>'
        f'<circle r="{r}" fill="none" stroke="#C89B3C" stroke-width="16" stroke-dasharray="{yang_len:.2f} {circ:.2f}" transform="rotate(-90)"/>'
        f'<circle r="{r}" fill="none" stroke="#334155" stroke-width="16" stroke-dasharray="{yin_len:.2f} {circ:.2f}" stroke-dashoffset="-{yang_len:.2f}" transform="rotate(-90)"/>'
        f'<text y="-4" text-anchor="middle" font-size="13" font-weight="700" fill="#1E293B">阳{yang} : 阴{yin}</text>'
        f'<text y="14" text-anchor="middle" font-size="10" fill="#64748B">阴阳体象</text>'
        f'</g>'
        f'<text x="42" y="124" font-size="10.5" fill="#8C6A24">■ 阳 {yang}</text>'
        f'<text x="88" y="124" font-size="10.5" fill="#334155">■ 阴 {yin}</text>'
        f'</svg>'
    )


def _render_natal_dashboard(chart: dict[str, Any]) -> str:
    meta = chart.get("meta", {})
    pillars = chart.get("pillars", [])
    has_hour = chart.get("has_hour_pillar", len(pillars) == 4)
    wx = chart.get("wuxing_climate_profile", {})
    inter = chart.get("interactions", {})
    zihe_by_pillar = {z["pillar"]: z for z in inter.get("tiandi_zihe", [])}
    alerts = chart.get("alerts", [])

    meta_items = [
        ("造化", f"{chart.get('gender', '未提供')}造 · {'四柱完整' if has_hour else '三柱模式（缺时辰）'}"),
    ]
    if meta.get("civil_time"):
        lbl = f"{meta['civil_time']}"
        if meta.get("dst_applied"):
            lbl += "（已扣夏令时1h）"
        meta_items.append(("公历输入", lbl))
    if meta.get("lunar_input"):
        meta_items.append(("农历输入", meta["lunar_input"].get("lunar_label", "")))
    elif meta.get("lunar_date"):
        meta_items.append(("对应农历", meta["lunar_date"].get("label", "")))
    if meta.get("true_solar_time"):
        meta_items.append(("真太阳时", f"{meta['true_solar_time']}（{meta.get('city') or '未定地'}）"))
    elif meta.get("city"):
        meta_items.append(("出生地", str(meta["city"])))
    if meta.get("commander"):
        cmd = meta["commander"]
        meta_items.append(("人元司令", f"{cmd.get('commander_stem','')}({cmd.get('commander_element','')}) · 节后 {cmd.get('days_after_jie','')} 日"))
    if meta.get("city_climate_hint"):
        meta_items.append(("地元底色", str(meta["city_climate_hint"])))

    meta_html = "".join(
        f'<div class="meta-item"><span class="meta-k">{_esc(k)}</span><span class="meta-v">{_esc(v)}</span></div>'
        for k, v in meta_items
    )

    p_cards = []
    for p in pillars:
        pname = p["pillar"]
        stem, branch = p["stem"], p["branch"]
        earth_tag = p.get("branch_earth_type")
        zh = zihe_by_pillar.get(pname)
        hidden_html = "".join(
            f'<div class="hs-row"><span class="hs-stem {_elem_cls(h["stem"])}">{_esc(h["stem"])}</span>'
            f'<span class="hs-tg">{_esc(h["ten_god"])}</span>'
            f'<span class="hs-role">{_esc(h["role"])}</span></div>'
            for h in p.get("hidden_stems", [])
        )
        badges = ""
        if earth_tag:
            ec = "badge-wet" if earth_tag == "湿土" else "badge-dry"
            badges += f'<span class="p-badge {ec}">{_esc(earth_tag)}</span>'
        if zh:
            zcls = "badge-zihe-cond" if zh.get("conditional") else "badge-zihe"
            badges += f'<span class="p-badge {zcls}" title="{_esc(zh["detail"])}">天地自合</span>'
        dm_cls = " pillar-dm" if pname == "日" else ""
        p_cards.append(
            f'<div class="pillar-card{dm_cls}">'
            f'<div class="p-head">{_esc(pname)}柱</div>'
            f'<div class="p-tengod">{_esc(p["stem_ten_god"])}</div>'
            f'<div class="p-stem {_elem_cls(stem)}">{_esc(stem)}</div>'
            f'<div class="p-branch {_elem_cls(branch)}">{_esc(branch)}</div>'
            f'<div class="p-badges">{badges}</div>'
            f'<div class="p-hidden">{hidden_html}</div>'
            f'</div>'
        )
    if not has_hour:
        p_cards.append(
            '<div class="pillar-card pillar-missing">'
            '<div class="p-head">时柱</div>'
            '<div class="p-tengod">待核</div>'
            '<div class="p-stem-miss">?</div>'
            '<div class="p-branch-miss">?</div>'
            '<div class="p-hidden"><div class="hs-role">缺时辰诚实留空</div></div>'
            '</div>'
        )

    # Interaction tags
    tags: list[tuple[str, str]] = []
    for sc in inter.get("stem_combinations", []):
        tags.append(("tag-he", f"{''.join(sc['pillars'])}干 {sc['stems']}合{sc['target_element']}"))
    for item in inter.get("branch_san_hui", []):
        tags.append(("tag-he", f"{''.join(item['branches'])} 三会{item['element']}局"))
    for item in inter.get("branch_san_he", []):
        tags.append(("tag-he", f"{''.join(item['branches'])} 三合{item['element']}局"))
    for item in inter.get("branch_ban_he", []):
        tags.append(("tag-soft", f"{''.join(item['branches'])} {item['type'][:4]}{item['element']}"))
    for item in inter.get("branch_liu_he", []):
        tags.append(("tag-he", f"{item['branches']}六合{item['target_element']}"))
    for item in inter.get("branch_liu_chong", []):
        tags.append(("tag-risk", f"{item['branches']}六冲（{item['adjacency']}）"))
    for item in inter.get("branch_xing", []):
        tags.append(("tag-warn", f"{item['branches']} {item['type']}"))
    for item in inter.get("branch_hai", []):
        tags.append(("tag-risk", f"{item['branches']}穿害"))
    for item in inter.get("branch_po", []):
        tags.append(("tag-warn", f"{item['branches']}相破"))
    for item in inter.get("branch_anhe", []):
        tags.append(("tag-soft", f"{item['detail']}"))
    for item in inter.get("tiandi_zihe", []):
        tags.append(("tag-gold", f"{item['pillar']}柱 {item['ganzhi']} 自合：{item['detail']}"))

    tags_html = "".join(f'<span class="i-tag {c}">{_esc(t)}</span>' for c, t in tags) or '<span class="muted">原局无显著刑冲会合</span>'

    alert_html = ""
    if alerts:
        items = "".join(
            f'<div class="alert-row alert-{_esc(a.get("level","info"))}">'
            f'<span class="alert-code">{_esc(a.get("code",""))}</span> {_esc(a.get("message",""))}</div>'
            for a in alerts
        )
        alert_html = f'<div class="alerts-box">{items}</div>'

    wet = wx.get("earth_nature", {}).get("wet_earth_chen_chou", [])
    dry = wx.get("earth_nature", {}).get("dry_earth_xu_wei", [])
    climate_line = (
        f'<div class="climate-bar">'
        f'<span><strong>季节底色：</strong>{_esc(wx.get("season_climate_baseline",""))}</span>'
        f'<span><strong>湿土(辰丑)：</strong>{_esc("、".join(wet) if wet else "无")}</span>'
        f'<span><strong>燥土(戌未)：</strong>{_esc("、".join(dry) if dry else "无")}</span>'
        f'</div>'
    )

    return (
        '<div class="dash-panel" id="panel-natal">'
        '<div class="panel-head">排盘总览与五行气候底盘</div>'
        f'<div class="meta-grid">{meta_html}</div>'
        f'<div class="pillars-grid">{"".join(p_cards)}</div>'
        f'<div class="inter-tags">{tags_html}</div>'
        f'{climate_line}'
        f'<div class="viz-row">'
        f'<div class="viz-card viz-bars">{_render_element_bars_svg(wx)}</div>'
        f'<div class="viz-card viz-ring">{_render_yinyang_ring_svg(wx.get("yinyang_balance", {}))}</div>'
        f'</div>'
        f'{alert_html}'
        '</div>'
    )


def _render_luck_dashboard(luck: dict[str, Any]) -> str:
    qiyun = luck.get("qiyun", {})
    schedule = luck.get("dayun_schedule", [])
    liunian = luck.get("liunian_analysis", [])
    liuyue = luck.get("liuyue_analysis", [])

    qiyun_note = f'（{_esc(qiyun["uncertainty_note"])}）' if qiyun.get("uncertainty_note") else ""
    info_bar = (
        '<div class="meta-grid">'
        f'<div class="meta-item"><span class="meta-k">排运方向</span><span class="meta-v">{_esc(qiyun.get("direction",""))}</span></div>'
        f'<div class="meta-item"><span class="meta-k">起运岁数</span><span class="meta-v">{_esc(qiyun.get("start_age_breakdown",""))}{qiyun_note}</span></div>'
        f'<div class="meta-item"><span class="meta-k">首次交运</span><span class="meta-v">{_esc(qiyun.get("first_transition_date",""))}</span></div>'
        f'<div class="meta-item"><span class="meta-k">参考年份</span><span class="meta-v">{_esc(luck.get("ref_year",""))} 年</span></div>'
        '</div>'
    )

    step_cards = []
    default_idx = 0
    for idx, d in enumerate(schedule):
        is_cur = bool(d.get("is_current"))
        if is_cur:
            default_idx = idx
        cur_cls = " dy-current" if is_cur else ""
        s_ch, b_ch = d["ganzhi"][0], d["ganzhi"][1]
        cur_badge = '<span class="dy-now">当前</span>' if is_cur else ""
        rel_short = d.get("gaitou_jiejiao", "").split("（")[0]
        step_cards.append(
            f'<button type="button" class="dy-card{cur_cls}" data-dy-idx="{idx}">'
            f'<div class="dy-step">第{d["step"]}步 {cur_badge}</div>'
            f'<div class="dy-gz"><span class="{_elem_cls(s_ch)}">{_esc(s_ch)}</span><span class="{_elem_cls(b_ch)}">{_esc(b_ch)}</span></div>'
            f'<div class="dy-tg">{_esc(d.get("stem_ten_god",""))} / {_esc(d.get("branch_main_ten_god",""))}</div>'
            f'<div class="dy-age">{d["start_age"]}–{d["end_age"]}岁</div>'
            f'<div class="dy-yr">{_esc(d["start_year_month"])}</div>'
            f'<div class="dy-rel">{_esc(rel_short)}</div>'
            f'</button>'
        )

    ln_cards = []
    for ln in liunian:
        s_ch, b_ch = ln["ganzhi"][0], ln["ganzhi"][1]
        flags = []
        for fl in ln.get("signal_flags", []):
            if fl == "HUANYUN_TRANSITION_YEAR":
                flags.append('<span class="i-tag tag-gold">换运期</span>')
            else:
                flags.append(f'<span class="i-tag tag-risk">{_esc(fl)}</span>')
        if ln.get("fuyin_natal"):
            flags.append('<span class="i-tag tag-warn">伏吟</span>')
        if ln.get("liu_hai_signals"):
            flags.append('<span class="i-tag tag-risk">穿害</span>')
        if ln.get("liu_po_signals"):
            flags.append('<span class="i-tag tag-warn">相破</span>')
        if ln.get("chong_signals"):
            flags.append('<span class="i-tag tag-risk">冲动</span>')
        if ln.get("liu_he_signals"):
            flags.append('<span class="i-tag tag-he">合留</span>')
        ln_cards.append(
            f'<div class="ln-card">'
            f'<div class="ln-yr">{ln["year"]}</div>'
            f'<div class="ln-gz"><span class="{_elem_cls(s_ch)}">{_esc(s_ch)}</span><span class="{_elem_cls(b_ch)}">{_esc(b_ch)}</span></div>'
            f'<div class="ln-tg">{_esc(ln.get("stem_ten_god",""))} / {_esc(ln.get("branch_main_ten_god",""))}</div>'
            f'<div class="ln-dy">运：{_esc("→".join(ln.get("active_dayun", [])))}</div>'
            f'<div class="ln-flags">{"".join(flags) or "<span class=muted>平缓</span>"}</div>'
            f'</div>'
        )

    ly_section = ""
    if liuyue:
        tabs = "".join(
            f'<button type="button" class="ly-tab{" active" if i == 0 else ""}" data-ly-year-idx="{i}">'
            f'{item["year"]} {item["year_ganzhi"]} 流月</button>'
            for i, item in enumerate(liuyue)
        )
        ly_section = (
            '<div class="sub-panel-title">关键年份 12 流月节气看板（点击月份查看四层碰撞）</div>'
            f'<div class="ly-tabs">{tabs}</div>'
            '<div id="ly-grid" class="ly-grid"></div>'
            '<div id="ly-detail" class="detail-box muted">点击上方任一流月卡片查看节气交界与四层作用明细。</div>'
        )

    data_blob = _safe_json_for_script({"dayun": schedule, "liuyue": liuyue, "defaultDy": default_idx})
    return (
        '<div class="dash-panel" id="panel-luck">'
        '<div class="panel-head">交互式一生大运时间轴与岁运看板</div>'
        f'{info_bar}'
        f'<div class="dy-strip">{"".join(step_cards)}</div>'
        '<div id="dy-detail" class="detail-box"></div>'
        '<div class="sub-panel-title">重点流年信号速览</div>'
        f'<div class="ln-grid">{"".join(ln_cards)}</div>'
        f'{ly_section}'
        f'<script id="bazi-luck-data" type="application/json">{data_blob}</script>'
        '</div>'
    )


def _render_synastry_dashboard(syn: dict[str, Any]) -> str:
    pa, pb = syn.get("person_a", {}), syn.get("person_b", {})
    cross = syn.get("cross_interactions", {})
    sync = syn.get("dayun_synchronicity", {})
    cbh = cross.get("cross_branch_hits", {})

    def mini_person(label: str, prof: dict[str, Any]) -> str:
        ps = " ".join(prof.get("pillars", []))
        sc = prof.get("season_climate", {})
        zh = "、".join(f"{x['pillar']}{x['ganzhi']}" for x in prof.get("tiandi_zihe", [])) or "无"
        return (
            f'<div class="syn-card">'
            f'<div class="syn-title">{_esc(label)}（{_esc(prof.get("gender",""))}）</div>'
            f'<div class="syn-pillars">{_esc(ps)}</div>'
            f'<div class="syn-meta">气候：{_esc(sc.get("climate_tag",""))}</div>'
            f'<div class="syn-meta">湿土 {sc.get("wet_earth_count",0)} · 燥土 {sc.get("dry_earth_count",0)} · 自合：{_esc(zh)}</div>'
            f'</div>'
        )

    dp = cross.get("day_pillar_pair", {})
    mp = cross.get("month_pillar_pair", {})
    tags = []
    if dp.get("is_tianhe_dihe"):
        tags.append(("tag-he", f"日柱天合地合（{dp.get('a_day_pillar','')} ↔ {dp.get('b_day_pillar','')}）"))
    if dp.get("is_tianke_dichong"):
        tags.append(("tag-risk", f"日柱天克地冲（{dp.get('a_day_pillar','')} ↔ {dp.get('b_day_pillar','')}）"))
    if mp.get("is_tianhe_dihe"):
        tags.append(("tag-he", f"月柱天合地合（{mp.get('a_month_pillar','')} ↔ {mp.get('b_month_pillar','')}）"))
    if mp.get("is_tianke_dichong"):
        tags.append(("tag-risk", f"月柱天克地冲（{mp.get('a_month_pillar','')} ↔ {mp.get('b_month_pillar','')}）"))
    for k, cls, lbl in (("liu_chong", "tag-risk", "六冲"), ("liu_he", "tag-he", "六合"), ("liu_hai", "tag-risk", "穿害"), ("liu_po", "tag-warn", "六破"), ("an_he", "tag-soft", "暗合")):
        for item in cbh.get(k, [])[:6]:
            mark = "★" if (item.get("hits_spouse_palace") or item.get("hits_month_branch")) else ""
            tags.append((cls, f"{mark}{''.join(item.get('a_pillars',[]))}/{''.join(item.get('b_pillars',[]))} {item.get('type', lbl)}"))
    tags_html = "".join(f'<span class="i-tag {c}">{_esc(t)}</span>' for c, t in tags) or '<span class="muted">无强交叉冲合</span>'

    sync_html = ""
    if sync.get("available"):
        hl = sync.get("timeline_highlights", [])[:12]
        rows = "".join(
            f'<tr class="{"hl-both" if h.get("both_triggered") else ""}">'
            f'<td>{h["year"]} {h["ganzhi"]}</td>'
            f'<td>{_esc("；".join(h.get("a_signals", [])) or "—")}</td>'
            f'<td>{_esc("；".join(h.get("b_signals", [])) or "—")}</td></tr>'
            for h in hl
        )
        if rows:
            sync_html = (
                f'<div class="sub-panel-title">双盘大运流年同频高亮（{_esc(sync.get("window",""))}）</div>'
                f'<div class="table-wrap"><table class="md-table"><thead><tr><th>流年</th><th>甲方信号</th><th>乙方信号</th></tr></thead><tbody>{rows}</tbody></table></div>'
            )

    return (
        '<div class="dash-panel" id="panel-synastry">'
        '<div class="panel-head">双盘对照与跨盘碰撞总览</div>'
        f'<div class="syn-grid">{mini_person("甲盘", pa)}{mini_person("乙盘", pb)}</div>'
        f'<div class="climate-bar"><span><strong>湿燥均衡：</strong>{_esc(cross.get("climate_comparison",{}).get("wet_dry_earth_balance",""))}</span></div>'
        f'<div class="inter-tags">{tags_html}</div>'
        f'{sync_html}'
        '</div>'
    )


def _css(is_pro: bool) -> str:
    if is_pro:
        vars_block = """
        :root {
          --bg: #FAF7F0; --bg-accent: #F2ECE0; --card: #FFFDF8; --ink: #1E293B;
          --text: #2C3440; --muted: #667080; --gold: #B88A32; --gold-soft: #FBF4E4;
          --bronze: #8C6A24; --border: #E5DCCB; --shadow: 0 2px 10px rgba(30,41,59,.05);
          --radius: 8px;
          --font-sans: "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", "Segoe UI", sans-serif;
          --font-serif: "Songti SC", "STSong", "Noto Serif CJK SC", "Source Han Serif SC", "SimSun", Georgia, serif;
          --font-body: var(--font-sans);
          --font-head: var(--font-serif);
          --vol-color: #7A4F10; --vol-badge-bg: #9B2C24; --vol-badge-fg: #FFF9EF;
          --vol-band-bg: linear-gradient(90deg, #F4EAD5 0%, #FAF5E8 65%, rgba(250,247,240,0) 100%);
          --sec-color: #1E293B; --sub-color: #4A5A6E;
        }
        """
    else:
        vars_block = """
        :root {
          --bg: #F5F7FB; --bg-accent: #EBF0F7; --card: #FFFFFF; --ink: #182230;
          --text: #344054; --muted: #667085; --gold: #C28A2E; --gold-soft: #FEF8EC;
          --bronze: #915E14; --border: #E4E7EC; --shadow: 0 8px 26px rgba(24,34,48,.06);
          --radius: 16px;
          --font-sans: "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", "Segoe UI", sans-serif;
          --font-serif: "Songti SC", "STSong", "Noto Serif CJK SC", "Source Han Serif SC", "SimSun", Georgia, serif;
          --font-body: var(--font-sans);
          --font-head: var(--font-sans);
          --vol-color: #8A5810; --vol-badge-bg: linear-gradient(135deg, #1E293B 0%, #334155 100%); --vol-badge-fg: #F7D794;
          --vol-band-bg: linear-gradient(90deg, #FDF5E4 0%, #F7F9FC 70%, rgba(245,247,251,0) 100%);
          --sec-color: #182230; --sub-color: #475467;
        }
        """
    return vars_block + """
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0; background: var(--bg); color: var(--text);
      font-family: var(--font-body); line-height: 1.78; font-size: 16.5px;
      -webkit-font-smoothing: antialiased;
    }
    .topbar {
      position: sticky; top: 0; z-index: 30;
      background: rgba(255,255,255,0.88); backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
    }
    body.theme-pro .topbar { background: rgba(250,247,240,0.92); }
    .topbar-inner {
      max-width: 1020px; margin: 0 auto; padding: 10px 20px;
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: nowrap;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 700; color: var(--ink); font-size: 16px; flex-shrink: 0; }
    .brand-text { white-space: nowrap; }
    .seal {
      display: inline-block; padding: 2px 7px; font-family: var(--font-serif);
      font-size: 13px; letter-spacing: 1px; border: 1.5px solid #B03A2E; color: #B03A2E;
      border-radius: 3px; font-weight: 700; white-space: nowrap;
    }
    .nav-links {
      display: flex; gap: 6px; flex-wrap: nowrap; overflow-x: auto;
      scrollbar-width: none; -ms-overflow-style: none; min-width: 0;
    }
    .nav-links::-webkit-scrollbar { display: none; }
    .nav-links a {
      text-decoration: none; color: var(--muted); font-size: 14.5px;
      padding: 3px 9px; border-radius: 999px; border: 1px solid transparent; white-space: nowrap;
    }
    .nav-links a:hover { color: var(--ink); background: var(--bg-accent); border-color: var(--border); }
    .print-btn {
      cursor: pointer; border: 1px solid var(--gold); background: var(--gold-soft);
      color: var(--bronze); font-size: 14.5px; font-weight: 600;
      padding: 5px 12px; border-radius: 999px; font-family: inherit;
      white-space: nowrap; flex-shrink: 0;
    }
    .print-short { display: none; }
    .print-btn:hover { background: var(--gold); color: #fff; }
    .container { max-width: 1020px; margin: 0 auto; padding: 28px 20px 64px; }
    .hero {
      background: var(--card); border: 1px solid var(--border);
      border-top: 4px solid var(--gold); border-radius: var(--radius);
      padding: 28px 32px; box-shadow: var(--shadow); margin-bottom: 24px;
    }
    body.theme-life .hero { background: linear-gradient(135deg, #FFFFFF 0%, #FDF8EE 100%); }
    .hero-badge {
      display: inline-flex; align-items: center; gap: 8px;
      font-size: 14px; font-weight: 600; color: var(--bronze); margin-bottom: 10px;
      flex-wrap: wrap;
    }
    .hero h1 {
      margin: 0 0 6px; font-family: var(--font-head); font-size: clamp(23px, 3.2vw, 31px);
      font-weight: 800; line-height: 1.3; color: var(--ink); letter-spacing: 0.5px;
    }
    .hero-sub { margin: 0; color: var(--muted); font-size: 16px; }
    .dash-panel {
      background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 22px 24px; box-shadow: var(--shadow); margin-bottom: 22px;
      scroll-margin-top: 64px;
    }
    .panel-head {
      font-family: var(--font-sans); font-size: clamp(17.5px, 2vw, 19px);
      font-weight: 700; color: var(--sec-color); line-height: 1.4;
      padding: 2px 0 9px 11px; margin: 0 0 16px;
      border-left: 3.5px solid var(--gold); border-bottom: 1px solid var(--border);
    }
    .sub-panel-title {
      font-family: var(--font-sans); font-size: 17px; font-weight: 700; color: var(--sub-color);
      margin: 18px 0 10px; padding-bottom: 5px; border-bottom: 1px dashed var(--border);
    }
    .sub-panel-title::before {
      content: "◆"; color: var(--gold); font-size: 11px; margin-right: 7px; vertical-align: 1px;
    }
    .meta-grid {
      display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 8px 16px; margin-bottom: 16px; font-size: 15px;
    }
    .meta-item { display: flex; gap: 8px; align-items: baseline; padding: 4px 0; border-bottom: 1px dashed var(--border); min-width: 0; }
    .meta-k { color: var(--muted); white-space: nowrap; font-size: 14px; flex-shrink: 0; }
    .meta-v { color: var(--ink); font-weight: 500; min-width: 0; overflow-wrap: break-word; }
    .pillars-grid {
      display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 14px;
    }
    .pillar-card {
      border: 1px solid var(--border); border-radius: calc(var(--radius) * 0.85);
      background: var(--bg); padding: 12px 10px; text-align: center;
    }
    .pillar-dm { border-color: var(--gold); background: var(--gold-soft); }
    .pillar-missing { border-style: dashed; opacity: 0.78; }
    .p-head { font-size: 13.5px; color: var(--muted); font-weight: 600; margin-bottom: 2px; }
    .p-tengod { font-size: 14px; font-weight: 600; color: var(--bronze); min-height: 18px; }
    .p-stem, .p-branch { font-family: var(--font-head); font-size: 34px; font-weight: 700; line-height: 1.22; }
    .p-stem-miss, .p-branch-miss { font-size: 30px; color: #94A3B8; line-height: 1.3; }
    .el-wood { color: #1F7A5C; } .el-fire { color: #C0392B; } .el-earth { color: #9E6B24; }
    .el-metal { color: #526378; } .el-water { color: #1D5C8E; }
    .p-badges { min-height: 22px; display: flex; justify-content: center; gap: 4px; flex-wrap: wrap; margin: 6px 0; }
    .p-badge { font-size: 12.5px; padding: 1px 6px; border-radius: 999px; font-weight: 600; }
    .badge-wet { background: #EBF3FA; color: #1D5C8E; border: 1px solid #BFD7EC; }
    .badge-dry { background: #FDEEEB; color: #B03A2E; border: 1px solid #F3C4BC; }
    .badge-zihe { background: var(--gold-soft); color: var(--bronze); border: 1px solid var(--gold); }
    .badge-zihe-cond { background: #F1F5F9; color: #475569; border: 1px dashed #94A3B8; }
    .p-hidden { border-top: 1px solid var(--border); padding-top: 6px; font-size: 13.5px; display: flex; flex-direction: column; gap: 2px; }
    .hs-row { display: flex; justify-content: space-between; gap: 4px; padding: 0 4px; }
    .hs-stem { font-weight: 700; } .hs-tg { color: var(--text); } .hs-role { color: var(--muted); font-size: 12.5px; }
    .inter-tags { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 12px; }
    .i-tag { font-size: 13.5px; padding: 2px 8px; border-radius: 999px; font-weight: 500; border: 1px solid transparent; }
    .tag-he { background: #E8F5F0; color: #17664B; border-color: #B7DEC9; }
    .tag-soft { background: #EBF3FA; color: #1D5C8E; border-color: #C2D9EC; }
    .tag-gold { background: #FBF4E4; color: #8C6A24; border-color: #E3CB8E; }
    .tag-warn { background: #FEF3E2; color: #A65A10; border-color: #F4CFA0; }
    .tag-risk { background: #FDEEEB; color: #B03A2E; border-color: #F2C0B8; }
    .climate-bar {
      display: flex; flex-wrap: wrap; gap: 8px 20px; font-size: 14.5px;
      padding: 8px 12px; background: var(--bg-accent); border-radius: 6px; margin-bottom: 14px;
    }
    .viz-row { display: grid; grid-template-columns: 1.65fr 1fr; gap: 14px; align-items: stretch; }
    .viz-card {
      border: 1px solid var(--border); border-radius: 8px; padding: 10px; background: #fff;
      display: flex; align-items: center; justify-content: center;
    }
    .chart-svg { width: 100%; max-width: 480px; height: auto; display: block; margin: 0 auto; }
    .ring-svg { width: 100%; max-width: 210px; height: auto; display: block; margin: 0 auto; }
    .alerts-box { margin-top: 12px; display: flex; flex-direction: column; gap: 6px; }
    .alert-row { font-size: 14.5px; padding: 7px 11px; border-radius: 6px; border-left: 3px solid var(--gold); background: var(--gold-soft); }
    .alert-critical { border-left-color: #C0392B; background: #FDEEEB; color: #7B241C; }
    .alert-warning { border-left-color: #C28A2E; background: #FEF6E6; color: #7D4E09; }
    .alert-code { font-weight: 700; font-family: ui-monospace, Consolas, monospace; font-size: 13px; margin-right: 4px; }
    .dy-strip { display: grid; grid-template-columns: repeat(auto-fit, minmax(92px, 1fr)); gap: 8px; margin-bottom: 10px; }
    .dy-card {
      cursor: pointer; border: 1px solid var(--border); border-radius: 10px;
      background: var(--bg); padding: 9px 6px; text-align: center; font-family: inherit;
      transition: transform .12s ease, border-color .12s ease, box-shadow .12s ease;
    }
    .dy-card:hover { border-color: var(--gold); transform: translateY(-1px); }
    .dy-card.dy-current { border-color: var(--gold); background: var(--gold-soft); }
    .dy-card.active { border: 2px solid var(--ink); box-shadow: 0 3px 10px rgba(0,0,0,.08); }
    .dy-step { font-size: 12.5px; color: var(--muted); }
    .dy-now { background: var(--gold); color: #fff; padding: 0 4px; border-radius: 4px; font-size: 11.5px; }
    .dy-gz { font-family: var(--font-head); font-size: 23px; font-weight: 700; margin: 2px 0; }
    .dy-tg { font-size: 12.5px; color: var(--bronze); }
    .dy-age { font-size: 12.5px; color: var(--ink); font-weight: 600; }
    .dy-yr { font-size: 12px; color: var(--muted); }
    .dy-rel { font-size: 12px; color: #475569; margin-top: 2px; }
    .detail-box {
      border: 1px solid var(--border); border-left: 3px solid var(--gold);
      background: var(--bg); border-radius: 6px; padding: 11px 14px; font-size: 15px; margin-bottom: 12px;
    }
    .ln-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(112px, 1fr)); gap: 8px; }
    .ln-card { border: 1px solid var(--border); border-radius: 9px; background: var(--bg); padding: 8px; text-align: center; }
    .ln-yr { font-size: 13.5px; font-weight: 700; color: var(--ink); }
    .ln-gz { font-family: var(--font-head); font-size: 21px; font-weight: 700; }
    .ln-tg { font-size: 12.5px; color: var(--bronze); }
    .ln-dy { font-size: 12px; color: var(--muted); margin: 2px 0 4px; }
    .ln-flags { display: flex; flex-wrap: wrap; justify-content: center; gap: 3px; }
    .ly-tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
    .ly-tab {
      cursor: pointer; font-family: inherit; font-size: 14.5px; font-weight: 600;
      padding: 5px 12px; border-radius: 999px; border: 1px solid var(--border);
      background: var(--bg); color: var(--text);
    }
    .ly-tab.active { background: var(--ink); color: #fff; border-color: var(--ink); }
    .ly-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 7px; margin-bottom: 10px; }
    .ly-card {
      cursor: pointer; font-family: inherit; text-align: center; border-radius: 8px;
      padding: 8px 5px; border: 1px solid var(--border); background: #fff;
    }
    .ly-card.ly-risk { border-color: #E6B0AA; background: #FFF5F4; }
    .ly-card.ly-high { border-color: #E5CC8E; background: #FFFBF0; }
    .ly-card.active { outline: 2px solid var(--ink); }
    .ly-jie { font-size: 12px; color: var(--muted); }
    .ly-gz { font-family: var(--font-head); font-size: 19px; font-weight: 700; }
    .ly-date { font-size: 11.5px; color: var(--muted); }
    .ly-tag { display: inline-block; font-size: 11.5px; margin-top: 3px; padding: 1px 5px; border-radius: 4px; }
    .ly-risk .ly-tag { background: #FDEEEB; color: #B03A2E; }
    .ly-high .ly-tag { background: #FBF4E4; color: #8C6A24; }
    .ly-calm .ly-tag { background: #F1F5F9; color: #475569; }
    .syn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 12px; }
    .syn-card { border: 1px solid var(--border); border-radius: 10px; padding: 14px; background: var(--bg); }
    .syn-title { font-weight: 700; color: var(--ink); font-size: 15.5px; }
    .syn-pillars { font-family: var(--font-head); font-size: 22px; font-weight: 700; color: var(--bronze); margin: 4px 0; }
    .syn-meta { font-size: 14.5px; color: var(--muted); }
    .hl-both { background: #FFFBF0 !important; font-weight: 600; }
    .volume-divider {
      margin: 34px 0 18px; padding: 13px 18px;
      background: var(--vol-band-bg);
      border-left: 5px solid var(--gold);
      border-top: 1px solid rgba(184,138,50,0.26);
      border-bottom: 1px solid rgba(184,138,50,0.26);
      scroll-margin-top: 64px;
    }
    body.theme-life .volume-divider {
      border-radius: 12px;
      border-right: 1px solid rgba(194,138,46,0.2);
    }
    .vol-main { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .vol-tag {
      background: var(--vol-badge-bg); color: var(--vol-badge-fg);
      font-family: var(--font-sans); font-size: 15px; font-weight: 700;
      padding: 3px 11px; border-radius: 4px; letter-spacing: 2px; white-space: nowrap;
    }
    body.theme-life .vol-tag { border-radius: 999px; }
    .vol-title {
      font-family: var(--font-serif); font-size: clamp(21px, 2.5vw, 25px);
      font-weight: 800; color: var(--vol-color); letter-spacing: 1px; line-height: 1.3;
    }
    .vol-meta { display: flex; align-items: center; gap: 12px; margin-top: 5px; }
    .vol-sub { font-size: 14px; color: var(--muted); letter-spacing: 0.4px; white-space: nowrap; }
    .vol-rule {
      flex: 1; height: 1px; min-width: 24px;
      background: linear-gradient(90deg, rgba(184,138,50,0.45), rgba(184,138,50,0));
    }
    .report-section {
      background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
      padding: 22px 26px; box-shadow: var(--shadow); margin-bottom: 18px;
      scroll-margin-top: 64px;
    }
    .anchor-card { border-left: 4px solid var(--gold); background: var(--gold-soft); }
    .sec-title {
      margin: 0 0 14px; font-family: var(--font-sans); font-size: clamp(17.5px, 2vw, 19px);
      font-weight: 700; color: var(--sec-color); line-height: 1.4;
      padding: 2px 0 9px 11px; border-left: 3.5px solid var(--gold);
      border-bottom: 1px solid var(--border);
    }
    .sub-title {
      margin: 16px 0 6px; font-family: var(--font-sans); font-size: 17px;
      font-weight: 700; color: var(--sub-color); line-height: 1.45;
    }
    .sub-title::before {
      content: "◆"; color: var(--gold); font-size: 11px; margin-right: 7px; vertical-align: 1px;
    }
    .story-card {
      margin: 12px 0; padding: 12px 16px; border-radius: 10px;
      border: 1px solid var(--border); background: #fff;
    }
    .story-card .sub-title { margin-top: 2px; }
    .story-card .sub-title::before { content: none; }
    .story-good { background: #F6FBF9; border-color: #C9E4D8; }
    .story-good .sub-title { color: #17664B; }
    .story-warn { background: #FFF8F6; border-color: #F2CFC9; }
    .story-warn .sub-title { color: #A93226; }
    .story-archive { background: var(--gold-soft); border-color: #E3CB8E; }
    .md-p { margin: 8px 0; text-align: justify; }
    .md-ul, .md-ol { margin: 8px 0; padding-left: 22px; }
    .md-ul li, .md-ol li { margin: 5px 0; }
    .md-quote {
      margin: 10px 0; padding: 10px 14px; border-left: 3px solid var(--gold);
      background: var(--gold-soft); color: var(--bronze); border-radius: 0 6px 6px 0; font-size: 15.5px;
    }
    .disclaimer-box { border-left-color: #215D8C; background: #F0F6FB; color: #244B6B; }
    .table-wrap {
      overflow-x: auto; -webkit-overflow-scrolling: touch;
      border: 1px solid var(--border); border-radius: 8px;
      margin: 12px 0; background: var(--card);
    }
    .md-table { width: 100%; min-width: 480px; border-collapse: collapse; font-size: 15px; }
    .md-table th {
      background: var(--ink); color: #fff; text-align: left;
      padding: 8px 10px; font-weight: 600; white-space: nowrap;
    }
    .md-table td { padding: 8px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }
    .md-table tbody tr:last-child td { border-bottom: none; }
    .md-table tbody tr:nth-child(even) { background: rgba(241,245,249,0.55); }
    .chip-code {
      font-family: ui-monospace, Consolas, "Microsoft YaHei", monospace;
      font-size: 0.92em; background: var(--bg-accent); color: var(--bronze);
      padding: 1px 5px; border-radius: 4px;
    }
    .pill { display: inline-block; font-size: 13.5px; font-weight: 700; padding: 1px 8px; border-radius: 999px; white-space: nowrap; }
    .pill-go { background: #E3F6EE; color: #156A4C; border: 1px solid #A8DEC6; }
    .pill-build { background: #FEF4DF; color: #9A5B0A; border: 1px solid #F2D299; }
    .pill-hold { background: #FDECEA; color: #A93226; border: 1px solid #F1BDB7; }
    .md-hr { border: none; border-top: 1px solid var(--border); margin: 18px 0; }
    .md-code { background: #F1F5F9; padding: 10px 14px; border-radius: 6px; overflow-x: auto; font-size: 14.5px; }
    .muted { color: var(--muted); font-size: 14px; }
    .footer {
      text-align: center; color: var(--muted); font-size: 14px;
      margin-top: 28px; padding-top: 16px; border-top: 1px solid var(--border);
    }
    @media (max-width: 820px) {
      .dy-strip { grid-template-columns: repeat(4, minmax(0, 1fr)); }
      .dy-card { padding: 7px 4px; }
      .dy-gz { font-size: 20px; }
    }
    @media (max-width: 780px) {
      .brand-text, .nav-ext, .nav-extra, .print-full { display: none; }
      .print-short { display: inline; }
      .topbar-inner { padding: 7px 12px; gap: 8px; flex-wrap: nowrap; }
      .nav-links { gap: 4px; }
      .nav-links a { font-size: 14px; padding: 2px 7px; }
      .print-btn { padding: 4px 10px; font-size: 13.5px; }
      .ly-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    }
    @media (max-width: 720px) {
      .pillars-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
      .pillar-card { padding: 9px 5px; }
      .p-stem, .p-branch { font-size: clamp(24px, 5.5vw, 30px); }
      .p-hidden { font-size: 12.5px; }
      .hs-row { padding: 0 2px; gap: 2px; }
      .p-badge { font-size: 11.5px; padding: 1px 4px; }
      .ln-grid { grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); }
    }
    @media (max-width: 680px) {
      .container { padding: 14px 12px 44px; }
      .hero { padding: 18px 16px; margin-bottom: 16px; }
      .dash-panel { padding: 15px 13px; margin-bottom: 16px; }
      .report-section { padding: 16px 14px; margin-bottom: 14px; }
      .volume-divider { margin: 24px 0 12px; padding: 10px 13px; }
      .vol-sub { white-space: normal; font-size: 13.5px; }
      .vol-rule { display: none; }
      .md-p { text-align: left; }
      .syn-grid { grid-template-columns: 1fr; }
      .climate-bar { flex-direction: column; gap: 4px; font-size: 14px; }
    }
    @media (max-width: 560px) {
      .viz-row { grid-template-columns: 1fr; }
      .ring-svg { max-width: 190px; }
    }
    @media (max-width: 500px) {
      .ly-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 5px; }
      .ly-card { padding: 6px 3px; }
      .ly-gz { font-size: 17.5px; }
    }
    @media (max-width: 420px) {
      .pillars-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
      .dy-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .ln-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 350px) {
      .ly-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media print {
      body { background: #fff !important; font-size: 14.5px; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
      .topbar, .print-btn, .ly-tabs { display: none !important; }
      .container { max-width: none; padding: 0; }
      .hero, .dash-panel, .report-section { box-shadow: none; }
      .hero, .pillar-card, .story-card, .viz-card, .detail-box { break-inside: avoid; }
      .volume-divider, .sec-title, .panel-head, .sub-title { break-after: avoid; }
    }
    """


_INTERACTIVE_JS = """
(function() {
  var dataEl = document.getElementById('bazi-luck-data');
  if (!dataEl) return;
  var data = JSON.parse(dataEl.textContent || '{}');
  var dyList = data.dayun || [];
  var lyList = data.liuyue || [];
  var dyDetail = document.getElementById('dy-detail');
  var dyBtns = document.querySelectorAll('.dy-card');

  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }
  function row(label, items) {
    if (!items || !items.length) return '';
    return '<div><strong>' + esc(label) + '：</strong>' + items.map(esc).join('；') + '</div>';
  }
  function showDy(idx) {
    var d = dyList[idx];
    if (!d || !dyDetail) return;
    dyBtns.forEach(function(b) { b.classList.toggle('active', Number(b.getAttribute('data-dy-idx')) === idx); });
    var html = '<div><strong>第' + d.step + '步 ' + esc(d.ganzhi) + '（' + esc(d.start_year_month) + ' 至 ' + esc(d.end_year_month) + '，' + d.start_age + '–' + d.end_age + '岁）</strong> · ' + esc(d.gaitou_jiejiao) + '</div>';
    html += '<div><strong>藏干十神：</strong>' + (d.branch_hidden_ten_gods || []).map(esc).join('、') + (d.branch_earth_type ? '（' + esc(d.branch_earth_type) + '）' : '') + '</div>';
    if (d.tiandi_zihe) html += '<div><strong>天地自合：</strong>' + esc(d.tiandi_zihe.ganzhi + ' — ' + d.tiandi_zihe.detail) + '</div>';
    html += row('透清引动', (d.tou_qing_hits || []).map(function(h){ return h.stem + '(' + h.ten_god + ')透自' + h.source; }));
    html += row('干合', d.stem_combines);
    html += row('新会/合局', [].concat(d.new_san_hui || [], d.new_san_he || [], d.new_ban_he || []));
    html += row('冲/刑', [].concat(d.tianke_dichong || [], d.liu_chong || [], d.new_san_xing || [], d.xing_pairs || []));
    html += row('合/穿/破/暗合', [].concat(d.liu_he || [], d.liu_hai || [], d.liu_po || [], d.an_he || []));
    dyDetail.innerHTML = html;
  }
  dyBtns.forEach(function(btn) {
    btn.addEventListener('click', function() { showDy(Number(btn.getAttribute('data-dy-idx'))); });
  });
  if (dyList.length) showDy(data.defaultDy || 0);

  var lyGrid = document.getElementById('ly-grid');
  var lyDetail = document.getElementById('ly-detail');
  var lyTabs = document.querySelectorAll('.ly-tab');
  function showLyYear(yIdx) {
    var item = lyList[yIdx];
    if (!item || !lyGrid) return;
    lyTabs.forEach(function(t) { t.classList.toggle('active', Number(t.getAttribute('data-ly-year-idx')) === yIdx); });
    lyGrid.innerHTML = (item.months || []).map(function(m, mi) {
      var cls = m.intensity_tag === '冲穿风控月' ? 'ly-risk' : (m.intensity_tag === '高能引动月' ? 'ly-high' : 'ly-calm');
      var trMark = m.is_transition_month ? ' · 换运' : '';
      return '<button type="button" class="ly-card ' + cls + '" data-mi="' + mi + '">' +
        '<div class="ly-jie">' + esc(m.jie_name) + esc(trMark) + '</div>' +
        '<div class="ly-gz">' + esc(m.ganzhi) + '</div>' +
        '<div class="ly-date">' + esc(m.start_date.slice(5)) + '–' + esc(m.end_date.slice(5)) + '</div>' +
        '<span class="ly-tag">' + esc(m.intensity_tag) + '</span></button>';
    }).join('');
    var cards = lyGrid.querySelectorAll('.ly-card');
    function showMonth(mi) {
      var m = item.months[mi];
      if (!m || !lyDetail) return;
      cards.forEach(function(c) { c.classList.toggle('active', Number(c.getAttribute('data-mi')) === mi); });
      var h = '<div><strong>' + item.year + ' ' + esc(m.ganzhi) + '月（' + esc(m.jie_name) + '起 ' + esc(m.start_time_local) + ' 至 ' + esc(m.end_date) + '）</strong> · 运：' + esc((m.active_dayun || []).join('→')) + ' · ' + esc(m.intensity_tag) + '</div>';
      if (m.transition_note) h += '<div><strong>换运节点：</strong>' + esc(m.transition_note) + '</div>';
      if (m.tiandi_zihe) h += '<div><strong>流月自合：</strong>' + esc(m.tiandi_zihe.detail) + '</div>';
      h += row('四层新局/三刑', [].concat(m.new_assemblies_4layer || [], m.new_san_xing_4layer || []));
      h += row('天克地冲/伏吟', [].concat(m.tkdc_signals || [], m.fuyin_signals || []));
      h += row('冲/刑/穿/破', [].concat(m.chong_signals || [], m.xing_signals || [], m.liu_hai_signals || [], m.liu_po_signals || []));
      h += row('合/暗合/透清', [].concat(m.stem_combines || [], m.liu_he_signals || [], m.an_he_signals || [], (m.tou_qing_hits || []).map(function(t){ return t.stem + '(' + t.ten_god + ')透自' + t.source; })));
      if (h.indexOf('</strong>', h.indexOf('</div>')) === -1) h += '<div>本月无剧烈跨层刑冲穿破，适合稳步积淀。</div>';
      lyDetail.innerHTML = h;
      lyDetail.classList.remove('muted');
    }
    cards.forEach(function(c) { c.addEventListener('click', function() { showMonth(Number(c.getAttribute('data-mi'))); }); });
    var firstKey = item.months.findIndex(function(m) { return m.intensity_tag !== '平缓蓄力月'; });
    showMonth(firstKey >= 0 ? firstKey : 0);
  }
  lyTabs.forEach(function(t) { t.addEventListener('click', function() { showLyYear(Number(t.getAttribute('data-ly-year-idx'))); }); });
  if (lyList.length) showLyYear(0);
})();
"""


def build_html(
    md_text: str,
    skill: str | None,
    title_override: str | None,
    subtitle: str | None,
    main_json: dict[str, Any] | None,
    luck_json: dict[str, Any] | None,
) -> str:
    is_pro = not (skill and skill.endswith("-life"))
    is_full = bool(skill and skill.startswith("bazi-full-"))
    theme_cls = "theme-pro" if is_pro else "theme-life"
    edition_label = SCHEMAS[skill]["edition_label"] if skill and skill in SCHEMAS else "子平八字命理 · Ziping BaZi"
    seal_txt = "子平评注" if is_pro else "气象手记"

    dash_parts: list[str] = []
    has_natal_or_syn = False
    has_syn = False
    has_luck = False
    if main_json:
        if "cross_interactions" in main_json:
            dash_parts.append(_render_synastry_dashboard(main_json))
            has_natal_or_syn = True
            has_syn = True
        elif "pillars" in main_json:
            dash_parts.append(_render_natal_dashboard(main_json))
            has_natal_or_syn = True
        if "dayun_schedule" in main_json and luck_json is None:
            luck_json = main_json
    if luck_json and "dayun_schedule" in luck_json:
        dash_parts.append(_render_luck_dashboard(luck_json))
        has_luck = True

    has_dash = bool(dash_parts)
    if has_dash:
        if has_syn:
            v0_title = "双盘对照与交互图谱" if is_pro else "双盘总览与交互图谱"
            v0_sub = "四柱比勘 · 刑冲穿破 · 大运同频" if is_pro else "基本信息 · 气候互补 · 岁运同频"
        elif has_natal_or_syn and has_luck:
            v0_title = "命盘底盘与岁运图谱" if is_pro else "命盘图谱与运势看板"
            v0_sub = "四柱五行 · 气候藏干 · 交互大运流年月" if is_pro else "四柱五行 · 气候底色 · 交互大运流年月"
        elif has_natal_or_syn:
            v0_title = "命盘底盘与五行图谱" if is_pro else "命盘总览与五行图谱"
            v0_sub = "四柱藏干 · 刑冲会合 · 阴阳气候" if is_pro else "四柱格局 · 五行比例 · 阴阳底色"
        else:
            v0_title = "交互大运与岁运图谱" if is_pro else "大运时间轴与岁运看板"
            v0_sub = "起运交运 · 十年大运 · 流年流月" if is_pro else "人生十年 · 流年信号 · 关键流月"
        dash_parts.insert(0, _render_volume_divider("vol-0", "卷首", v0_title, v0_sub))

    body_html, toc, parsed_title = _markdown_to_html(md_text, skill, has_dash=has_dash)
    doc_title = title_override or parsed_title or "子平八字命理报告"
    today_str = datetime.now().strftime("%Y-%m-%d")

    nav_chunks: list[str] = []
    if is_full:
        if has_dash:
            nav_chunks.append('<a href="#vol-0">卷首<span class="nav-ext"> · 图谱</span></a>')
        if has_natal_or_syn and has_luck:
            nav_chunks.append('<a href="#panel-luck">大运</a>')
        nav_chunks.append('<a href="#vol-1">卷一<span class="nav-ext"> · 原局</span></a>')
        nav_chunks.append('<a href="#vol-2">卷二<span class="nav-ext"> · 岁运</span></a>')
    else:
        if has_dash:
            nav_chunks.append('<a href="#vol-0">卷首</a>')
            nav_chunks.append('<a href="#vol-1">卷一</a>')
        for tid, lbl in toc[:3]:
            nav_chunks.append(f'<a class="nav-extra" href="#{_esc(tid)}">{_esc(lbl)}</a>')
    nav_links_html = "".join(nav_chunks)
    sub_html = f'<p class="hero-sub">{_esc(subtitle)}</p>' if subtitle else ""

    return (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<title>{_esc(doc_title)}</title>\n'
        f'<style>{_css(is_pro)}</style>\n'
        '</head>\n'
        f'<body class="{theme_cls}">\n'
        '<header class="topbar"><div class="topbar-inner">'
        f'<div class="brand"><span class="seal">{seal_txt}</span><span class="brand-text">{_esc(edition_label)}</span></div>'
        f'<nav class="nav-links">{nav_links_html}</nav>'
        '<button type="button" class="print-btn" onclick="window.print()"><span class="print-full">打印 / 另存 PDF</span><span class="print-short">打印</span></button>'
        '</div></header>\n'
        '<main class="container">\n'
        '<div class="hero">'
        f'<div class="hero-badge"><span class="seal">{seal_txt}</span><span>{_esc(edition_label)} · 生成于 {today_str}</span></div>'
        f'<h1>{_esc(doc_title)}</h1>'
        f'{sub_html}'
        '</div>\n'
        f'{"".join(dash_parts)}\n'
        f'{body_html}\n'
        f'<footer class="footer">{_esc(edition_label)} · 离线单文件命书 · 仅作传统文化研习与自我觉察参考</footer>\n'
        '</main>\n'
        f'<script>{_INTERACTIVE_JS}</script>\n'
        '</body>\n</html>\n'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Ziping BaZi Markdown and export self-contained interactive HTML report.")
    parser.add_argument("--skill", choices=sorted(SCHEMAS), help="Target skill schema name (including bazi-full-pro / bazi-full-life).")
    parser.add_argument("--input", required=True, help="Input Markdown file path.")
    parser.add_argument("--output", help="Output .html file path (omit with --validate-only).")
    parser.add_argument("--json", dest="json_path", help="Optional main engine JSON (chart / luck / synastry).")
    parser.add_argument("--luck", dest="luck_path", help="Optional separate DaYun/Liunian/Liuyue JSON for full-book mode.")
    parser.add_argument("--title", help="Optional title override.")
    parser.add_argument("--subtitle", help="Optional subtitle line.")
    parser.add_argument("--strict", action="store_true", help="Enforce frozen headings & zero meta-leakage.")
    parser.add_argument("--validate-only", action="store_true", help="Validate without generating HTML.")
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

    main_json = json.loads(Path(args.json_path).resolve().read_text(encoding="utf-8")) if args.json_path else None
    luck_json = json.loads(Path(args.luck_path).resolve().read_text(encoding="utf-8")) if args.luck_path else None

    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_text = build_html(md_text, args.skill, args.title, args.subtitle, main_json, luck_json)
    out_path.write_text(html_text, encoding="utf-8")
    print(f"OK: exported self-contained HTML report -> {out_path} ({out_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
