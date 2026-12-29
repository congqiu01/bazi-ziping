#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-dependency pure Python 3.12 BaZi synastry engine
for the `bazi-ziping-pro` / `bazi-ziping-life` Plugins (marriage 合婚 & partnership 合伙).
Imports shared astronomical & canonical tables from sibling `bazi_core.py`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bazi_core import (  # noqa: E402
    BLIND_HEAVY_PO,
    BRANCH_ANHE,
    BRANCH_DIRECTION,
    BRANCH_ELEMENT,
    BRANCH_YINYANG,
    BRANCHES,
    CONTROLS,
    DRY_EARTH,
    ELEMENT_ORDER,
    FOUR_SHENG,
    FOUR_ZHENG,
    GENERATES,
    HIDDEN_STEMS,
    JIE_DEFS,
    LIU_CHONG,
    LIU_HAI,
    LIU_HE,
    LIU_PO,
    PILLAR_NAMES,
    SAN_HE,
    SAN_HUI,
    SELF_XING,
    STEM_COMBINES,
    STEM_ELEMENT,
    STEM_YINYANG,
    STEMS,
    WET_EARTH,
    XING_PAIRS,
    XING_THREE,
    _signed_angle_diff,
    apply_china_dst,
    approx_delta_t_sec,
    datetime_to_jd,
    detect_tiandi_zihe,
    equation_of_time_minutes,
    find_solar_term_jd_utc,
    gaitou_jiejiao_label,
    jd_to_datetime_utc,
    parse_pillars_str,
    parse_lunar_input,
    resolve_city,
    solar_longitude_deg,
    solar_to_lunar,
    stems_mutual_control,
    ten_god,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SEASON_CLIMATE = {
    "寅": ("春初", "余寒渐褪·温润升发"),
    "卯": ("仲春", "温润平和·木气专旺"),
    "辰": ("季春", "温湿土旺·水气余藏"),
    "巳": ("夏初", "暖燥渐起·火气初升"),
    "午": ("仲夏", "炎热极旺·阳盛燥烈"),
    "未": ("季夏", "暑燥土厚·余热藏火"),
    "申": ("秋初", "凉肃初起·金旺水生"),
    "酉": ("仲秋", "清肃干爽·金气专旺"),
    "戌": ("季秋", "干燥凉冷·火库敛金"),
    "亥": ("冬初", "寒湿渐起·水旺木生"),
    "子": ("仲冬", "严寒阴极·水气专旺"),
    "丑": ("季冬", "寒湿凝重·水土金库"),
}


def branch_category(b: str) -> str:
    return "四正" if b in FOUR_ZHENG else ("四生" if b in FOUR_SHENG else "四墓")


def _is_ctrl(s1: str, s2: str) -> bool:
    return stems_mutual_control(s1, s2)[0]


def stem_pair_relation(s1: str, s2: str) -> str:
    if s1 == s2:
        return "比和伏吟（同干）"
    pair = frozenset({s1, s2})
    if pair in STEM_COMBINES:
        return f"五合（合化倾向：{STEM_COMBINES[pair]}）"
    e1, e2 = STEM_ELEMENT[s1], STEM_ELEMENT[s2]
    if e1 == e2:
        return f"同行互助（{e1}）"
    if GENERATES[e1] == e2:
        return f"{s1}生{s2}（{e1}生{e2}）"
    if GENERATES[e2] == e1:
        return f"{s2}生{s1}（{e2}生{e1}）"
    pol = "同性正冲克" if STEM_YINYANG[s1] == STEM_YINYANG[s2] else "异性相克"
    return f"{s1}克{s2}（{pol}）" if CONTROLS[e1] == e2 else f"{s2}克{s1}（{pol}）"


def branch_pair_relations(b1: str, b2: str) -> list[str]:
    rels: list[str] = []
    if b1 == b2:
        rels.append("伏吟（同支）")
        if b1 in SELF_XING:
            rels.append(f"{b1}{b2}自刑")
        return rels
    pair = frozenset({b1, b2})
    if pair in LIU_HE:
        rels.append(f"六合（{LIU_HE[pair]}）")
    if pair in LIU_CHONG:
        rels.append("六冲")
    if pair in LIU_HAI:
        rels.append("六害")
    if pair in LIU_PO:
        rels.append("六破")
    if pair in XING_PAIRS:
        rels.append(XING_PAIRS[pair])
    return rels


def compute_person_from_birth(
    label: str,
    birth_str: str,
    tz: float | None,
    city: str | None,
    lon_override: float | None,
    late_zi_same_day: bool,
    dst_mode: str = "auto",
    lunar_input_meta: dict[str, Any] | None = None,
) -> tuple[list[tuple[str, str]], bool, dict[str, Any], list[dict[str, str]]]:
    alerts: list[dict[str, str]] = []
    raw = birth_str.strip()
    date_only = bool(re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", raw))
    civil_dt = None
    if date_only:
        for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
            try:
                d = datetime.strptime(raw, fmt)
                civil_dt = datetime(d.year, d.month, d.day, 12, 0, 0)
                break
            except ValueError:
                continue
    else:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
            try:
                civil_dt = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
    if civil_dt is None:
        raise ValueError(f"{label}盘无法解析出生时间 '{birth_str}'，支持 'YYYY-MM-DD HH:MM' 或 'YYYY-MM-DD'。")

    city_name, city_lon, city_tz, climate_hint = resolve_city(city)
    lon = lon_override if lon_override is not None else city_lon
    if tz is None:
        tz = city_tz if city_tz is not None else 8.0

    dst_applied = False
    std_civil_dt = civil_dt
    if not date_only:
        std_civil_dt, dst_applied, dst_alert = apply_china_dst(
            civil_dt,
            tz,
            city_name,
            dst_mode,
            alert_code=f"CHINA_DST_{label}_ALERT",
            label_prefix=f"{label}盘",
        )
        if dst_alert is not None:
            alerts.append(dst_alert)

    dt_utc = std_civil_dt - timedelta(hours=tz)
    jd_utc = datetime_to_jd(dt_utc)
    dt_sec = approx_delta_t_sec(std_civil_dt.year + (std_civil_dt.month - 0.5) / 12.0)
    jd_tt = jd_utc + dt_sec / 86400.0
    eot_min = equation_of_time_minutes(jd_tt)

    if not date_only and lon is not None:
        tst_dt = std_civil_dt + timedelta(minutes=(lon - tz * 15.0) * 4.0 + eot_min)
    else:
        tst_dt = std_civil_dt
        if not date_only and lon is None:
            alerts.append({"code": f"NO_LOCATION_{label}_ALERT", "level": "warning", "message": f"{label}盘未提供出生地/经度，暂按平钟表时间定柱。"})

    lam_now = solar_longitude_deg(jd_tt)
    month_idx_from_yin = int(((lam_now - 315.0) % 360.0) // 30.0)
    prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
    next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]

    prev_est = jd_utc + _signed_angle_diff(prev_jie_lon, lam_now) / 0.98564736
    next_est = jd_utc + ((next_jie_lon - lam_now) % 360.0) / 0.98564736
    prev_jie_jd_utc = find_solar_term_jd_utc(prev_jie_lon, prev_est, std_civil_dt.year)
    next_jie_jd_utc = find_solar_term_jd_utc(next_jie_lon, next_est, std_civil_dt.year)

    if jd_utc < prev_jie_jd_utc:
        month_idx_from_yin = (month_idx_from_yin - 1) % 12
        prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
        next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]
        next_jie_jd_utc = prev_jie_jd_utc
        prev_jie_jd_utc = find_solar_term_jd_utc(prev_jie_lon, jd_utc - 28.0, std_civil_dt.year)
    elif jd_utc >= next_jie_jd_utc:
        month_idx_from_yin = (month_idx_from_yin + 1) % 12
        prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
        next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]
        prev_jie_jd_utc = next_jie_jd_utc
        next_jie_jd_utc = find_solar_term_jd_utc(next_jie_lon, jd_utc + 28.0, std_civil_dt.year)

    lichun_est = datetime_to_jd(datetime(std_civil_dt.year, 2, 4, 0, 0) - timedelta(hours=tz))
    lichun_jd_utc = find_solar_term_jd_utc(315.0, lichun_est, std_civil_dt.year)
    bazi_year = std_civil_dt.year - 1 if jd_utc < lichun_jd_utc else std_civil_dt.year

    days_to_prev, days_to_next = abs(jd_utc - prev_jie_jd_utc), abs(next_jie_jd_utc - jd_utc)
    if date_only:
        alerts.append({
            "code": f"MISSING_HOUR_{label}_ALERT",
            "level": "warning",
            "message": f"{label}盘仅提供出生日期（无时辰），已按三柱诚实计算，无法判断时柱及日支是否受时支紧贴冲合。",
        })
        if min(days_to_prev, days_to_next) <= 1.0:
            near_name = prev_jie_name if days_to_prev <= days_to_next else next_jie_name
            alerts.append({
                "code": f"JIEQI_DAY_UNCERTAIN_{label}_ALERT",
                "level": "critical",
                "message": f"{label}盘出生日期紧贴节气「{near_name}」交界（±1天内），无时辰则月柱存在跨月不确定性！",
            })
    elif min(days_to_prev, days_to_next) * 24.0 <= 2.0:
        near_name = prev_jie_name if days_to_prev <= days_to_next else next_jie_name
        alerts.append({
            "code": f"JIEQI_BOUNDARY_{label}_ALERT",
            "level": "critical",
            "message": f"{label}盘出生时刻距「{near_name}」交节不足 2 小时，请复核精确分钟！",
        })

    yst, ybr = (bazi_year - 4) % 10, (bazi_year - 4) % 12
    mbr = (month_idx_from_yin + 2) % 12
    mst = ((yst % 5) * 2 + 2 + month_idx_from_yin) % 10

    tst_date = tst_dt.date()
    if date_only:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr])]
        has_hour = False
    elif tst_dt.hour == 23:
        effective_date = tst_date if late_zi_same_day else (tst_date + timedelta(days=1))
        day_idx60 = (54 + (effective_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        hbr = 0
        hst = ((((dst + 1) % 5) * 2) if late_zi_same_day else ((dst % 5) * 2)) % 10
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr]), (STEMS[hst], BRANCHES[hbr])]
        has_hour = True
        alerts.append({"code": f"LATE_ZI_{label}_ALERT", "level": "critical", "message": f"{label}盘真太阳时落在晚子时（{tst_dt.strftime('%H:%M')}），建议核实早晚子日柱归属。"})
    else:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        hbr = ((tst_dt.hour + 1) // 2) % 12
        hst = ((dst % 5) * 2 + hbr) % 10
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr]), (STEMS[hst], BRANCHES[hbr])]
        has_hour = True

    meta = {
        "birth_year": std_civil_dt.year,
        "bazi_year": bazi_year,
        "jd_utc": jd_utc,
        "prev_jie_jd_utc": prev_jie_jd_utc,
        "next_jie_jd_utc": next_jie_jd_utc,
        "city_name": city_name,
        "city_climate_hint": climate_hint,
        "date_only": date_only,
        "tz": tz,
        "dst_applied": dst_applied,
        "true_solar_time": tst_dt.strftime("%Y-%m-%d %H:%M:%S") if not date_only else None,
        "lunar_date": solar_to_lunar(tst_dt.date() if not date_only else civil_dt.date()),
    }
    if lunar_input_meta is not None:
        meta["lunar_input"] = lunar_input_meta
    return pillars, has_hour, meta, alerts


def compute_natal_branch_interactions(pillars: list[tuple[str, str]], target_idx: int) -> dict[str, Any]:
    target_b = pillars[target_idx][1]
    events, adj_month, adj_hour = [], [], []
    for i, (_, b) in enumerate(pillars):
        if i == target_idx:
            continue
        rels = branch_pair_relations(target_b, b)
        if not rels:
            continue
        events.append({"other_pillar": PILLAR_NAMES[i], "pair": f"{target_b}-{b}", "relations": rels, "is_adjacent": abs(i - target_idx) == 1})
        if target_idx == 2 and i == 1:
            adj_month = rels
        if target_idx == 2 and i == 3:
            adj_hour = rels
    return {"events": events, "adjacent_month_interaction": adj_month, "adjacent_hour_interaction": adj_hour}


def build_person_profile(pillars: list[tuple[str, str]], has_hour: bool, gender: str | None, climate_hint: str | None) -> dict[str, Any]:
    dm = pillars[2][0]
    month_stem, month_branch = pillars[1]
    day_branch = pillars[2][1]
    element_counts = {e: 0 for e in ELEMENT_ORDER}
    wet_count = dry_count = 0
    wealth_positions, officer_positions = [], []
    tg_full: Counter[str] = Counter()

    for idx, (s, b) in enumerate(pillars):
        pname = PILLAR_NAMES[idx]
        element_counts[STEM_ELEMENT[s]] += 1
        element_counts[BRANCH_ELEMENT[b]] += 1
        wet_count += b in WET_EARTH
        dry_count += b in DRY_EARTH
        if idx != 2:
            tg = ten_god(dm, s)
            tg_full[tg] += 1
            if tg in ("正财", "偏财"):
                wealth_positions.append(f"{pname}干{s}({tg})")
            elif tg in ("正官", "七杀"):
                officer_positions.append(f"{pname}干{s}({tg})")
        for hs, role in HIDDEN_STEMS[b]:
            tg_h = ten_god(dm, hs)
            if role == "本气":
                tg_full[tg_h] += 1
            if tg_h in ("正财", "偏财"):
                wealth_positions.append(f"{pname}支{b}藏{hs}({tg_h}/{role})")
            elif tg_h in ("正官", "七杀"):
                officer_positions.append(f"{pname}支{b}藏{hs}({tg_h}/{role})")

    season, climate_tag = SEASON_CLIMATE[month_branch]
    star_type = "财星" if gender == "男" else ("官杀" if gender == "女" else "未定（按宫位与真药体用）")
    return {
        "pillars": [f"{s}{b}" for s, b in pillars],
        "four_pillars_str": " ".join(f"{s}{b}" for s, b in pillars),
        "has_hour_pillar": has_hour,
        "gender": gender or "未提供",
        "day_master": dm,
        "day_master_element": STEM_ELEMENT[dm],
        "month_branch": month_branch,
        "season_climate": {
            "season": season,
            "climate_tag": climate_tag,
            "wet_earth_count": wet_count,
            "dry_earth_count": dry_count,
            "element_counts": element_counts,
            "city_climate_hint": climate_hint,
        },
        "ten_god_counts": dict(tg_full),
        "spouse_palace": {
            "branch": day_branch,
            "element": BRANCH_ELEMENT[day_branch],
            "yinyang": BRANCH_YINYANG[day_branch],
            "branch_category": branch_category(day_branch),
            "hidden_stems_with_tengod": [{"stem": hs, "role": role, "element": STEM_ELEMENT[hs], "ten_god": ten_god(dm, hs)} for hs, role in HIDDEN_STEMS[day_branch]],
            "natal_interactions": compute_natal_branch_interactions(pillars, 2),
        },
        "month_pillar_profile": {
            "stem": month_stem,
            "branch": month_branch,
            "stem_tengod": ten_god(dm, month_stem),
            "hidden_stems_with_tengod": [{"stem": hs, "role": role, "element": STEM_ELEMENT[hs], "ten_god": ten_god(dm, hs)} for hs, role in HIDDEN_STEMS[month_branch]],
            "natal_interactions": compute_natal_branch_interactions(pillars, 1),
        },
        "spouse_stars": {"traditional_star_type": star_type, "wealth_positions": wealth_positions, "officer_positions": officer_positions},
        "tiandi_zihe": [
            {"pillar": PILLAR_NAMES[i], **hit}
            for i, (s, b) in enumerate(pillars)
            if (hit := detect_tiandi_zihe(s, b)) is not None
        ],
    }


def analyze_pillar_pair(p1: tuple[str, str], p2: tuple[str, str]) -> dict[str, Any]:
    s1, b1 = p1
    s2, b2 = p2
    return {
        "a_pillar": f"{s1}{b1}",
        "b_pillar": f"{s2}{b2}",
        "stem_relation": stem_pair_relation(s1, s2),
        "branch_relations": branch_pair_relations(b1, b2),
        "is_tianhe_dihe": (frozenset({s1, s2}) in STEM_COMBINES) and (frozenset({b1, b2}) in LIU_HE),
        "is_tianke_dichong": _is_ctrl(s1, s2) and (frozenset({b1, b2}) in LIU_CHONG),
        "is_fuyin": (s1 == s2) and (b1 == b2),
    }


def compute_mutual_ten_gods(observer_dm: str, target_pillars: list[tuple[str, str]]) -> dict[str, Any]:
    stem_tgs, branch_main_tgs = [], []
    counts: Counter[str] = Counter()
    for idx, (s, b) in enumerate(target_pillars):
        pname = PILLAR_NAMES[idx]
        tg_s, tg_b = ten_god(observer_dm, s), ten_god(observer_dm, HIDDEN_STEMS[b][0][0])
        stem_tgs.append({"pillar": pname, "stem": s, "ten_god": tg_s})
        branch_main_tgs.append({"pillar": pname, "branch": b, "main_stem": HIDDEN_STEMS[b][0][0], "ten_god": tg_b})
        counts[tg_s] += 1
        counts[tg_b] += 1
    return {"target_dm_ten_god": ten_god(observer_dm, target_pillars[2][0]), "stem_ten_gods": stem_tgs, "branch_main_ten_gods": branch_main_tgs, "ten_god_summary": dict(counts)}


def compute_cross_interactions(pa: list[tuple[str, str]], pb: list[tuple[str, str]], prof_a: dict[str, Any], prof_b: dict[str, Any]) -> dict[str, Any]:
    ea, eb = prof_a["season_climate"]["element_counts"], prof_b["season_climate"]["element_counts"]
    wet_total = prof_a["season_climate"]["wet_earth_count"] + prof_b["season_climate"]["wet_earth_count"]
    dry_total = prof_a["season_climate"]["dry_earth_count"] + prof_b["season_climate"]["dry_earth_count"]
    if wet_total > dry_total + 1:
        earth_balance = f"湿土偏多（湿{wet_total}:燥{dry_total}），需暖燥/木火疏通"
    elif dry_total > wet_total + 1:
        earth_balance = f"燥土偏多（湿{wet_total}:燥{dry_total}），需湿土/金水润泽"
    else:
        earth_balance = f"湿燥相对均衡（湿{wet_total}:燥{dry_total}）"

    day_raw, month_raw = analyze_pillar_pair(pa[2], pb[2]), analyze_pillar_pair(pa[1], pb[1])
    cross_stem_hits = []
    for ia, (sa, _) in enumerate(pa):
        for ib, (sb, _) in enumerate(pb):
            pair = frozenset({sa, sb})
            if pair in STEM_COMBINES:
                cross_stem_hits.append({"type": "五合", "pair": f"{sa}{sb}", "transform_hint": STEM_COMBINES[pair], "a_pillar": PILLAR_NAMES[ia], "b_pillar": PILLAR_NAMES[ib], "involves_dm": ia == 2 or ib == 2})
            elif _is_ctrl(sa, sb):
                dir_txt = f"{sa}克{sb}" if CONTROLS[STEM_ELEMENT[sa]] == STEM_ELEMENT[sb] else f"{sb}克{sa}"
                cross_stem_hits.append({"type": "直克", "pair": dir_txt, "a_pillar": PILLAR_NAMES[ia], "b_pillar": PILLAR_NAMES[ib], "involves_dm": ia == 2 or ib == 2})

    liu_chong_hits, liu_he_hits, liu_hai_hits, liu_po_hits, an_he_hits, xing_hits = [], [], [], [], [], []
    for ia, (_, ba) in enumerate(pa):
        for ib, (_, bb) in enumerate(pb):
            pair = frozenset({ba, bb})
            base = {"pair": f"{ba}-{bb}", "a_pillars": [PILLAR_NAMES[ia]], "b_pillars": [PILLAR_NAMES[ib]], "hits_spouse_palace": ia == 2 or ib == 2, "hits_month_branch": ia == 1 or ib == 1}
            if pair in LIU_CHONG:
                liu_chong_hits.append({**base, "type": f"{ba}{bb}六冲"})
            if pair in LIU_HE:
                liu_he_hits.append({**base, "type": f"{ba}{bb}六合（{LIU_HE[pair]}）"})
            if pair in LIU_HAI:
                liu_hai_hits.append({**base, "type": f"{ba}{bb}六害"})
            if pair in LIU_PO:
                po_note = " · 盲派重破" if pair in BLIND_HEAVY_PO else ""
                liu_po_hits.append({**base, "type": f"{ba}{bb}六破{po_note}"})
            if pair in BRANCH_ANHE:
                an_he_hits.append({**base, "type": BRANCH_ANHE[pair]})
            if pair in XING_PAIRS:
                xing_hits.append({**base, "type": XING_PAIRS[pair]})
            if ba == bb and ba in SELF_XING:
                xing_hits.append({**base, "type": f"{ba}{bb}自刑"})

    set_a, set_b = {b for _, b in pa}, {b for _, b in pb}
    set_all = set_a | set_b
    san_he_formed, san_hui_formed = [], []
    for members, elem, s, z, m in SAN_HE:
        if members.issubset(set_all) and not members.issubset(set_a) and not members.issubset(set_b):
            a_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pa) if b in members]
            b_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pb) if b in members]
            san_he_formed.append({"type": f"{s}{z}{m}三合{elem}局", "element": elem, "a_pillars": a_ps, "b_pillars": b_ps, "hits_spouse_palace": "日" in a_ps or "日" in b_ps, "hits_month_branch": "月" in a_ps or "月" in b_ps})
    for members, elem, dname, label in SAN_HUI:
        if members.issubset(set_all) and not members.issubset(set_a) and not members.issubset(set_b):
            a_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pa) if b in members]
            b_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pb) if b in members]
            san_hui_formed.append({"type": f"{label}三会{dname}{elem}局", "element": elem, "a_pillars": a_ps, "b_pillars": b_ps, "hits_spouse_palace": "日" in a_ps or "日" in b_ps, "hits_month_branch": "月" in a_ps or "月" in b_ps})
    for members, label in XING_THREE:
        if members.issubset(set_all) and not members.issubset(set_a) and not members.issubset(set_b):
            a_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pa) if b in members]
            b_ps = [PILLAR_NAMES[i] for i, (_, b) in enumerate(pb) if b in members]
            xing_hits.append({"type": label, "pair": "".join(sorted(members)), "a_pillars": a_ps, "b_pillars": b_ps, "hits_spouse_palace": "日" in a_ps or "日" in b_ps, "hits_month_branch": "月" in a_ps or "月" in b_ps})

    return {
        "climate_comparison": {
            "a_climate": prof_a["season_climate"]["climate_tag"],
            "b_climate": prof_b["season_climate"]["climate_tag"],
            "a_strong_elements": [e for e in ELEMENT_ORDER if ea[e] >= 3],
            "b_strong_elements": [e for e in ELEMENT_ORDER if eb[e] >= 3],
            "a_weak_or_missing": [e for e in ELEMENT_ORDER if ea[e] == 0],
            "b_weak_or_missing": [e for e in ELEMENT_ORDER if eb[e] == 0],
            "a_supplies_b_missing": [e for e in ELEMENT_ORDER if eb[e] == 0 and ea[e] >= 2],
            "b_supplies_a_missing": [e for e in ELEMENT_ORDER if ea[e] == 0 and eb[e] >= 2],
            "shared_excess_elements": [e for e in ELEMENT_ORDER if ea[e] >= 3 and eb[e] >= 3],
            "wet_dry_earth_balance": earth_balance,
        },
        "day_pillar_pair": {k: day_raw[k] for k in ("stem_relation", "branch_relations", "is_tianhe_dihe", "is_tianke_dichong", "is_fuyin")} | {"a_day_pillar": day_raw["a_pillar"], "b_day_pillar": day_raw["b_pillar"]},
        "month_pillar_pair": {k: month_raw[k] for k in ("stem_relation", "branch_relations", "is_tianhe_dihe", "is_tianke_dichong", "is_fuyin")} | {"a_month_pillar": month_raw["a_pillar"], "b_month_pillar": month_raw["b_pillar"]},
        "cross_stem_hits": cross_stem_hits,
        "cross_branch_hits": {
            "liu_chong": liu_chong_hits,
            "liu_he": liu_he_hits,
            "liu_hai": liu_hai_hits,
            "liu_po": liu_po_hits,
            "an_he": an_he_hits,
            "xing_formed": xing_hits,
            "san_he_formed": san_he_formed,
            "san_hui_formed": san_hui_formed,
        },
        "mutual_ten_gods": {"b_seen_by_a": compute_mutual_ten_gods(pa[2][0], pb), "a_seen_by_b": compute_mutual_ten_gods(pb[2][0], pa)},
    }


def _build_dayun_schedule(pillars: list[tuple[str, str]], gender: str, birth_year: int, start_age_years: float, first_transition_ym: tuple[int, int] | None = None) -> list[dict[str, Any]]:
    month_idx60 = next(i for i in range(60) if STEMS[i % 10] == pillars[1][0] and BRANCHES[i % 12] == pillars[1][1])
    year_is_yang = STEM_YINYANG[pillars[0][0]] == "阳"
    step_dir = +1 if ((year_is_yang and gender == "男") or (not year_is_yang and gender == "女")) else -1
    if first_transition_ym is not None:
        base_year, base_month = first_transition_ym
    else:
        total_months = round(start_age_years * 12)
        base_year, base_month = birth_year + (total_months // 12), (total_months % 12) + 1
    schedule = []
    for k in range(1, 9):
        idx60 = (month_idx60 + step_dir * k) % 60
        s, b = STEMS[idx60 % 10], BRANCHES[idx60 % 12]
        sy = base_year + (k - 1) * 10
        schedule.append({"step": k, "ganzhi": f"{s}{b}", "stem": s, "branch": b, "start_year": sy, "end_year": sy + 10, "start_year_month": f"{sy:04d}-{base_month:02d}", "end_year_month": f"{sy + 10:04d}-{base_month:02d}", "gaitou_jiejiao": gaitou_jiejiao_label(s, b), "branch_direction": BRANCH_DIRECTION[b]})
    return schedule


def _schedule_from_birth_meta(pillars: list[tuple[str, str]], gender: str, meta: dict[str, Any]) -> list[dict[str, Any]]:
    year_is_yang = STEM_YINYANG[pillars[0][0]] == "阳"
    is_forward = (year_is_yang and gender == "男") or (not year_is_yang and gender == "女")
    diff_days = (meta["next_jie_jd_utc"] - meta["jd_utc"]) if is_forward else (meta["jd_utc"] - meta["prev_jie_jd_utc"])
    start_age_years = diff_days / 3.0
    first_dt = jd_to_datetime_utc(meta["jd_utc"]) + timedelta(hours=meta["tz"], days=round(start_age_years * 365.2425))
    return _build_dayun_schedule(pillars, gender, meta["birth_year"], start_age_years, first_transition_ym=(first_dt.year, first_dt.month))


def _active_and_next(schedule: list[dict[str, Any]], ref_year: int) -> dict[str, Any]:
    for idx, d in enumerate(schedule):
        if d["start_year"] <= ref_year < d["end_year"]:
            return {"current": d, "next": schedule[idx + 1] if idx + 1 < len(schedule) else None}
    return {"current": None, "next": schedule[0]} if ref_year < schedule[0]["start_year"] else {"current": schedule[-1], "next": None}


def _check_person_year_signal(label: str, pillars: list[tuple[str, str]], schedule: list[dict[str, Any]], year: int) -> list[str]:
    signals: list[str] = []
    idx60 = (year - 4) % 60
    ys, yb = STEMS[idx60 % 10], BRANCHES[idx60 % 12]
    active = None
    for d in schedule:
        if d["start_year"] == year:
            signals.append(f"{label}盘换运交界（进入{d['ganzhi']}运）")
        if d["start_year"] <= year < d["end_year"]:
            active = d
    if active is not None:
        if active["stem"] == ys and active["branch"] == yb:
            signals.append(f"{label}盘岁运并临（{ys}{yb}）")
        elif _is_ctrl(active["stem"], ys) and frozenset({active["branch"], yb}) in LIU_CHONG:
            signals.append(f"{label}盘岁运天克地冲（{ys}{yb}冲{active['ganzhi']}）")
    db, mb = pillars[2][1], pillars[1][1]
    if frozenset({yb, db}) in LIU_CHONG:
        signals.append(f"{label}盘流年冲日支（{yb}冲{db}）")
    elif frozenset({yb, db}) in LIU_HE:
        signals.append(f"{label}盘流年合日支（{yb}合{db}）")
    if frozenset({yb, mb}) in LIU_CHONG:
        signals.append(f"{label}盘流年冲提纲（{yb}冲{mb}）")
    return signals


def compute_dayun_synchronicity(
    pa: list[tuple[str, str]], pb: list[tuple[str, str]],
    gender_a: str | None, gender_b: str | None,
    meta_a: dict[str, Any] | None, meta_b: dict[str, Any] | None,
    by_a: int | None, sa_a: float | None, by_b: int | None, sa_b: float | None,
    ref_year: int, window_years: int,
) -> dict[str, Any]:
    missing: list[str] = []
    sched_a = sched_b = None
    if not gender_a:
        missing.append("甲盘缺少性别")
    elif meta_a is not None and not meta_a.get("date_only"):
        sched_a = _schedule_from_birth_meta(pa, gender_a, meta_a)
    elif by_a is not None and sa_a is not None:
        sched_a = _build_dayun_schedule(pa, gender_a, by_a, sa_a)
    else:
        missing.append("甲盘缺少完整出生时间或 --birth-year-a/--start-age-a")

    if not gender_b:
        missing.append("乙盘缺少性别")
    elif meta_b is not None and not meta_b.get("date_only"):
        sched_b = _schedule_from_birth_meta(pb, gender_b, meta_b)
    elif by_b is not None and sa_b is not None:
        sched_b = _build_dayun_schedule(pb, gender_b, by_b, sa_b)
    else:
        missing.append("乙盘缺少完整出生时间或 --birth-year-b/--start-age-b")

    if sched_a is None or sched_b is None:
        return {"available": False, "reason": "未满足双盘大运同频计算条件：" + "；".join(missing) + "。"}

    end_year = ref_year + max(1, window_years) - 1
    highlights = []
    for y in range(ref_year, end_year + 1):
        idx60 = (y - 4) % 60
        sa, sb = _check_person_year_signal("甲", pa, sched_a, y), _check_person_year_signal("乙", pb, sched_b, y)
        if sa or sb:
            highlights.append({"year": y, "ganzhi": f"{STEMS[idx60 % 10]}{BRANCHES[idx60 % 12]}", "a_signals": sa, "b_signals": sb, "both_triggered": bool(sa and sb)})

    return {
        "available": True,
        "window": f"{ref_year}-{end_year}",
        "person_a_current_and_next": _active_and_next(sched_a, ref_year),
        "person_b_current_and_next": _active_and_next(sched_b, ref_year),
        "a_huanyun_years_in_window": [d["start_year"] for d in sched_a if ref_year <= d["start_year"] <= end_year],
        "b_huanyun_years_in_window": [d["start_year"] for d in sched_b if ref_year <= d["start_year"] <= end_year],
        "timeline_highlights": highlights,
    }


def _load_person(
    label: str,
    birth: str | None,
    lunar: str | None,
    is_leap: bool,
    pillars_raw: str | None,
    city: str | None,
    lon: float | None,
    tz: float | None,
    late_zi_same_day: bool,
    dst_mode: str = "auto",
) -> tuple[list[tuple[str, str]], bool, dict[str, Any] | None, str | None, list[dict[str, str]]]:
    provided = sum(x is not None for x in (birth, lunar, pillars_raw))
    if provided > 1:
        raise ValueError(f"{label}盘只能提供 --birth-{label.lower()}、--lunar-{label.lower()} 或 --pillars-{label.lower()} 中的一项。")
    lunar_meta = None
    if lunar:
        birth, lunar_meta = parse_lunar_input(lunar, is_leap=is_leap)
    if birth:
        pillars, has_hour, meta, alerts = compute_person_from_birth(label, birth, tz, city, lon, late_zi_same_day, dst_mode, lunar_meta)
        return pillars, has_hour, meta, meta.get("city_climate_hint"), alerts
    if pillars_raw:
        pillars = parse_pillars_str(pillars_raw, allow_three_pillars=True)
        has_hour = len(pillars) == 4
        _, _, _, climate_hint = resolve_city(city)
        alerts = [] if has_hour else [{"code": f"MISSING_HOUR_{label}_ALERT", "level": "warning", "message": f"{label}盘仅提供三柱干支，已按三柱诚实计算，无法判断时柱及日支是否受时支紧贴冲合。"}]
        return pillars, has_hour, None, climate_hint, alerts
    raise ValueError(f"必须为{label}盘提供 --birth-{label.lower()}、--lunar-{label.lower()} 或 --pillars-{label.lower()}。")


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-dependency Ziping BaZi synastry engine (合婚 / 合伙).")
    parser.add_argument("--mode", choices=["marriage", "partnership"], default="marriage")
    for side, cname in (("a", "甲"), ("b", "乙")):
        parser.add_argument(f"--birth-{side}", help=f"{cname}盘公历出生时间 YYYY-MM-DD HH:MM 或 YYYY-MM-DD")
        parser.add_argument(f"--lunar-{side}", help=f"{cname}盘农历出生时间 YYYY-MM-DD[ HH:MM] 或 YYYY-闰MM-DD[ HH:MM]")
        parser.add_argument(f"--leap-month-{side}", action="store_true", help=f"{cname}盘农历是否为闰月")
        parser.add_argument(f"--pillars-{side}", help=f"{cname}盘四柱（8字）或三柱（6字）")
        parser.add_argument(f"--gender-{side}", choices=["男", "女"], help=f"{cname}盘性别")
        parser.add_argument(f"--city-{side}", help=f"{cname}盘出生地城市")
        parser.add_argument(f"--lon-{side}", type=float, help=f"{cname}盘经度")
        parser.add_argument(f"--tz-{side}", type=float, help=f"{cname}盘时区偏移（小时）")
        parser.add_argument(f"--late-zi-same-day-{side}", action="store_true")
        parser.add_argument(f"--dst-{side}", choices=["auto", "on", "off"], default="auto", help=f"{cname}盘中国大陆 1986–1991 夏令时校正模式")
        parser.add_argument(f"--birth-year-{side}", type=int, help=f"{cname}盘出生公历年（Mode B 排运用）")
        parser.add_argument(f"--start-age-{side}", type=float, help=f"{cname}盘起运岁数（Mode B 排运用）")
    parser.add_argument("--ref-year", type=int, default=2026)
    parser.add_argument("--window-years", type=int, default=10)
    args = parser.parse_args()

    pa, has_hour_a, meta_a, clim_a, alerts_a = _load_person("A", args.birth_a, args.lunar_a, args.leap_month_a, args.pillars_a, args.city_a, args.lon_a, args.tz_a, args.late_zi_same_day_a, args.dst_a)
    pb, has_hour_b, meta_b, clim_b, alerts_b = _load_person("B", args.birth_b, args.lunar_b, args.leap_month_b, args.pillars_b, args.city_b, args.lon_b, args.tz_b, args.late_zi_same_day_b, args.dst_b)
    prof_a = build_person_profile(pa, has_hour_a, args.gender_a, clim_a)
    prof_b = build_person_profile(pb, has_hour_b, args.gender_b, clim_b)

    print(json.dumps({
        "meta": {"mode": args.mode, "ref_year": args.ref_year, "window_years": args.window_years, "alerts": alerts_a + alerts_b},
        "person_a": prof_a,
        "person_b": prof_b,
        "cross_interactions": compute_cross_interactions(pa, pb, prof_a, prof_b),
        "dayun_synchronicity": compute_dayun_synchronicity(
            pa, pb, args.gender_a, args.gender_b, meta_a, meta_b,
            args.birth_year_a, args.start_age_a, args.birth_year_b, args.start_age_b,
            args.ref_year, args.window_years,
        ),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
