#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zero-dependency pure Python 3.12 BaZi DaYun & Liunian engine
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
    BLIND_HEAVY_PO,
    BRANCH_ANHE,
    BRANCH_DIRECTION,
    BRANCHES,
    DRY_EARTH,
    FOUR_MU,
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
    gaitou_jiejiao_label,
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
    stems_mutual_control,
    ten_god,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def parse_years_arg(raw: str | None, ref_year: int) -> list[int]:
    if not raw:
        return list(range(ref_year - 2, ref_year + 6))
    years: set[int] = set()
    for part in raw.replace("，", ",").split(","):
        p = part.strip()
        if not p:
            continue
        if "-" in p:
            a, b = p.split("-", 1)
            ya, yb = int(a.strip()), int(b.strip())
            if ya > yb:
                ya, yb = yb, ya
            years.update(range(ya, yb + 1))
        else:
            years.add(int(p))
    return sorted(years)


def _jie_state_at_utc(jd_utc: float, tz: float, year_hint: int) -> tuple[int, int, str, float, str, float]:
    """Return (bazi_year, month_idx_from_yin, prev_jie_name, prev_jie_jd_utc, next_jie_name, next_jie_jd_utc)."""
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
    return bazi_year, month_idx_from_yin, prev_jie_name, prev_jie_jd_utc, next_jie_name, next_jie_jd_utc


def compute_pillars_from_birth(
    birth_str: str,
    tz: float | None,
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
        tst_note = "缺出生时辰（三柱模式），按当日正午粗估节气与起运，未作时辰真太阳时校正。"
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
            tst_note = "未提供出生地/经度，暂按平钟表时间定日时柱。"
            if dst_applied:
                tst_note = f"已扣除夏令时 60 分钟；{tst_note}"
            alerts.append({
                "code": "NO_LOCATION_ALERT",
                "level": "warning",
                "message": "未提供出生地或经度，无法进行真太阳时校正，亦缺出生地地元气候参考。",
            })

    bazi_year, month_idx_from_yin, prev_jie_name, prev_jie_jd_utc, next_jie_name, next_jie_jd_utc = _jie_state_at_utc(
        jd_utc, tz, std_civil_dt.year
    )
    days_after_jie = jd_utc - prev_jie_jd_utc
    jieqi_day_candidates = None

    if date_only:
        alerts.append({
            "code": "MISSING_HOUR_APPROX_LUCK_ALERT",
            "level": "warning",
            "message": "未提供出生时辰，已按三柱诚实计算并按当日正午粗排大运（起运岁数误差约 ±4 个月），严禁脑补时柱。",
        })
        start_utc = datetime_to_jd(datetime(civil_dt.year, civil_dt.month, civil_dt.day, 0, 0, 0) - timedelta(hours=tz))
        end_utc = datetime_to_jd(datetime(civil_dt.year, civil_dt.month, civil_dt.day, 23, 59, 59) - timedelta(hours=tz))
        by0, mi0, _, _, nj0_name, nj0_jd = _jie_state_at_utc(start_utc, tz, civil_dt.year)
        by1, mi1, _, _, _, _ = _jie_state_at_utc(end_utc, tz, civil_dt.year)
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
                "message": f"出生当日恰逢「{nj0_name}」交节（约 {jie_local}），无时辰无法判定交节前后，请双候选核对：{jieqi_day_candidates['before']} vs {jieqi_day_candidates['after']}！",
            })
    else:
        hours_to_prev = abs(jd_utc - prev_jie_jd_utc) * 24.0
        hours_to_next = abs(next_jie_jd_utc - jd_utc) * 24.0
        if min(hours_to_prev, hours_to_next) <= 2.0:
            near_name = prev_jie_name if hours_to_prev <= hours_to_next else next_jie_name
            near_h = min(hours_to_prev, hours_to_next)
            alerts.append({
                "code": "JIEQI_BOUNDARY_ALERT",
                "level": "critical",
                "message": f"出生时刻距「{near_name}」交节仅约 {near_h:.2f} 小时，起运岁数与月令均可能敏感变动，请核实精确分钟！",
            })

    yst = (bazi_year - 4) % 10
    ybr = (bazi_year - 4) % 12
    mbr = (month_idx_from_yin + 2) % 12
    mst = ((yst % 5) * 2 + 2 + month_idx_from_yin) % 10

    tst_date = tst_dt.date()
    if date_only:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr])]
    elif tst_dt.hour == 23:
        if late_zi_same_day:
            effective_date = tst_date
            day_idx60 = (54 + (effective_date - date(2000, 1, 1)).days) % 60
            dst, dbr = day_idx60 % 10, day_idx60 % 12
            hbr = 0
            hst = (((dst + 1) % 5) * 2 + hbr) % 10
        else:
            effective_date = tst_date + timedelta(days=1)
            day_idx60 = (54 + (effective_date - date(2000, 1, 1)).days) % 60
            dst, dbr = day_idx60 % 10, day_idx60 % 12
            hbr = 0
            hst = ((dst % 5) * 2 + hbr) % 10
        alerts.append({
            "code": "LATE_ZI_ALERT",
            "level": "critical",
            "message": f"真太阳时落在晚子时（{tst_dt.strftime('%H:%M')}），建议核实日柱归属并双盘验证。",
        })
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr]), (STEMS[hst], BRANCHES[hbr])]
    else:
        day_idx60 = (54 + (tst_date - date(2000, 1, 1)).days) % 60
        dst, dbr = day_idx60 % 10, day_idx60 % 12
        hbr = ((tst_dt.hour + 1) // 2) % 12
        hst = ((dst % 5) * 2 + hbr) % 10
        pillars = [(STEMS[yst], BRANCHES[ybr]), (STEMS[mst], BRANCHES[mbr]), (STEMS[dst], BRANCHES[dbr]), (STEMS[hst], BRANCHES[hbr])]

    meta: dict[str, Any] = {
        "input_mode": "birth_datetime",
        "civil_dt": std_civil_dt,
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
        "jd_utc": jd_utc,
        "prev_jie_name": prev_jie_name,
        "prev_jie_jd_utc": prev_jie_jd_utc,
        "prev_jie_local": (jd_to_datetime_utc(prev_jie_jd_utc) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S"),
        "next_jie_name": next_jie_name,
        "next_jie_jd_utc": next_jie_jd_utc,
        "next_jie_local": (jd_to_datetime_utc(next_jie_jd_utc) + timedelta(hours=tz)).strftime("%Y-%m-%d %H:%M:%S"),
        "commander": resolve_commander(BRANCHES[mbr], days_after_jie, include_schedule=False),
    }
    if dst_applied:
        meta["standard_civil_time"] = std_civil_dt.strftime("%Y-%m-%d %H:%M:%S")
    if jieqi_day_candidates is not None:
        meta["jieqi_day_candidates"] = jieqi_day_candidates
    if lunar_input_meta is not None:
        meta["lunar_input"] = lunar_input_meta
    return pillars, meta, alerts


def build_natal_summary(pillars: list[tuple[str, str]], meta: dict[str, Any]) -> dict[str, Any]:
    dm = pillars[2][0]
    dm_elem = STEM_ELEMENT[dm]
    mbr = pillars[1][1]
    n_p = len(pillars)
    visible_other = [(PILLAR_NAMES[i], pillars[i][0]) for i in range(n_p) if i != 2]
    roots = [
        f"{PILLAR_NAMES[i]}支{b}({hs}·{role})"
        for i, (_, b) in enumerate(pillars)
        for hs, role in HIDDEN_STEMS[b]
        if STEM_ELEMENT[hs] == dm_elem
    ]
    season, sdesc = SEASON_BY_BRANCH[mbr]
    month_hidden = HIDDEN_STEMS[mbr]
    transparent = [
        f"{hs}({ten_god(dm, hs)})透{''.join(pn for pn, vs in visible_other if vs == hs)}"
        for hs, _ in month_hidden
        if any(vs == hs for _, vs in visible_other)
    ]
    return {
        "four_pillars_str": " ".join(s + b for s, b in pillars),
        "has_hour_pillar": n_p == 4,
        "day_master": f"{dm}（{STEM_YINYANG[dm]}{dm_elem}）",
        "month_branch": mbr,
        "month_main_ten_god": ten_god(dm, month_hidden[0][0]),
        "month_transparent": transparent,
        "is_yangren": YANG_REN[dm] is not None and mbr == YANG_REN[dm],
        "is_jianlu": mbr == LU_POSITION[dm],
        "commander": meta.get("commander"),
        "season_climate_baseline": f"{season}·{sdesc}",
        "wet_earth": [b for _, b in pillars if b in WET_EARTH],
        "dry_earth": [b for _, b in pillars if b in DRY_EARTH],
        "dm_roots": roots,
        "pillars_detail": [
            {
                "pillar": PILLAR_NAMES[i],
                "ganzhi": s + b,
                "stem_ten_god": "日主" if i == 2 else ten_god(dm, s),
                "hidden_stems": [f"{hs}({ten_god(dm, hs)}·{role})" for hs, role in HIDDEN_STEMS[b]],
            }
            for i, (s, b) in enumerate(pillars)
        ],
        "natal_stem_combines": [
            f"{PILLAR_NAMES[i]}{pillars[i][0]}-{PILLAR_NAMES[j]}{pillars[j][0]}({STEM_COMBINES[frozenset({pillars[i][0], pillars[j][0]})]})"
            for i in range(n_p) for j in range(i + 1, n_p)
            if frozenset({pillars[i][0], pillars[j][0]}) in STEM_COMBINES
        ],
    }


def _existing_assemblies(branches: list[str]) -> tuple[set[str], set[str]]:
    bset = set(branches)
    return (
        {elem for grp, elem, _, _ in SAN_HUI if grp.issubset(bset)},
        {elem for grp, elem, _, _, _ in SAN_HE if grp.issubset(bset)},
    )


def _active_three_xing(branches: list[str]) -> set[str]:
    bset = set(branches)
    return {desc for grp, desc in XING_THREE if grp.issubset(bset)}


def _tou_qing_hits(
    moving_stem: str,
    dm: str,
    natal_pillars: list[tuple[str, str]],
    extra_branches: list[tuple[str, str]] | tuple[str, str] | None = None,
) -> list[dict[str, Any]]:
    other_idx = [i for i in range(len(natal_pillars)) if i != 2]
    if moving_stem in {natal_pillars[i][0] for i in other_idx}:
        return []
    hits = [
        {
            "source": f"原局{PILLAR_NAMES[i]}支({nb})",
            "stem": hs,
            "role": role,
            "ten_god": ten_god(dm, hs),
            "is_month_branch": i == 1,
        }
        for i, (_, nb) in enumerate(natal_pillars)
        for hs, role in HIDDEN_STEMS[nb]
        if hs == moving_stem
    ]
    extras: list[tuple[str, str]] = []
    if isinstance(extra_branches, tuple):
        extras = [extra_branches]
    elif extra_branches:
        extras = list(extra_branches)
    for label, eb in extras:
        hits.extend(
            {
                "source": f"{label}支({eb})",
                "stem": hs,
                "role": role,
                "ten_god": ten_god(dm, hs),
                "is_month_branch": False,
            }
            for hs, role in HIDDEN_STEMS[eb]
            if hs == moving_stem
        )
    return hits


def _branch_pair_signals(b_move: str, target_label: str, b_target: str, target_idx: int | None) -> dict[str, Any]:
    f = frozenset({b_move, b_target})
    out: dict[str, Any] = {}
    if f in LIU_HE:
        out["liu_he"] = f"{b_move}{b_target}合{LIU_HE[f]}（与{target_label}）"
    if f in LIU_CHONG:
        tags = []
        if target_idx == 1:
            tags.append("冲提纲/月支")
        elif target_idx == 2:
            tags.append("冲配偶宫/日支")
        if b_move in FOUR_MU:
            tags.append("冲开墓库")
        tag_str = (" · " + "，".join(tags)) if tags else ""
        out["liu_chong"] = f"{b_move}{b_target}冲（与{target_label}{tag_str}）"
    if f in LIU_HAI:
        out["liu_hai"] = f"{b_move}{b_target}穿害（与{target_label}）"
    if f in LIU_PO:
        po_note = " · 盲派重破" if f in BLIND_HEAVY_PO else ""
        out["liu_po"] = f"{b_move}{b_target}破（与{target_label}{po_note}）"
    if f in BRANCH_ANHE:
        out["an_he"] = f"{BRANCH_ANHE[f]}（与{target_label}）"
    if b_move == b_target and b_move in SELF_XING:
        out["xing"] = f"{b_move}{b_target}自刑（与{target_label}）"
    elif f in XING_PAIRS:
        out["xing"] = f"{b_move}{b_target}：{XING_PAIRS[f]}（与{target_label}）"
    return out


def analyze_dayun_step(step_info: dict[str, Any], natal_pillars: list[tuple[str, str]]) -> dict[str, Any]:
    dm = natal_pillars[2][0]
    dm_elem = STEM_ELEMENT[dm]
    ls, lb = step_info["ganzhi"][0], step_info["ganzhi"][1]
    natal_branches = [b for _, b in natal_pillars]
    natal_hui, natal_he = _existing_assemblies(natal_branches)
    natal_3xing = _active_three_xing(natal_branches)

    comb_branches = natal_branches + [lb]
    comb_hui, comb_he = _existing_assemblies(comb_branches)
    new_san_hui = [f"{label}三会{dname}{elem}局" for grp, elem, dname, label in SAN_HUI if elem in (comb_hui - natal_hui)]
    new_san_he = [f"{s}{z}{m}三合{elem}局" for grp, elem, s, z, m in SAN_HE if elem in (comb_he - natal_he)]
    new_ban_he = []
    for grp, elem, sheng, zheng, mu in SAN_HE:
        if elem in comb_he or lb not in grp:
            continue
        overlap = grp & set(natal_branches)
        if len(overlap) == 1:
            ob = next(iter(overlap))
            if ob != lb:
                pair = {lb, ob}
                htype = "生地半合" if pair == {sheng, zheng} else ("墓地半合" if pair == {zheng, mu} else f"拱合（缺{zheng}）")
                new_ban_he.append(f"{lb}{ob}{htype}{elem}")

    new_3xing = list(_active_three_xing(comb_branches) - natal_3xing)
    stem_combines, stem_controls, tianke_dichong, fuyin = [], [], [], []
    liu_he_list, liu_chong_list, liu_hai_list, liu_po_list, an_he_list, xing_list = [], [], [], [], [], []
    key_stem_roots = [
        f"运支{lb}为{PILLAR_NAMES[i]}干{natal_pillars[i][0]}({ten_god(dm, natal_pillars[i][0])})之{life_stage_stem(natal_pillars[i][0], lb)}"
        for i in range(len(natal_pillars))
        if i != 2 and life_stage_stem(natal_pillars[i][0], lb) in {"长生", "临官", "帝旺"}
    ]

    for i, (ns, nb) in enumerate(natal_pillars):
        plabel = f"原局{PILLAR_NAMES[i]}柱({ns}{nb})"
        key = frozenset({ls, ns})
        if key in STEM_COMBINES:
            note = "合日主" if i == 2 else f"合{PILLAR_NAMES[i]}干({ten_god(dm, ns)})"
            stem_combines.append(f"{ls}{ns}合{STEM_COMBINES[key]}（{note}）")
        ctrl, desc = stems_mutual_control(ls, ns)
        if ctrl:
            stem_controls.append(f"{desc}（对{PILLAR_NAMES[i]}干{ten_god(dm, ns) if i != 2 else '日主'}）")
        sig = _branch_pair_signals(lb, plabel, nb, i)
        if "liu_he" in sig:
            liu_he_list.append(sig["liu_he"])
        if "liu_chong" in sig:
            liu_chong_list.append(sig["liu_chong"])
        if "liu_hai" in sig:
            liu_hai_list.append(sig["liu_hai"])
        if "liu_po" in sig:
            liu_po_list.append(sig["liu_po"])
        if "an_he" in sig:
            an_he_list.append(sig["an_he"])
        if "xing" in sig:
            xing_list.append(sig["xing"])
        if ctrl and frozenset({lb, nb}) in LIU_CHONG:
            tianke_dichong.append(f"天克地冲{plabel}")
        if ls == ns and lb == nb:
            fuyin.append(f"伏吟{plabel}")

    if new_3xing:
        active_grps = [grp for grp, desc in XING_THREE if desc in new_3xing]
        xing_list = [xstr for xstr in xing_list if not any(len(set(xstr[:2])) == 2 and set(xstr[:2]).issubset(g) for g in active_grps)]

    result = dict(step_info)
    result.update({
        "stem_ten_god": ten_god(dm, ls),
        "branch_main_ten_god": ten_god(dm, HIDDEN_STEMS[lb][0][0]),
        "branch_hidden_ten_gods": [f"{hs}({ten_god(dm, hs)}·{r})" for hs, r in HIDDEN_STEMS[lb]],
        "branch_earth_type": "湿土" if lb in WET_EARTH else ("燥土" if lb in DRY_EARTH else None),
        "branch_direction": BRANCH_DIRECTION[lb],
        "gaitou_jiejiao": gaitou_jiejiao_label(ls, lb),
        "dm_stage_yinyang_table": life_stage_stem(dm, lb),
        "dm_stage_element_table": life_stage_element(dm_elem, lb),
        "key_stem_roots_gained": key_stem_roots,
        "tou_qing_hits": _tou_qing_hits(ls, dm, natal_pillars),
        "stem_combines": stem_combines,
        "stem_controls": stem_controls,
        "new_san_hui": new_san_hui,
        "new_san_he": new_san_he,
        "new_ban_he": new_ban_he,
        "new_san_xing": new_3xing,
        "liu_he": liu_he_list,
        "liu_chong": liu_chong_list,
        "liu_hai": liu_hai_list,
        "liu_po": liu_po_list,
        "an_he": an_he_list,
        "tiandi_zihe": detect_tiandi_zihe(ls, lb),
        "xing_pairs": xing_list,
        "tianke_dichong": tianke_dichong,
        "fuyin": fuyin,
    })
    return result


def analyze_liunian_year(
    year: int,
    natal_pillars: list[tuple[str, str]],
    dayun_schedule: list[dict[str, Any]],
) -> dict[str, Any]:
    dm = natal_pillars[2][0]
    ys, yb = STEMS[(year - 4) % 10], BRANCHES[(year - 4) % 12]
    gz = ys + yb

    active_steps = [d for d in dayun_schedule if d["start_year"] <= year < d["end_year"]]
    if not active_steps and dayun_schedule:
        active_steps = [] if year < dayun_schedule[0]["start_year"] else [dayun_schedule[-1]]

    transition_note = None
    is_transition_year = False
    for d in dayun_schedule:
        if abs(year - d["start_year"]) <= 1 and d["step"] > 1:
            is_transition_year = True
            if year == d["start_year"]:
                prev_d = dayun_schedule[d["step"] - 2]
                transition_note = f"换运交界年（{d['start_year_month']} 由「{prev_d['ganzhi']}」交入「{d['ganzhi']}」）"
                active_steps = [prev_d, d]
            elif year == d["start_year"] - 1:
                transition_note = f"换运前夕预震年（次年 {d['start_year_month']} 交入「{d['ganzhi']}」）"
            else:
                transition_note = f"新运初入适应年（{d['start_year_month']} 刚交入「{d['ganzhi']}」）"
            break

    natal_branches = [b for _, b in natal_pillars]
    primary_dy = active_steps[-1] if active_steps else None
    db = primary_dy["ganzhi"][1] if primary_dy else None

    base_branches = natal_branches + ([db] if db else [])
    comb_branches = base_branches + [yb]
    base_hui, base_he = _existing_assemblies(base_branches)
    base_3xing = _active_three_xing(base_branches)
    comb_hui, comb_he = _existing_assemblies(comb_branches)
    comb_3xing = _active_three_xing(comb_branches)

    new_assemblies_3layer = (
        [f"{label}三会{dname}{elem}局" for grp, elem, dname, label in SAN_HUI if elem in (comb_hui - base_hui)]
        + [f"{s}{z}{m}三合{elem}局" for grp, elem, s, z, m in SAN_HE if elem in (comb_he - base_he)]
    )
    new_ban_he = []
    for grp, elem, sheng, zheng, mu in SAN_HE:
        if elem in comb_he or yb not in grp:
            continue
        overlap = grp & set(base_branches)
        if len(overlap) == 1:
            ob = next(iter(overlap))
            if ob != yb:
                pair = {yb, ob}
                htype = "生地半合" if pair == {sheng, zheng} else ("墓地半合" if pair == {zheng, mu} else f"拱合（缺{zheng}）")
                new_ban_he.append(f"{yb}{ob}{htype}{elem}")

    new_san_xing_3layer = list(comb_3xing - base_3xing)
    stem_combines, chong_signals, xing_signals = [], [], []
    liu_he_signals, liu_hai_signals, liu_po_signals, an_he_signals = [], [], [], []
    tianke_dichong_natal, tianke_dichong_dayun, fuyin_natal = [], [], []
    suiyun_binglin = False

    for i, (ns, nb) in enumerate(natal_pillars):
        plabel = f"原局{PILLAR_NAMES[i]}柱({ns}{nb})"
        if frozenset({ys, ns}) in STEM_COMBINES:
            stem_combines.append(f"{ys}{ns}合{STEM_COMBINES[frozenset({ys, ns})]}（与{PILLAR_NAMES[i]}干）")
        ctrl, _ = stems_mutual_control(ys, ns)
        sig = _branch_pair_signals(yb, plabel, nb, i)
        if "liu_he" in sig:
            liu_he_signals.append(sig["liu_he"])
        if "liu_chong" in sig:
            chong_signals.append(sig["liu_chong"])
        if "liu_hai" in sig:
            liu_hai_signals.append(sig["liu_hai"])
        if "liu_po" in sig:
            liu_po_signals.append(sig["liu_po"])
        if "an_he" in sig:
            an_he_signals.append(sig["an_he"])
        if "xing" in sig:
            xing_signals.append(sig["xing"])
        if ctrl and frozenset({yb, nb}) in LIU_CHONG:
            tianke_dichong_natal.append(f"流年天克地冲{plabel}")
        if ys == ns and yb == nb:
            fuyin_natal.append(f"流年伏吟{plabel}")

    for dy in active_steps:
        d_s, d_b = dy["ganzhi"][0], dy["ganzhi"][1]
        dlabel = f"大运({d_s}{d_b})"
        if ys == d_s and yb == d_b:
            suiyun_binglin = True
        if frozenset({ys, d_s}) in STEM_COMBINES:
            stem_combines.append(f"{ys}{d_s}合{STEM_COMBINES[frozenset({ys, d_s})]}（与{dlabel}）")
        ctrl, _ = stems_mutual_control(ys, d_s)
        sig = _branch_pair_signals(yb, dlabel, d_b, None)
        if "liu_he" in sig:
            liu_he_signals.append("岁运相合：" + sig["liu_he"])
        if "liu_chong" in sig:
            chong_signals.append("岁运相冲：" + sig["liu_chong"])
        if "liu_hai" in sig:
            liu_hai_signals.append("岁运穿害：" + sig["liu_hai"])
        if "liu_po" in sig:
            liu_po_signals.append("岁运相破：" + sig["liu_po"])
        if "an_he" in sig:
            an_he_signals.append("岁运暗合：" + sig["an_he"])
        if "xing" in sig:
            xing_signals.append(sig["xing"])
        if ctrl and frozenset({yb, d_b}) in LIU_CHONG:
            tianke_dichong_dayun.append(f"岁运天克地冲（{gz} vs {d_s}{d_b}）")

    risk_flags = []
    if suiyun_binglin:
        risk_flags.append("岁运并临")
    if tianke_dichong_dayun:
        risk_flags.append("岁运天克地冲")
    if tianke_dichong_natal:
        risk_flags.append("流年天克地冲原局")
    if new_san_xing_3layer:
        risk_flags.append("三刑全聚")
    if is_transition_year:
        risk_flags.append("HUANYUN_TRANSITION_YEAR")

    return {
        "year": year,
        "ganzhi": gz,
        "active_dayun": [d["ganzhi"] for d in active_steps] if active_steps else ["未起运（童限）"],
        "stem_ten_god": ten_god(dm, ys),
        "branch_main_ten_god": ten_god(dm, HIDDEN_STEMS[yb][0][0]),
        "branch_hidden_ten_gods": [f"{hs}({ten_god(dm, hs)}·{r})" for hs, r in HIDDEN_STEMS[yb]],
        "branch_earth_type": "湿土" if yb in WET_EARTH else ("燥土" if yb in DRY_EARTH else None),
        "gaitou_jiejiao": gaitou_jiejiao_label(ys, yb),
        "tou_qing_hits": _tou_qing_hits(ys, dm, natal_pillars, ("大运", db) if db else None),
        "stem_combines": stem_combines,
        "new_assemblies_3layer": new_assemblies_3layer,
        "new_ban_he": new_ban_he,
        "new_san_xing_3layer": new_san_xing_3layer,
        "chong_signals": chong_signals,
        "liu_he_signals": liu_he_signals,
        "liu_hai_signals": liu_hai_signals,
        "liu_po_signals": liu_po_signals,
        "an_he_signals": an_he_signals,
        "tiandi_zihe": detect_tiandi_zihe(ys, yb),
        "xing_signals": xing_signals,
        "suiyun_binglin": suiyun_binglin,
        "tianke_dichong_natal": tianke_dichong_natal,
        "tianke_dichong_dayun": tianke_dichong_dayun,
        "fuyin_natal": fuyin_natal,
        "is_transition_year": is_transition_year,
        "transition_note": transition_note,
        "signal_flags": risk_flags,
    }


def build_dayun_schedule(
    pillars: list[tuple[str, str]],
    gender: str,
    meta: dict[str, Any],
    steps: int,
    ref_year: int,
    birth_year_override: int | None = None,
    start_age_override: float | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    yst, _ = pillars[0]
    mst_s, mbr_s = pillars[1]
    mst, mbr = STEMS.index(mst_s), BRANCHES.index(mbr_s)
    year_is_yang = (STEMS.index(yst) % 2 == 0)
    is_forward = (year_is_yang and gender == "男") or (not year_is_yang and gender == "女")
    step_dir = +1 if is_forward else -1
    direction_label = "顺排（阳男/阴女）" if is_forward else "逆排（阴男/阳女）"

    if meta["input_mode"] == "birth_datetime":
        diff_days = (meta["next_jie_jd_utc"] - meta["jd_utc"]) if is_forward else (meta["jd_utc"] - meta["prev_jie_jd_utc"])
        target_jie = meta["next_jie_name"] if is_forward else meta["prev_jie_name"]
        target_jie_time = meta["next_jie_local"] if is_forward else meta["prev_jie_local"]
        start_years = diff_days / 3.0
        y_int = int(start_years)
        m_float = (diff_days - y_int * 3.0) * 4.0
        m_int = int(m_float)
        d_int = round((m_float - m_int) * 30.0)
        if d_int >= 30:
            d_int -= 30
            m_int += 1
        if m_int >= 12:
            m_int -= 12
            y_int += 1
        civil_dt: datetime = meta["civil_dt"]
        transition_dt = civil_dt + timedelta(days=round(start_years * 365.2422))
        qiyun_info: dict[str, Any] = {
            "direction": direction_label,
            "is_forward": is_forward,
            "target_jie": target_jie,
            "target_jie_time_local": target_jie_time,
            "diff_days_to_jie": round(diff_days, 4),
            "start_age_years": round(start_years, 3),
            "start_age_breakdown": f"{y_int}岁{m_int}个月{d_int}天",
            "first_transition_date": transition_dt.strftime("%Y-%m"),
            "is_approximate": bool(meta.get("date_only")),
        }
        if meta.get("date_only"):
            qiyun_info["uncertainty_note"] = "缺时辰按当日正午粗算，起运岁数误差约 ±4 个月"
        schedule = []
        for k in range(1, steps + 1):
            s, b = STEMS[(mst + step_dir * k) % 10], BRANCHES[(mbr + step_dir * k) % 12]
            t0 = civil_dt + timedelta(days=round((start_years + (k - 1) * 10) * 365.2422))
            t1 = civil_dt + timedelta(days=round((start_years + k * 10) * 365.2422))
            a0 = start_years + (k - 1) * 10
            schedule.append({
                "step": k,
                "ganzhi": s + b,
                "start_age": round(a0, 1),
                "end_age": round(a0 + 10, 1),
                "start_year_month": t0.strftime("%Y-%m"),
                "end_year_month": t1.strftime("%Y-%m"),
                "start_year": t0.year,
                "end_year": t1.year,
                "is_current": t0.year <= ref_year < t1.year,
                "_start_dt": t0,
                "_end_dt": t1,
            })
    else:
        assert birth_year_override is not None and start_age_override is not None
        start_years = start_age_override
        base_year = birth_year_override
        qiyun_info = {
            "direction": direction_label,
            "is_forward": is_forward,
            "start_age_years": round(start_years, 3),
            "start_age_breakdown": f"约 {start_years:.1f} 岁起运（用户提供）",
            "first_transition_date": f"{int(base_year + start_years)}（约）",
            "is_approximate": True,
        }
        schedule = []
        for k in range(1, steps + 1):
            s, b = STEMS[(mst + step_dir * k) % 10], BRANCHES[(mbr + step_dir * k) % 12]
            a0 = start_years + (k - 1) * 10
            sy, ey = int(base_year + a0), int(base_year + a0 + 10)
            schedule.append({
                "step": k,
                "ganzhi": s + b,
                "start_age": round(a0, 1),
                "end_age": round(a0 + 10, 1),
                "start_year_month": f"{sy}",
                "end_year_month": f"{ey}",
                "start_year": sy,
                "end_year": ey,
                "is_current": sy <= ref_year < ey,
                "_start_dt": datetime(sy, 1, 1),
                "_end_dt": datetime(ey, 1, 1),
            })

    return qiyun_info, schedule


def analyze_liuyue_year(
    year: int,
    natal_pillars: list[tuple[str, str]],
    dayun_schedule: list[dict[str, Any]],
    tz: float = 8.0,
) -> dict[str, Any]:
    """Exact solar-term 12-month (寅→丑) Liuyue collision engine across 4 layers (流月→流年→大运→原局)."""
    dm = natal_pillars[2][0]
    yst_idx = (year - 4) % 10
    ys, yb = STEMS[yst_idx], BRANCHES[(year - 4) % 12]
    year_gz = ys + yb
    mst_yin = ((yst_idx % 5) * 2 + 2) % 10

    # 13 solar term boundaries: year 立春(315°) -> ... -> year+1 小寒(285°) -> year+1 立春(315°)
    term_approx = [
        (year, 2, 4), (year, 3, 5), (year, 4, 5), (year, 5, 5),
        (year, 6, 6), (year, 7, 7), (year, 8, 7), (year, 9, 7),
        (year, 10, 8), (year, 11, 7), (year, 12, 7), (year + 1, 1, 6),
        (year + 1, 2, 4),
    ]
    boundaries: list[tuple[str, datetime]] = []
    for idx in range(13):
        jname, jlon, _ = JIE_DEFS[idx % 12]
        ay, am, ad = term_approx[idx]
        est_jd = datetime_to_jd(datetime(ay, am, ad, 0, 0) - timedelta(hours=tz))
        jd_utc = find_solar_term_jd_utc(jlon, est_jd, ay)
        boundaries.append((jname, jd_to_datetime_utc(jd_utc) + timedelta(hours=tz)))

    natal_branches = [b for _, b in natal_pillars]
    months: list[dict[str, Any]] = []
    key_summary: list[str] = []

    for m_idx in range(12):
        ms = STEMS[(mst_yin + m_idx) % 10]
        mb = BRANCHES[(m_idx + 2) % 12]
        mgz = ms + mb
        jname, m_start = boundaries[m_idx]
        _, m_end = boundaries[m_idx + 1]
        m_mid = m_start + (m_end - m_start) / 2

        active_steps: list[dict[str, Any]] = []
        is_transition_month = False
        transition_note = None
        for d in dayun_schedule:
            ds, de = d["_start_dt"], d["_end_dt"]
            if d["step"] > 1 and m_start <= ds < m_end:
                prev_d = dayun_schedule[d["step"] - 2]
                active_steps = [prev_d, d]
                is_transition_month = True
                transition_note = f"本月换运（{ds.strftime('%Y-%m-%d')} 由「{prev_d['ganzhi']}」交入「{d['ganzhi']}」）"
                break
        if not active_steps:
            for d in dayun_schedule:
                if d["_start_dt"] <= m_mid < d["_end_dt"]:
                    active_steps = [d]
                    break
            if not active_steps and dayun_schedule:
                active_steps = [] if m_mid < dayun_schedule[0]["_start_dt"] else [dayun_schedule[-1]]

        primary_dy = active_steps[-1] if active_steps else None
        db = primary_dy["ganzhi"][1] if primary_dy else None

        base_branches = natal_branches + ([db] if db else []) + [yb]
        comb_branches = base_branches + [mb]
        base_hui, base_he = _existing_assemblies(base_branches)
        base_3xing = _active_three_xing(base_branches)
        comb_hui, comb_he = _existing_assemblies(comb_branches)
        comb_3xing = _active_three_xing(comb_branches)

        new_assemblies_4layer = (
            [f"{label}三会{dname}{elem}局" for grp, elem, dname, label in SAN_HUI if elem in (comb_hui - base_hui)]
            + [f"{s}{z}{m}三合{elem}局" for grp, elem, s, z, m in SAN_HE if elem in (comb_he - base_he)]
        )
        new_san_xing_4layer = list(comb_3xing - base_3xing)

        stem_combines, chong_signals, liu_he_signals, liu_hai_signals, liu_po_signals, an_he_signals, xing_signals = [], [], [], [], [], [], []
        tkdc_signals, fuyin_signals = [], []
        has_risk_trigger = False
        has_high_trigger = is_transition_month or bool(new_assemblies_4layer)

        # 1. vs 流年 (月岁)
        if frozenset({ms, ys}) in STEM_COMBINES:
            stem_combines.append(f"{ms}{ys}合{STEM_COMBINES[frozenset({ms, ys})]}（月岁）")
        ctrl_y, _ = stems_mutual_control(ms, ys)
        sig_y = _branch_pair_signals(mb, f"流年({year_gz})", yb, None)
        if "liu_he" in sig_y:
            liu_he_signals.append("月岁：" + sig_y["liu_he"])
        if "liu_chong" in sig_y:
            chong_signals.append("月岁：" + sig_y["liu_chong"])
        if "liu_hai" in sig_y:
            liu_hai_signals.append("月岁：" + sig_y["liu_hai"])
        if "liu_po" in sig_y:
            liu_po_signals.append("月岁：" + sig_y["liu_po"])
            if frozenset({mb, yb}) in BLIND_HEAVY_PO:
                has_risk_trigger = True
        if "an_he" in sig_y:
            an_he_signals.append("月岁：" + sig_y["an_he"])
        if "xing" in sig_y:
            xing_signals.append("月岁：" + sig_y["xing"])
        if ctrl_y and frozenset({mb, yb}) in LIU_CHONG:
            tkdc_signals.append(f"月岁天克地冲（{mgz} vs {year_gz}）")
            has_risk_trigger = True
        if ms == ys and mb == yb:
            fuyin_signals.append(f"月岁伏吟（{mgz}）")
            has_high_trigger = True

        # 2. vs 当月大运 (月运)
        for dy in active_steps:
            ds_s, db_b = dy["ganzhi"][0], dy["ganzhi"][1]
            if frozenset({ms, ds_s}) in STEM_COMBINES:
                stem_combines.append(f"{ms}{ds_s}合{STEM_COMBINES[frozenset({ms, ds_s})]}（与大运{dy['ganzhi']}）")
                has_high_trigger = True
            ctrl_d, _ = stems_mutual_control(ms, ds_s)
            sig_d = _branch_pair_signals(mb, f"大运({dy['ganzhi']})", db_b, None)
            if "liu_he" in sig_d:
                liu_he_signals.append("月运：" + sig_d["liu_he"])
                has_high_trigger = True
            if "liu_chong" in sig_d:
                chong_signals.append("月运：" + sig_d["liu_chong"])
                has_high_trigger = True
            if "liu_hai" in sig_d:
                liu_hai_signals.append("月运：" + sig_d["liu_hai"])
                has_risk_trigger = True
            if "liu_po" in sig_d:
                liu_po_signals.append("月运：" + sig_d["liu_po"])
                if frozenset({mb, db_b}) in BLIND_HEAVY_PO:
                    has_risk_trigger = True
            if "an_he" in sig_d:
                an_he_signals.append("月运：" + sig_d["an_he"])
            if "xing" in sig_d:
                xing_signals.append("月运：" + sig_d["xing"])
            if ctrl_d and frozenset({mb, db_b}) in LIU_CHONG:
                tkdc_signals.append(f"月运天克地冲（{mgz} vs {dy['ganzhi']}）")
                has_risk_trigger = True
            if ms == ds_s and mb == db_b:
                fuyin_signals.append(f"月运并临（{mgz}）")
                has_high_trigger = True

        # 3. vs 原局
        for i, (ns, nb) in enumerate(natal_pillars):
            plabel = f"原局{PILLAR_NAMES[i]}柱({ns}{nb})"
            if frozenset({ms, ns}) in STEM_COMBINES:
                stem_combines.append(f"{ms}{ns}合{STEM_COMBINES[frozenset({ms, ns})]}（与{PILLAR_NAMES[i]}干）")
                if i in (1, 2):
                    has_high_trigger = True
            ctrl_n, _ = stems_mutual_control(ms, ns)
            sig_n = _branch_pair_signals(mb, plabel, nb, i)
            if "liu_he" in sig_n:
                liu_he_signals.append(sig_n["liu_he"])
                if i in (1, 2):
                    has_high_trigger = True
            if "liu_chong" in sig_n:
                chong_signals.append(sig_n["liu_chong"])
                if i in (1, 2):
                    has_risk_trigger = True
            if "liu_hai" in sig_n:
                liu_hai_signals.append(sig_n["liu_hai"])
                if i in (1, 2):
                    has_risk_trigger = True
            if "liu_po" in sig_n:
                liu_po_signals.append(sig_n["liu_po"])
                if frozenset({mb, nb}) in BLIND_HEAVY_PO:
                    has_risk_trigger = True
            if "an_he" in sig_n:
                an_he_signals.append(sig_n["an_he"])
            if "xing" in sig_n:
                xing_signals.append(sig_n["xing"])
            if ctrl_n and frozenset({mb, nb}) in LIU_CHONG:
                tkdc_signals.append(f"流月天克地冲{plabel}")
                has_risk_trigger = True
            if ms == ns and mb == nb:
                fuyin_signals.append(f"流月伏吟{plabel}")
                has_high_trigger = True

        extras: list[tuple[str, str]] = [("流年", yb)]
        if db:
            extras.append(("大运", db))
        tq_hits = _tou_qing_hits(ms, dm, natal_pillars, extras)
        if any(h.get("is_month_branch") for h in tq_hits):
            has_high_trigger = True
        if new_san_xing_4layer:
            has_risk_trigger = True

        intensity = "冲穿风控月" if has_risk_trigger else ("高能引动月" if has_high_trigger else "平缓蓄力月")
        if intensity != "平缓蓄力月":
            top_reasons = (tkdc_signals + fuyin_signals + new_san_xing_4layer + ([transition_note] if transition_note else []) + new_assemblies_4layer + chong_signals + liu_hai_signals + liu_po_signals + liu_he_signals)[:2]
            key_summary.append(f"{mgz}月（{m_start.strftime('%m-%d')}起·{intensity}）：{'；'.join(top_reasons)}")

        months.append({
            "month_index": m_idx + 1,
            "ganzhi": mgz,
            "jie_name": jname,
            "start_date": m_start.strftime("%Y-%m-%d"),
            "end_date": (m_end - timedelta(days=1)).strftime("%Y-%m-%d"),
            "start_time_local": m_start.strftime("%Y-%m-%d %H:%M"),
            "active_dayun": [d["ganzhi"] for d in active_steps] if active_steps else ["未起运（童限）"],
            "is_transition_month": is_transition_month,
            "transition_note": transition_note,
            "stem_ten_god": ten_god(dm, ms),
            "branch_main_ten_god": ten_god(dm, HIDDEN_STEMS[mb][0][0]),
            "branch_earth_type": "湿土" if mb in WET_EARTH else ("燥土" if mb in DRY_EARTH else None),
            "gaitou_jiejiao": gaitou_jiejiao_label(ms, mb),
            "tiandi_zihe": detect_tiandi_zihe(ms, mb),
            "tou_qing_hits": tq_hits,
            "stem_combines": stem_combines,
            "new_assemblies_4layer": new_assemblies_4layer,
            "new_san_xing_4layer": new_san_xing_4layer,
            "chong_signals": chong_signals,
            "liu_he_signals": liu_he_signals,
            "liu_hai_signals": liu_hai_signals,
            "liu_po_signals": liu_po_signals,
            "an_he_signals": an_he_signals,
            "xing_signals": xing_signals,
            "tkdc_signals": tkdc_signals,
            "fuyin_signals": fuyin_signals,
            "intensity_tag": intensity,
        })

    return {
        "year": year,
        "year_ganzhi": year_gz,
        "key_months_summary": key_summary,
        "months": months,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-dependency Ziping BaZi DaYun, Liunian & Liuyue engine (JSON output).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--birth", help='Gregorian local civil date/datetime, e.g. "1992-05-15 10:30" or "1992-05-15"')
    group.add_argument("--lunar", help='Chinese lunar date/datetime (1900–2100), e.g. "1992-04-13 10:30" or "2020-闰04-01 12:00"')
    group.add_argument("--pillars", help='Four/three pillars string, e.g. "甲申 壬申 乙巳 戊寅"')
    parser.add_argument("--leap-month", action="store_true", help="Mark --lunar month as leap month (闰月)")
    parser.add_argument("--no-hour", action="store_true", help="Force 3-pillar mode ignoring birth hour")
    parser.add_argument("--gender", choices=["男", "女"], required=True, help="Gender (required for DaYun direction)")
    parser.add_argument("--tz", type=float, default=None, help="UTC offset hours (default 8.0)")
    parser.add_argument("--city", default=None, help="Birth city name for longitude & climate hint")
    parser.add_argument("--lon", type=float, default=None, help="Birth longitude East+ (overrides city)")
    parser.add_argument("--late-zi-same-day", action="store_true", help="Keep same Day Pillar for 23:00–24:00")
    parser.add_argument("--dst", choices=["auto", "on", "off"], default="auto", help="PRC 1986–1991 DST adjustment mode (default: auto)")
    parser.add_argument("--birth-year", type=int, default=None, help="Mode B required: birth Gregorian year")
    parser.add_argument("--start-age", type=float, default=None, help="Mode B required: DaYun start age in years")
    parser.add_argument("--days-after-jie", type=float, default=None, help="Mode B optional: days after month solar term")
    parser.add_argument("--years", default=None, help='Liunian years: e.g. "2022-2031" or "2024,2026,2029"')
    parser.add_argument("--months-for", default=None, help='Optional 12-month Liuyue years: e.g. "2029" or "2028,2029"')
    parser.add_argument("--ref-year", type=int, default=datetime.now().year, help="Reference year for current DaYun")
    parser.add_argument("--steps", type=int, default=9, help="Number of DaYun steps (default 9)")
    args = parser.parse_args()

    alerts: list[dict[str, str]] = []
    tz_eff = args.tz if args.tz is not None else 8.0
    if args.birth or args.lunar:
        lunar_meta = None
        birth_eff = args.birth
        if args.lunar:
            birth_eff, lunar_meta = parse_lunar_input(args.lunar, is_leap=args.leap_month)
        pillars, meta, alerts = compute_pillars_from_birth(
            birth_eff, args.tz, args.city, args.lon, args.late_zi_same_day, args.dst, args.no_hour, lunar_meta
        )
        tz_eff = float(meta["timezone"].replace("UTC", ""))
    else:
        if args.birth_year is None or args.start_age is None:
            parser.error("Mode B (--pillars) requires both --birth-year and --start-age.")
        pillars = parse_pillars_str(args.pillars, allow_three_pillars=True)
        city_name, city_lon, _, climate_hint = resolve_city(args.city)
        cmd = resolve_commander(pillars[1][1], args.days_after_jie, include_schedule=False) if args.days_after_jie is not None else None
        if len(pillars) == 3:
            alerts.append({
                "code": "MISSING_HOUR_APPROX_LUCK_ALERT",
                "level": "warning",
                "message": "仅输入三柱干支，起运岁数为用户估算值，严禁脑补时柱。",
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

    qiyun_info, raw_schedule = build_dayun_schedule(pillars, args.gender, meta, args.steps, args.ref_year, args.birth_year, args.start_age)
    dayun_analysis = [
        {k: v for k, v in analyze_dayun_step(st, pillars).items() if not k.startswith("_")}
        for st in raw_schedule
    ]
    liunian_analysis = [analyze_liunian_year(y, pillars, raw_schedule) for y in parse_years_arg(args.years, args.ref_year)]

    for ln in liunian_analysis:
        if ln["is_transition_year"] and ln["transition_note"]:
            alerts.append({"code": "HUANYUN_TRANSITION_YEAR", "level": "info", "message": f"{ln['year']}（{ln['ganzhi']}）：{ln['transition_note']}"})

    clean_meta = {k: v for k, v in meta.items() if k not in {"civil_dt", "jd_utc", "prev_jie_jd_utc", "next_jie_jd_utc"}}
    payload: dict[str, Any] = {
        "meta": clean_meta,
        "gender": args.gender,
        "ref_year": args.ref_year,
        "natal_summary": build_natal_summary(pillars, meta),
        "qiyun": qiyun_info,
        "dayun_schedule": dayun_analysis,
        "liunian_analysis": liunian_analysis,
        "alerts": alerts,
    }
    if args.months_for:
        m_years = parse_years_arg(args.months_for, args.ref_year)
        payload["liuyue_analysis"] = [analyze_liuyue_year(y, pillars, raw_schedule, tz=tz_eff) for y in m_years]

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
