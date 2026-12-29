#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-dependency pure Python 3.12 BaZi natal chart & structural analysis engine
for the `bazi-ziping-pro` / `bazi-ziping-life` Plugins (Ziping school).
Imports shared astronomical & canonical tables from sibling `bazi_core.py`.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bazi_core import (  # noqa: E402
    BRANCH_ANHE,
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
    LU_POSITION,
    PILLAR_NAMES,
    SAN_HE,
    SAN_HUI,
    SEASON_BY_BRANCH,
    SELF_XING,
    SIJI_GODS,
    SIXIONG_GODS,
    STEM_COMBINES,
    STEM_ELEMENT,
    STEM_YINYANG,
    STEMS,
    WET_EARTH,
    XING_PAIRS,
    XING_THREE,
    YANG_REN,
    _signed_angle_diff,
    apply_china_dst,
    approx_delta_t_sec,
    datetime_to_jd,
    detect_tiandi_zihe,
    equation_of_time_minutes,
    find_solar_term_jd_utc,
    jd_to_datetime_utc,
    life_stage_element,
    life_stage_stem,
    parse_birth_datetime_flex,
    parse_lunar_input,
    parse_pillars_str,
    resolve_city,
    resolve_commander,
    solar_longitude_deg,
    solar_to_lunar,
    ten_god,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def adjacency_label(i: int, j: int) -> str:
    diff = abs(i - j)
    if diff == 1:
        return "紧贴"
    if diff == 2:
        return "隔一柱"
    return "遥隔"


def relation_direction(s1: str, s2: str) -> str:
    e1, e2 = STEM_ELEMENT[s1], STEM_ELEMENT[s2]
    if e1 == e2:
        return "同气比和"
    if GENERATES[e1] == e2:
        return f"{e1}生{e2}"
    if GENERATES[e2] == e1:
        return f"{e2}生{e1}"
    if CONTROLS[e1] == e2:
        return f"{e1}克{e2}"
    return f"{e2}克{e1}"


def _jie_state_at_utc(jd_utc: float, tz: float, year_hint: int) -> tuple[int, int, str, float, str, float, float]:
    """Return (bazi_year, month_idx_from_yin, prev_name, prev_jd, next_name, next_jd, lam_now)."""
    dt_sec = approx_delta_t_sec(year_hint + 0.5)
    jd_tt = jd_utc + dt_sec / 86400.0
    lam_now = solar_longitude_deg(jd_tt)
    month_idx_from_yin = int(((lam_now - 315.0) % 360.0) // 30.0)
    prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
    next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]

    prev_est = jd_utc + _signed_angle_diff(prev_jie_lon, lam_now) / 0.98564736
    next_est = jd_utc + ((next_jie_lon - lam_now) % 360.0) / 0.98564736
    prev_jie_jd_utc = find_solar_term_jd_utc(prev_jie_lon, prev_est, year_hint)
    next_jie_jd_utc = find_solar_term_jd_utc(next_jie_lon, next_est, year_hint)

    if jd_utc < prev_jie_jd_utc:
        month_idx_from_yin = (month_idx_from_yin - 1) % 12
        prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
        next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]
        next_jie_jd_utc = prev_jie_jd_utc
        prev_jie_jd_utc = find_solar_term_jd_utc(prev_jie_lon, jd_utc - 28.0, year_hint)
    elif jd_utc >= next_jie_jd_utc:
        month_idx_from_yin = (month_idx_from_yin + 1) % 12
        prev_jie_name, prev_jie_lon, _ = JIE_DEFS[month_idx_from_yin]
        next_jie_name, next_jie_lon, _ = JIE_DEFS[(month_idx_from_yin + 1) % 12]
        prev_jie_jd_utc = next_jie_jd_utc
        next_jie_jd_utc = find_solar_term_jd_utc(next_jie_lon, jd_utc + 28.0, year_hint)

    lichun_est = datetime_to_jd(datetime(year_hint, 2, 4, 0, 0) - timedelta(hours=tz))
    lichun_jd_utc = find_solar_term_jd_utc(315.0, lichun_est, year_hint)
    bazi_year = year_hint - 1 if jd_utc < lichun_jd_utc else year_hint
    return bazi_year, month_idx_from_yin, prev_jie_name, prev_jie_jd_utc, next_jie_name, next_jie_jd_utc, lam_now


def compute_pillars_from_birth(
    birth_str: str,
    tz: float,
    city: str | None,
    lon_override: float | None,
    late_zi_same_day: bool,
    dst_mode: str = "auto",
    no_hour: bool = False,
    lunar_input_meta: dict[str, Any] | None = None,
) -> tuple[list[tuple[str, str]], dict[str, Any], list[dict[str, str]]]:
    alerts: list[dict[str, str]] = []
    civil_dt, parsed_date_only = parse_birth_datetime_flex(birth_str)
    date_only = parsed_date_only or no_hour

    city_name, city_lon, city_tz, climate_hint = resolve_city(city)
    lon = lon_override if lon_override is not None else city_lon
    if tz is None:
        tz = city_tz if city_tz is not None else 8.0

    dst_applied = False
    std_civil_dt = civil_dt
    if not date_only:
        std_civil_dt, dst_applied, dst_alert = apply_china_dst(civil_dt, tz, city_name, dst_mode)
        if dst_alert is not None:
            alerts.append(dst_alert)

    dt_utc = std_civil_dt - timedelta(hours=tz)
    jd_utc = datetime_to_jd(dt_utc)
    dt_sec = approx_delta_t_sec(std_civil_dt.year + (std_civil_dt.month - 0.5) / 12.0)
    jd_tt = jd_utc + dt_sec / 86400.0

    if date_only:
        tst_dt = std_civil_dt
        tst_note = "缺出生时辰（三柱模式），按当日正午参考节气，未作时辰真太阳时校正。"
    else:
        eot_min = equation_of_time_minutes(jd_tt)
        if lon is not None:
            lon_offset_min = (lon - tz * 15.0) * 4.0
            total_offset_min = lon_offset_min + eot_min
            tst_dt = std_civil_dt + timedelta(minutes=total_offset_min)
            tst_note = f"经度校正 {lon_offset_min:+.2f} 分 + 均时差 {eot_min:+.2f} 分 = {total_offset_min:+.2f} 分"
            if dst_applied:
                tst_note = f"夏令时 -60.00 分 + {tst_note}"
        else:
            tst_dt = std_civil_dt
            tst_note = "未提供出生地/经度，未作真太阳时经度校正，暂按平钟表时间定日时柱。"
            if dst_applied:
                tst_note = f"已扣除夏令时 60 分钟；{tst_note}"
            alerts.append({
                "code": "NO_LOCATION_ALERT",
                "level": "warning",
                "message": "未提供出生地或经度，无法进行真太阳时校正（西部城市可能相差 15–120 分钟），且无法纳入出生地地元气候底色参考。",
            })

    bazi_year, month_idx_from_yin, prev_jie_name, prev_jie_jd_utc, next_jie_name, next_jie_jd_utc, lam_now = _jie_state_at_utc(
        jd_utc, tz, std_civil_dt.year
    )
    lichun_est = datetime_to_jd(datetime(std_civil_dt.year, 2, 4, 0, 0) - timedelta(hours=tz))
    lichun_jd_utc = find_solar_term_jd_utc(315.0, lichun_est, std_civil_dt.year)
    days_after_jie = jd_utc - prev_jie_jd_utc
    jieqi_day_candidates = None

    if date_only:
        alerts.append({
            "code": "MISSING_HOUR_ALERT",
            "level": "warning",
            "message": "未提供出生时辰，已按三柱诚实计算（受限：无法定晚子时换日、缺时干透清、缺时支紧贴冲合日支、禁断真从/真专旺等全局特殊格）。",
        })
        start_utc = datetime_to_jd(datetime(civil_dt.year, civil_dt.month, civil_dt.day, 0, 0, 0) - timedelta(hours=tz))
        end_utc = datetime_to_jd(datetime(civil_dt.year, civil_dt.month, civil_dt.day, 23, 59, 59) - timedelta(hours=tz))
        by0, mi0, _, _, nj0_name, nj0_jd, _ = _jie_state_at_utc(start_utc, tz, civil_dt.year)
        by1, mi1, _, _, _, _, _ = _jie_state_at_utc(end_utc, tz, civil_dt.year)
        if by0 != by1 or mi0 != mi1:
            jie_local = (jd_to_datetime_utc(nj0_jd) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S")
            y0s, y0b = STEMS[(by0 - 4) % 10], BRANCHES[(by0 - 4) % 12]
            m0s, m0b = STEMS[(((by0 - 4) % 10) % 5 * 2 + 2 + mi0) % 10], BRANCHES[(mi0 + 2) % 12]
            y1s, y1b = STEMS[(by1 - 4) % 10], BRANCHES[(by1 - 4) % 12]
            m1s, m1b = STEMS[(((by1 - 4) % 10) % 5 * 2 + 2 + mi1) % 10], BRANCHES[(mi1 + 2) % 12]
            jieqi_day_candidates = {
                "jie_name": nj0_name,
                "jie_time_local": jie_local,
                "before": f"{y0s}{y0b} {m0s}{m0b}",
                "after": f"{y1s}{y1b} {m1s}{m1b}",
            }
            alerts.append({
                "code": "JIEQI_DAY_UNCERTAIN_ALERT",
                "level": "critical",
                "message": (
                    f"出生当日恰逢「{nj0_name}」交节（约 {jie_local} UTC{tz:+g}），"
                    f"无时辰无法判定交节前后，请双候选核对：{jieqi_day_candidates['before']} vs {jieqi_day_candidates['after']}！"
                ),
            })
    else:
        hours_to_prev = abs(jd_utc - prev_jie_jd_utc) * 24.0
        hours_to_next = abs(next_jie_jd_utc - jd_utc) * 24.0
        if min(hours_to_prev, hours_to_next) <= 2.0:
            near_name = prev_jie_name if hours_to_prev <= hours_to_next else next_jie_name
            near_h = min(hours_to_prev, hours_to_next)
            near_jd = prev_jie_jd_utc if hours_to_prev <= hours_to_next else next_jie_jd_utc
            near_local = jd_to_datetime_utc(near_jd) + timedelta(hours=tz)
            alerts.append({
                "code": "JIEQI_BOUNDARY_ALERT",
                "level": "critical",
                "message": (
                    f"出生时刻距「{near_name}」交节仅约 {near_h:.2f} 小时"
                    f"（交节时刻约 {near_local.strftime('%Y-%m-%d %H:%M:%S')} UTC{tz:+g}），"
                    "若出生记录略有误差，可能跨越月令甚至年柱，务必核实精确出生分钟！"
                ),
            })

    yst = (bazi_year - 4) % 10
    ybr = (bazi_year - 4) % 12
    mbr = (month_idx_from_yin + 2) % 12
    mst = ((yst % 5) * 2 + 2 + month_idx_from_yin) % 10

    tst_date = tst_dt.date()
    if date_only:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        pillars = [
            (STEMS[yst], BRANCHES[ybr]),
            (STEMS[mst], BRANCHES[mbr]),
            (STEMS[dst], BRANCHES[dbr]),
        ]
    elif tst_dt.hour == 23:
        if late_zi_same_day:
            effective_date = tst_date
            day_idx60 = (54 + (effective_date - date(2000, 1, 1)).days) % 60
            dst, dbr = day_idx60 % 10, day_idx60 % 12
            hbr = 0
            hst = (((dst + 1) % 5) * 2 + hbr) % 10
            late_zi_mode = "保持当日日柱，时干按次日子时五鼠遁"
        else:
            effective_date = tst_date + timedelta(days=1)
            day_idx60 = (54 + (effective_date - date(2000, 1, 1)).days) % 60
            dst, dbr = day_idx60 % 10, day_idx60 % 12
            hbr = 0
            hst = ((dst % 5) * 2 + hbr) % 10
            late_zi_mode = "按 23:00 换日柱（默认）"
        alt_date = tst_date if not late_zi_same_day else (tst_date + timedelta(days=1))
        alt_idx60 = (54 + (alt_date - date(2000, 1, 1)).days) % 60
        alt_day = STEMS[alt_idx60 % 10] + BRANCHES[alt_idx60 % 12]
        alerts.append({
            "code": "LATE_ZI_ALERT",
            "level": "critical",
            "message": (
                f"真太阳时落在晚子时（{tst_dt.strftime('%H:%M')}），当前{late_zi_mode}。"
                f"另一派分歧日柱为「{alt_day}」，建议核实并双盘对照验证。"
            ),
        })
        mins_in_day = tst_dt.hour * 60 + tst_dt.minute + tst_dt.second / 60.0
        nearest_boundary_diff = min(
            abs(((mins_in_day - b * 60 + 720) % 1440) - 720) for b in range(1, 24, 2)
        )
        if nearest_boundary_diff <= 10.0:
            alerts.append({
                "code": "HOUR_BOUNDARY_ALERT",
                "level": "warning",
                "message": (
                    f"真太阳时（{tst_dt.strftime('%H:%M:%S')}）距时辰交界仅约 {nearest_boundary_diff:.1f} 分钟，"
                    "若出生记录有误差，需同时校验相邻时柱。"
                ),
            })
        pillars = [
            (STEMS[yst], BRANCHES[ybr]),
            (STEMS[mst], BRANCHES[mbr]),
            (STEMS[dst], BRANCHES[dbr]),
            (STEMS[hst], BRANCHES[hbr]),
        ]
    else:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        hbr = ((tst_dt.hour + 1) // 2) % 12
        hst = ((dst % 5) * 2 + hbr) % 10
        mins_in_day = tst_dt.hour * 60 + tst_dt.minute + tst_dt.second / 60.0
        nearest_boundary_diff = min(
            abs(((mins_in_day - b * 60 + 720) % 1440) - 720) for b in range(1, 24, 2)
        )
        if nearest_boundary_diff <= 10.0:
            alerts.append({
                "code": "HOUR_BOUNDARY_ALERT",
                "level": "warning",
                "message": (
                    f"真太阳时（{tst_dt.strftime('%H:%M:%S')}）距时辰交界仅约 {nearest_boundary_diff:.1f} 分钟，"
                    "若出生记录有误差，需同时校验相邻时柱。"
                ),
            })
        pillars = [
            (STEMS[yst], BRANCHES[ybr]),
            (STEMS[mst], BRANCHES[mbr]),
            (STEMS[dst], BRANCHES[dbr]),
            (STEMS[hst], BRANCHES[hbr]),
        ]

    meta: dict[str, Any] = {
        "input_mode": "birth_datetime",
        "civil_time": civil_dt.strftime("%Y-%m-%d %H:%M:%S") if not parsed_date_only else civil_dt.strftime("%Y-%m-%d"),
        "has_hour_pillar": not date_only,
        "date_only": date_only,
        "dst_mode": dst_mode,
        "dst_applied": dst_applied,
        "timezone": f"UTC{tz:+g}",
        "city": city_name,
        "longitude": lon,
        "city_climate_hint": climate_hint,
        "true_solar_time": tst_dt.strftime("%Y-%m-%d %H:%M:%S") if not date_only else None,
        "tst_note": tst_note,
        "lunar_date": solar_to_lunar(tst_date),
        "solar_longitude_deg": round(lam_now, 4),
        "lichun_local": (jd_to_datetime_utc(lichun_jd_utc) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S"),
        "prev_jie": {"name": prev_jie_name, "time_local": (jd_to_datetime_utc(prev_jie_jd_utc) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S")},
        "next_jie": {"name": next_jie_name, "time_local": (jd_to_datetime_utc(next_jie_jd_utc) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S")},
        "commander": resolve_commander(BRANCHES[mbr], days_after_jie, include_schedule=True),
    }
    if dst_applied:
        meta["standard_civil_time"] = std_civil_dt.strftime("%Y-%m-%d %H:%M:%S")
    if jieqi_day_candidates is not None:
        meta["jieqi_day_candidates"] = jieqi_day_candidates
    if lunar_input_meta is not None:
        meta["lunar_input"] = lunar_input_meta
    return pillars, meta, alerts


def analyze_chart(
    pillars: list[tuple[str, str]],
    meta: dict[str, Any],
    alerts: list[dict[str, str]],
    gender: str | None = None,
) -> dict[str, Any]:
    dm = pillars[2][0]
    dm_elem = STEM_ELEMENT[dm]
    dm_yy = STEM_YINYANG[dm]
    mbr = pillars[1][1]

    pillar_rows = []
    for idx, (s, b) in enumerate(pillars):
        h_list = [
            {
                "stem": hs,
                "element": STEM_ELEMENT[hs],
                "yinyang": STEM_YINYANG[hs],
                "role": role,
                "ten_god": ten_god(dm, hs),
            }
            for hs, role in HIDDEN_STEMS[b]
        ]
        pillar_rows.append({
            "pillar": PILLAR_NAMES[idx],
            "ganzhi": s + b,
            "stem": s,
            "stem_element": STEM_ELEMENT[s],
            "stem_yinyang": STEM_YINYANG[s],
            "stem_ten_god": "日主" if idx == 2 else ten_god(dm, s),
            "branch": b,
            "branch_element": BRANCH_ELEMENT[b],
            "branch_earth_type": ("湿土" if b in WET_EARTH else ("燥土" if b in DRY_EARTH else None)),
            "branch_yinyang": BRANCH_YINYANG[b],
            "hidden_stems": h_list,
            "dm_stage_yinyang_table": life_stage_stem(dm, b),
            "dm_stage_element_table": life_stage_element(dm_elem, b),
        })

    dm_roots = []
    for idx, (_, b) in enumerate(pillars):
        for hs, role in HIDDEN_STEMS[b]:
            if STEM_ELEMENT[hs] == dm_elem:
                if b == LU_POSITION[dm]:
                    rtype = "临官禄根"
                elif YANG_REN[dm] is not None and b == YANG_REN[dm]:
                    rtype = "帝旺刃根"
                elif role == "本气":
                    rtype = "本气根"
                elif role == "墓库":
                    rtype = "墓库根"
                else:
                    rtype = "中气/余气/长生根"
                dm_roots.append({
                    "pillar": PILLAR_NAMES[idx],
                    "branch": b,
                    "stem": hs,
                    "role": role,
                    "root_type": rtype,
                    "is_same_polarity": hs == dm,
                })

    stem_counts = {e: 0 for e in ELEMENT_ORDER}
    branch_main_counts = {e: 0 for e in ELEMENT_ORDER}
    all_hidden_counts = {e: 0 for e in ELEMENT_ORDER}
    yang_chars, yin_chars = 0, 0
    wet_earth_list, dry_earth_list = [], []
    for s, b in pillars:
        stem_counts[STEM_ELEMENT[s]] += 1
        branch_main_counts[STEM_ELEMENT[HIDDEN_STEMS[b][0][0]]] += 1
        for hs, _ in HIDDEN_STEMS[b]:
            all_hidden_counts[STEM_ELEMENT[hs]] += 1
        yang_chars += (STEM_YINYANG[s] == "阳") + (BRANCH_YINYANG[b] == "阳")
        yin_chars += (STEM_YINYANG[s] == "阴") + (BRANCH_YINYANG[b] == "阴")
        if b in WET_EARTH:
            wet_earth_list.append(b)
        elif b in DRY_EARTH:
            dry_earth_list.append(b)

    season, climate_desc = SEASON_BY_BRANCH[mbr]
    combined_8 = {e: stem_counts[e] + branch_main_counts[e] for e in ELEMENT_ORDER}
    wuxing_profile = {
        "season": season,
        "season_climate_baseline": climate_desc,
        "visible_stem_counts": stem_counts,
        "branch_main_qi_counts": branch_main_counts,
        "combined_stem_and_main_qi_counts": combined_8,
        "all_hidden_stem_counts": all_hidden_counts,
        "missing_in_surface_8": [e for e, c in combined_8.items() if c == 0],
        "missing_even_in_hidden": [e for e, c in all_hidden_counts.items() if c == 0],
        "earth_nature": {"wet_earth_chen_chou": wet_earth_list, "dry_earth_xu_wei": dry_earth_list},
        "yinyang_balance": {
            "yang_count": yang_chars,
            "yin_count": yin_chars,
            "is_pure_yang": yang_chars == 8,
            "is_pure_yin": yin_chars == 8,
        },
        "city_climate_hint": meta.get("city_climate_hint"),
    }

    n_pillars = len(pillars)
    other_indices = [i for i in range(n_pillars) if i != 2]
    stem_combinations = []
    pair_stem_counts: dict[str, int] = {}
    for i in range(n_pillars):
        for j in range(i + 1, n_pillars):
            s1, s2 = pillars[i][0], pillars[j][0]
            key = frozenset({s1, s2})
            if key in STEM_COMBINES:
                target = STEM_COMBINES[key]
                pair_stem_counts[s1] = pair_stem_counts.get(s1, 0) + 1
                pair_stem_counts[s2] = pair_stem_counts.get(s2, 0) + 1
                stem_combinations.append({
                    "pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]],
                    "stems": s1 + s2,
                    "ten_gods": [
                        "日主" if i == 2 else ten_god(dm, s1),
                        "日主" if j == 2 else ten_god(dm, s2),
                    ],
                    "adjacency": adjacency_label(i, j),
                    "target_element": target,
                    "month_supports_hua": BRANCH_ELEMENT[mbr] == target,
                })
    for sc in stem_combinations:
        s1, s2 = sc["stems"][0], sc["stems"][1]
        sc["is_jinghe_duhe"] = pair_stem_counts.get(s1, 0) > 1 or pair_stem_counts.get(s2, 0) > 1

    stem_adjacent_relations = [
        {
            "pair": f"{PILLAR_NAMES[i]}干({pillars[i][0]}·{'日主' if i == 2 else ten_god(dm, pillars[i][0])}) — "
                    f"{PILLAR_NAMES[i + 1]}干({pillars[i + 1][0]}·{'日主' if i + 1 == 2 else ten_god(dm, pillars[i + 1][0])})",
            "direction": relation_direction(pillars[i][0], pillars[i + 1][0]),
            "combines": frozenset({pillars[i][0], pillars[i + 1][0]}) in STEM_COMBINES,
        }
        for i in range(n_pillars - 1)
    ]

    branches_only = [b for _, b in pillars]
    bset = set(branches_only)

    branch_san_hui = [
        {"branches": sorted(group), "element": elem, "direction": dname, "includes_month": mbr in group}
        for group, elem, dname, _ in SAN_HUI
        if group.issubset(bset)
    ]
    branch_san_he = [
        {"branches": [s, z, m], "element": elem, "includes_month": mbr in group}
        for group, elem, s, z, m in SAN_HE
        if group.issubset(bset)
    ]

    full_sanhe_elems = {x["element"] for x in branch_san_he}
    branch_ban_he = []
    for group, elem, sheng, zheng, mu in SAN_HE:
        if elem in full_sanhe_elems:
            continue
        present = group & bset
        if len(present) == 2:
            idxs = [i for i, b in enumerate(branches_only) if b in present]
            if present == {sheng, zheng}:
                htype = "生地半合"
            elif present == {zheng, mu}:
                htype = "墓地半合"
            else:
                htype = f"拱合（缺四正{zheng}，无中神不以全会论）"
            branch_ban_he.append({
                "branches": sorted(present),
                "pillars": [PILLAR_NAMES[i] for i in idxs],
                "element": elem,
                "type": htype,
                "includes_month": mbr in present,
            })

    branch_liu_he, branch_liu_chong, branch_hai, branch_po, branch_xing, branch_anhe = [], [], [], [], [], []
    he_involved_pillars: set[int] = set()
    chong_involved_pillars: set[int] = set()

    tiandi_zihe = []
    for i, (ps, pb) in enumerate(pillars):
        hit = detect_tiandi_zihe(ps, pb)
        if hit is not None:
            tiandi_zihe.append({
                "pillar": PILLAR_NAMES[i],
                "ganzhi": hit["ganzhi"],
                "detail": hit["detail"],
                "conditional": hit["conditional"],
            })

    active_three_xing_sets: list[set[str]] = []
    for group, desc in XING_THREE:
        if group.issubset(bset):
            active_three_xing_sets.append(group)
            branch_xing.append({
                "pillars": [PILLAR_NAMES[i] for i, b in enumerate(branches_only) if b in group],
                "branches": "".join(b for b in branches_only if b in group),
                "type": desc,
                "adjacency": "三支全聚",
            })

    for i in range(n_pillars):
        for j in range(i + 1, n_pillars):
            b1, b2 = branches_only[i], branches_only[j]
            adj = adjacency_label(i, j)
            f = frozenset({b1, b2})
            if f in LIU_HE:
                he_involved_pillars.update({i, j})
                branch_liu_he.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "target_element": LIU_HE[f], "adjacency": adj})
            if f in LIU_CHONG:
                chong_involved_pillars.update({i, j})
                branch_liu_chong.append({
                    "pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]],
                    "branches": b1 + b2,
                    "adjacency": adj,
                    "branch_category": "四正战克冲" if b1 in FOUR_ZHENG else ("四生冲动根气" if b1 in FOUR_SHENG else "四墓库相冲"),
                })
            if f in LIU_HAI:
                branch_hai.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "adjacency": adj})
            if f in LIU_PO:
                branch_po.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "adjacency": adj})
            if f in BRANCH_ANHE:
                branch_anhe.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "detail": BRANCH_ANHE[f], "adjacency": adj})
            if b1 == b2 and b1 in SELF_XING:
                branch_xing.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "type": f"{b1}{b2}自刑", "adjacency": adj})
            elif f in XING_PAIRS and not any(f.issubset(g) for g in active_three_xing_sets):
                branch_xing.append({"pillars": [PILLAR_NAMES[i], PILLAR_NAMES[j]], "branches": b1 + b2, "type": XING_PAIRS[f], "adjacency": adj})

    for item in branch_san_hui + branch_san_he:
        for i, b in enumerate(branches_only):
            if b in item["branches"]:
                he_involved_pillars.add(i)

    chong_he_coexist = [f"{PILLAR_NAMES[i]}支({branches_only[i]})" for i in sorted(he_involved_pillars & chong_involved_pillars)]

    month_cat = "四正专气" if mbr in FOUR_ZHENG else ("四生" if mbr in FOUR_SHENG else "四墓杂气")
    visible_other_stems = [(PILLAR_NAMES[i], pillars[i][0]) for i in other_indices]
    month_hidden = HIDDEN_STEMS[mbr]
    transparent_month_stems = []
    for hs, role in month_hidden:
        hit_pillars = [pn for pn, vs in visible_other_stems if vs == hs]
        if hit_pillars:
            tg = ten_god(dm, hs)
            transparent_month_stems.append({
                "stem": hs,
                "role_in_month": role,
                "ten_god": tg,
                "transparent_in": hit_pillars,
                "usage_nature": "四吉神·顺用" if tg in SIJI_GODS else ("四凶神·逆用" if tg in SIXIONG_GODS else "比劫"),
            })

    month_assemblies = [x for x in (branch_san_hui + branch_san_he) if x.get("includes_month")]
    month_main_stem = month_hidden[0][0]
    month_main_tg = ten_god(dm, month_main_stem)

    is_jianlu = mbr == LU_POSITION[dm]
    is_yangren = YANG_REN[dm] is not None and mbr == YANG_REN[dm]
    is_yuejie = (not is_jianlu and not is_yangren) and (month_main_tg in {"比肩", "劫财"})

    candidate_patterns = []
    if is_yangren:
        primary_method = "阳刃格（仅五阳有刃）"
        candidate_patterns.append({
            "pattern": "阳刃格",
            "basis": f"日主{dm}（阳干）生于{mbr}月，帝旺刃位当令",
            "usage_nature": "四凶神·逆用（宜官煞制刃）",
        })
    elif is_jianlu or is_yuejie:
        primary_method = "建禄月劫别取格"
        label = "建禄格" if is_jianlu else "月劫格"
        other_non_bj = [
            f"{pn}干{s}({ten_god(dm, s)})"
            for pn, s in visible_other_stems
            if ten_god(dm, s) not in {"比肩", "劫财"}
        ]
        candidate_patterns.append({
            "pattern": label,
            "basis": f"月令{mbr}本气{month_main_stem}为日主{month_main_tg}，不以本身为用，须别取四柱财官煞食伤",
            "usage_nature": "禄劫另取（逆用制劫或食伤泄秀）",
            "visible_alt_candidates": other_non_bj,
        })
    elif transparent_month_stems:
        non_bj = [t for t in transparent_month_stems if t["ten_god"] not in {"比肩", "劫财"}]
        chosen_list = non_bj if non_bj else transparent_month_stems
        primary_method = "透干定格"
        for t in chosen_list:
            candidate_patterns.append({
                "pattern": f"{t['ten_god']}格",
                "basis": f"月令{mbr}藏{t['stem']}（{t['role_in_month']}）透于{''.join(t['transparent_in'])}干",
                "usage_nature": t["usage_nature"],
            })
    elif month_assemblies:
        primary_method = "会支定格"
        for ma in month_assemblies:
            ae = ma["element"]
            rep_stem = next(s for s, e in STEM_ELEMENT.items() if e == ae and STEM_YINYANG[s] == dm_yy)
            candidate_patterns.append({
                "pattern": f"会局{ae}势（参考{ten_god(dm, rep_stem)}类）",
                "basis": f"月令{mbr}参与{''.join(ma['branches'])}合/会{ae}局",
                "usage_nature": "视十神阴阳与四柱透干细辨",
            })
    elif month_cat == "四正专气":
        primary_method = "四正专气直取"
        candidate_patterns.append({
            "pattern": f"{month_main_tg}格",
            "basis": f"月令{mbr}为四正专气，本气{month_main_stem}虽未透亦直取",
            "usage_nature": "四吉神·顺用" if month_main_tg in SIJI_GODS else "四凶神·逆用",
        })
    else:
        primary_method = "本气/司令兜底"
        cmd = meta.get("commander")
        basis = f"月令{mbr}藏干均未透干、亦未会局，暂以本气{month_main_stem}（{month_main_tg}）立格"
        if cmd:
            cmd_s = cmd["commander_stem"]
            basis += f"；另供参当值司令「{cmd_s}（{ten_god(dm, cmd_s)}）」"
        candidate_patterns.append({
            "pattern": f"{month_main_tg}格",
            "basis": basis,
            "usage_nature": "四吉神·顺用" if month_main_tg in SIJI_GODS else "四凶神·逆用",
        })

    resource_elem = next(e for e, target in GENERATES.items() if target == dm_elem)
    support_8 = combined_8[dm_elem] + combined_8[resource_elem]
    visible_print_stems = [pillars[i][0] for i in other_indices if ten_god(dm, pillars[i][0]) in {"正印", "偏印"}]
    visible_bijie_stems = [pillars[i][0] for i in other_indices if ten_god(dm, pillars[i][0]) in {"比肩", "劫财"}]
    strong_print_roots = [
        (PILLAR_NAMES[i], b, hs)
        for i, (_, b) in enumerate(pillars)
        for hs, role in HIDDEN_STEMS[b]
        if STEM_ELEMENT[hs] == resource_elem and role in {"本气", "临官"}
    ]
    dm_has_hidden_print = any(STEM_ELEMENT[hs] == resource_elem for _, b in pillars for hs, _ in HIDDEN_STEMS[b])

    potential_zhuanwang = support_8 >= 7 and BRANCH_ELEMENT[mbr] in {dm_elem, resource_elem}
    strong_roots = [r for r in dm_roots if r["root_type"] in {"临官禄根", "帝旺刃根", "本气根"}]
    unclashed_strong_print_roots = [
        (pn, b, hs)
        for pn, b, hs in strong_print_roots
        if not any(frozenset({b, ob}) in LIU_CHONG for ob in branches_only)
    ]
    day_branch_has_unclashed_strong_print = any(
        pn == "日" for pn, _, _ in unclashed_strong_print_roots
    )
    has_solid_print_support = (
        (len(visible_print_stems) > 0 and len(strong_print_roots) > 0)
        or len(unclashed_strong_print_roots) >= 2
        or (day_branch_has_unclashed_strong_print and len(dm_roots) > 0)
    )
    potential_cong = (
        len(strong_roots) == 0
        and BRANCH_ELEMENT[mbr] not in {dm_elem, resource_elem}
        and not has_solid_print_support
    )
    cong_note = None
    if potential_cong:
        if len(dm_roots) == 0 and len(visible_print_stems) == 0:
            if visible_bijie_stems or dm_has_hidden_print:
                parts = []
                if visible_bijie_stems:
                    parts.append(f"天干透{'、'.join(visible_bijie_stems)}（比劫虚浮无根难扶）")
                if dm_has_hidden_print:
                    parts.append("支中尚藏微弱暗印")
                cong_note = f"日主地支全无根气且无透印，虽{'、'.join(parts)}，仍须重点核验是否入真从/假从格（顺势勿逆）"
            else:
                cong_note = "日主全无根气且无印比透助，须核验是否入真从格（顺势勿逆）"
        else:
            cong_note = "日主无强根，但支中尚藏微根或透出虚印，属【真从/假从临界边界】，务必查微根与虚印是否被冲克破尽"
        alerts.append({"code": "CONG_BOUNDARY_ALERT", "level": "warning", "message": cong_note})

    dm_tight_combines = [sc for sc in stem_combinations if "日" in sc["pillars"] and sc["adjacency"] == "紧贴"]
    potential_huaqi = any(sc["month_supports_hua"] and not sc["is_jinghe_duhe"] for sc in dm_tight_combines)
    sorted_elems = sorted(combined_8.items(), key=lambda kv: kv[1], reverse=True)
    potential_liangshen = (sorted_elems[0][1] + sorted_elems[1][1]) >= 7 and sorted_elems[1][1] >= 2
    three_pillar_caveat = None
    if n_pillars < 4:
        potential_zhuanwang = False
        potential_cong = False
        potential_liangshen = False
        cong_note = None
        alerts = [a for a in alerts if a["code"] != "CONG_BOUNDARY_ALERT"]
        three_pillar_caveat = "缺时辰三柱模式下不可轻断专旺、从格或两神成象，须待核实时柱后再审。"

    special_flags: dict[str, Any] = {
        "potential_zhuanwang": potential_zhuanwang,
        "potential_cong": potential_cong,
        "cong_note": cong_note,
        "potential_huaqi": potential_huaqi,
        "potential_liangshen": potential_liangshen,
        "top_two_elements": [f"{e}({c})" for e, c in sorted_elems[:2]],
        "note": "特殊格须严格符合“月令无用或气势偏极、合于五行正理”；坚决剔除倒冲/朝阳/飞天禄马/神煞等穿凿外格。",
    }
    if three_pillar_caveat:
        special_flags["three_pillar_caveat"] = three_pillar_caveat

    return {
        "meta": meta,
        "gender": gender or "未提供",
        "has_hour_pillar": n_pillars == 4,
        "four_pillars_str": " ".join(s + b for s, b in pillars),
        "day_master": {"stem": dm, "element": dm_elem, "yinyang": dm_yy},
        "pillars": pillar_rows,
        "day_master_roots": dm_roots,
        "wuxing_climate_profile": wuxing_profile,
        "interactions": {
            "stem_combinations": stem_combinations,
            "stem_adjacent_relations": stem_adjacent_relations,
            "branch_san_hui": branch_san_hui,
            "branch_san_he": branch_san_he,
            "branch_ban_he": branch_ban_he,
            "branch_liu_he": branch_liu_he,
            "branch_liu_chong": branch_liu_chong,
            "branch_xing": branch_xing,
            "branch_hai": branch_hai,
            "branch_po": branch_po,
            "branch_anhe": branch_anhe,
            "tiandi_zihe": tiandi_zihe,
            "chong_he_coexist": chong_he_coexist,
        },
        "pattern_candidates": {
            "month_branch": mbr,
            "month_category": month_cat,
            "is_jianlu": is_jianlu,
            "is_yangren": is_yangren,
            "is_yuejie": is_yuejie,
            "transparent_month_stems": transparent_month_stems,
            "month_branch_assemblies": month_assemblies,
            "primary_candidate_method": primary_method,
            "candidate_patterns": candidate_patterns,
        },
        "special_pattern_flags": special_flags,
        "alerts": alerts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-dependency Ziping BaZi natal chart engine (JSON output).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--birth", help='Gregorian local civil date/datetime, e.g. "1992-05-15 10:30" or "1992-05-15"')
    group.add_argument("--lunar", help='Chinese lunar date/datetime (1900–2100), e.g. "1992-04-13 10:30" or "2020-闰04-01 12:00"')
    group.add_argument("--pillars", help='Four/three pillars string, e.g. "甲申 壬申 乙巳 戊寅" or "甲申 壬申 乙巳"')
    parser.add_argument("--leap-month", action="store_true", help="Mark --lunar month as leap month (闰月).")
    parser.add_argument("--no-hour", action="store_true", help="Force 3-pillar mode ignoring birth hour.")
    parser.add_argument("--tz", type=float, default=None, help="UTC offset hours (default 8.0)")
    parser.add_argument("--city", default=None, help="Birth city name for longitude & climate hint")
    parser.add_argument("--lon", type=float, default=None, help="Birth longitude East+ (overrides city)")
    parser.add_argument("--gender", choices=["男", "女"], default=None, help="Gender (optional)")
    parser.add_argument("--late-zi-same-day", action="store_true", help="Keep same Day Pillar for 23:00–24:00.")
    parser.add_argument("--dst", choices=["auto", "on", "off"], default="auto", help="PRC 1986–1991 DST adjustment mode (default: auto).")
    parser.add_argument("--days-after-jie", type=float, default=None, help="Mode B optional: days after month solar term.")
    args = parser.parse_args()

    alerts: list[dict[str, str]] = []
    if args.birth or args.lunar:
        tz = args.tz if args.tz is not None else 8.0
        lunar_meta = None
        birth_eff = args.birth
        if args.lunar:
            birth_eff, lunar_meta = parse_lunar_input(args.lunar, is_leap=args.leap_month)
        pillars, meta, alerts = compute_pillars_from_birth(
            birth_eff, tz, args.city, args.lon, args.late_zi_same_day, args.dst, args.no_hour, lunar_meta
        )
    else:
        pillars = parse_pillars_str(args.pillars, allow_three_pillars=True)
        city_name, city_lon, _, climate_hint = resolve_city(args.city)
        cmd = resolve_commander(pillars[1][1], args.days_after_jie, include_schedule=True) if args.days_after_jie is not None else None
        if len(pillars) == 3:
            alerts.append({
                "code": "MISSING_HOUR_ALERT",
                "level": "warning",
                "message": "仅输入三柱干支，已按三柱诚实计算（受限：无法定晚子时换日、缺时干透清、缺时支紧贴冲合日支、禁断真从/真专旺等全局特殊格）。",
            })
        if cmd is None:
            alerts.append({
                "code": "NO_COMMANDER_ALERT",
                "level": "info",
                "message": "直接输入干支且未提供交节后天数，取格时以透干/会支/本气为准；若涉杂气深浅争议可补提供出生公历日期。",
            })
        meta = {
            "input_mode": "direct_pillars",
            "has_hour_pillar": len(pillars) == 4,
            "date_only": len(pillars) == 3,
            "city": city_name,
            "longitude": args.lon if args.lon is not None else city_lon,
            "city_climate_hint": climate_hint,
            "commander": cmd,
        }

    print(json.dumps(analyze_chart(pillars, meta, alerts, args.gender), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
