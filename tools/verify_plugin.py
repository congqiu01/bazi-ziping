#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automated integrity, terminology, compilation, and regression test suite
for the `bazi-ziping` dual-edition Antigravity plugins:
  - `bazi-ziping-pro`  (bazi-natal-pro / bazi-luck-pro / bazi-synastry-pro)
  - `bazi-ziping-life` (bazi-natal-life / bazi-luck-life / bazi-synastry-life)

Uses exclusively classical and fictional test charts. Never writes `__pycache__`
or `.pyc` files into the target plugin tree.
"""

from __future__ import annotations

import argparse
import json
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ALLOWED_MANIFEST_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}

ALLOWED_LOGO_EXTS = {".png", ".svg", ".jpg", ".jpeg", ".webp"}

CLASSIC_COMPOUND_FILTERS = (
    "喜用神",
    "“用神”",
    "用神变化",
    "用神成败",
    "用神纯杂",
    "用神格局",
    "用神因成",
    "用神配气候",
    "论用神",
    "宫分用神",
    "用神（格神）",
    "“用神”（实指喜用真药）",
    "裸用“用神”",
)

EDITION_SKILL_MAP: dict[str, dict[str, str]] = {
    "bazi-ziping-pro": {
        "natal": "bazi-natal-pro",
        "luck": "bazi-luck-pro",
        "synastry": "bazi-synastry-pro",
    },
    "bazi-ziping-life": {
        "natal": "bazi-natal-life",
        "luck": "bazi-luck-life",
        "synastry": "bazi-synastry-life",
    },
}


def run_json_script(script_path: Path, args: list[str]) -> dict[str, Any]:
    cmd = [sys.executable, "-B", str(script_path)] + args
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise AssertionError(
            f"Command failed ({proc.returncode}): {cmd}\nSTDERR:\n{proc.stderr}\nSTDOUT:\n{proc.stdout}"
        )
    return json.loads(proc.stdout)


def compile_check(script_path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        cfile = os.path.join(tmpdir, f"{script_path.stem}.pyc")
        py_compile.compile(str(script_path), cfile=cfile, doraise=True)


def check_manifest(root: Path) -> tuple[dict[str, Any], dict[str, str]]:
    print("=== [1/7] MANIFEST VALIDATION ===")
    manifest_path = root / "plugin.json"
    assert manifest_path.is_file(), f"Missing plugin.json: {manifest_path}"

    raw_bytes = manifest_path.read_bytes()
    assert not raw_bytes.startswith(b"\xef\xbb\xbf"), "plugin.json must be UTF-8 without BOM"
    data = json.loads(raw_bytes.decode("utf-8"))
    assert isinstance(data, dict), "plugin.json root must be a JSON object"

    unknown_keys = set(data.keys()) - ALLOWED_MANIFEST_KEYS
    assert not unknown_keys, f"Disallowed top-level keys in plugin.json: {sorted(unknown_keys)}"

    name = data.get("name")
    assert name in EDITION_SKILL_MAP, f"Unexpected plugin name {name!r}; expected one of {sorted(EDITION_SKILL_MAP)}"

    version = data.get("version", "")
    assert isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", version), (
        f"Invalid semver version: {version!r}"
    )

    desc = data.get("description", "")
    assert isinstance(desc, str) and desc.strip(), "description must be a non-empty string"

    if "disabled" in data:
        assert isinstance(data["disabled"], bool), f"disabled must be boolean, got {data['disabled']!r}"

    logo = data.get("logo")
    assert isinstance(logo, str) and logo.strip(), "logo must be a non-empty relative path"
    assert not os.path.isabs(logo) and "://" not in logo, f"logo must be relative path, got {logo!r}"
    logo_path = (root / logo).resolve()
    assert logo_path.is_file(), f"logo file not found: {logo_path}"
    assert logo_path.suffix.lower() in ALLOWED_LOGO_EXTS, f"Unsupported logo extension: {logo_path.suffix}"

    prompts = data.get("suggestedPrompts")
    assert isinstance(prompts, list) and 1 <= len(prompts) <= 3, (
        f"suggestedPrompts must be a list of 1-3 items, got {prompts!r}"
    )
    for i, item in enumerate(prompts):
        assert isinstance(item, str) and item.strip(), f"suggestedPrompts[{i}] must be non-empty string"

    print(f"OK: name={name} version={version} disabled={data.get('disabled', False)} logo={logo} prompts={len(prompts)}")
    return data, EDITION_SKILL_MAP[name]


def parse_frontmatter(md_text: str) -> dict[str, str]:
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", md_text, flags=re.DOTALL)
    assert match, "SKILL.md missing valid YAML frontmatter block"
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, val = line.split(":", 1)
            fields[key.strip()] = val.strip().strip('"').strip("'")
    return fields


def check_skills_and_links(root: Path, skill_map: dict[str, str]) -> list[Path]:
    print("\n=== [2/7] SKILLS, FRONTMATTER, LINKS, CORE & BYTECODE AUDIT ===")
    skills_dir = root / "skills"
    assert skills_dir.is_dir(), f"Missing skills directory: {skills_dir}"

    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    found_names = {p.name for p in skill_dirs}
    for req in skill_map.values():
        assert req in found_names, f"Missing required skill directory: {req} (found: {sorted(found_names)})"

    for pat in ("__pycache__", "*.pyc", "*.pyo"):
        hits = list(skills_dir.rglob(pat))
        assert not hits, f"Found forbidden bytecode artifact inside skills/: {hits[0]}"

    link_pattern = re.compile(r"\((\./[^)#]+)(?:#[^)]*)?\)")
    md_files_all: list[Path] = []

    for sdir in skill_dirs:
        skill_md = sdir / "SKILL.md"
        assert skill_md.is_file(), f"Missing SKILL.md in {sdir}"
        fm = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        assert fm.get("name") == sdir.name, f"Frontmatter name {fm.get('name')!r} != {sdir.name!r}"
        assert fm.get("description", "").strip(), f"Empty description in {skill_md}"

        core_py = sdir / "scripts" / "bazi_core.py"
        assert core_py.is_file(), f"Missing shared engine bazi_core.py in {sdir / 'scripts'}"
        compile_check(core_py)

        checked_links = 0
        skill_mds = sorted(sdir.rglob("*.md"))
        md_files_all.extend(skill_mds)
        for md_file in skill_mds:
            text = md_file.read_text(encoding="utf-8")
            for rel_target in link_pattern.findall(text):
                target = (md_file.parent / rel_target).resolve()
                assert target.exists(), f"Broken relative link in {md_file}: {rel_target} -> {target}"
                checked_links += 1

        print(f"OK: skill={sdir.name} md_files={len(skill_mds)} links_verified={checked_links} core_ok=True")

    print("OK: zero __pycache__ / .pyc / .pyo files under skills/")
    return md_files_all


def check_terminology_hygiene(root: Path, md_files: list[Path]) -> None:
    print("\n=== [3/7] TERMINOLOGY HYGIENE AUDIT (bare 用神 check) ===")
    total_notes = 0
    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8")
        hits: list[tuple[int, str]] = []
        for idx, line in enumerate(text.splitlines(), 1):
            if "用神" not in line:
                continue
            cleaned = line
            for token in CLASSIC_COMPOUND_FILTERS:
                cleaned = cleaned.replace(token, "")
            if "用神" in cleaned:
                hits.append((idx, line.strip()[:120]))
        if hits:
            print(f"NOTE [{md_file.relative_to(root)}]: {len(hits)} line(s) mentioning 用神 (review classic context):")
            for ln, snippet in hits:
                print(f"  L{ln}: {snippet}")
            total_notes += len(hits)
    print(f"OK: terminology scan complete ({total_notes} informational note(s))")


def check_bazi_chart(root: Path, natal_skill: str) -> None:
    print("\n=== [4/7] bazi_chart.py REGRESSION SUITE ===")
    script = root / "skills" / natal_skill / "scripts" / "bazi_chart.py"
    assert script.is_file(), f"Missing script: {script}"
    compile_check(script)

    r1 = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "北京", "--gender", "男"])
    assert r1["four_pillars_str"] == "己卯 丙子 戊午 戊午", r1["four_pillars_str"]
    assert r1["meta"]["commander"]["commander_stem"] == "癸"

    r2_bj = run_json_script(script, ["--birth", "1949-10-01 15:00", "--city", "北京"])
    r2_120 = run_json_script(script, ["--birth", "1949-10-01 15:00", "--lon", "120"])
    assert r2_bj["four_pillars_str"] == "己丑 癸酉 甲子 辛未"
    assert "HOUR_BOUNDARY_ALERT" in [a["code"] for a in r2_bj["alerts"]]
    assert r2_120["four_pillars_str"] == "己丑 癸酉 甲子 壬申"

    r3a = run_json_script(script, ["--birth", "2024-02-04 16:00", "--city", "北京"])
    r3b = run_json_script(script, ["--birth", "2024-02-04 17:00", "--city", "北京"])
    assert r3a["four_pillars_str"].startswith("癸卯 乙丑")
    assert r3b["four_pillars_str"].startswith("甲辰 丙寅")
    assert r3b["meta"]["commander"]["commander_stem"] == "戊"
    assert "JIEQI_BOUNDARY_ALERT" in [a["code"] for a in r3a["alerts"]]
    assert "JIEQI_BOUNDARY_ALERT" in [a["code"] for a in r3b["alerts"]]

    lichun_dt = datetime.strptime(r3a["meta"]["lichun_local"], "%Y-%m-%d %H:%M:%S")
    err_min = abs((lichun_dt - datetime(2024, 2, 4, 16, 27, 8)).total_seconds()) / 60.0
    assert err_min <= 2.0, f"2024 Lichun error too large: {err_min:.2f} min"

    r4 = run_json_script(script, ["--birth", "2024-05-05 23:30", "--city", "上海"])
    assert "LATE_ZI_ALERT" in [a["code"] for a in r4["alerts"]]

    r5 = run_json_script(script, ["--birth", "1992-05-15 10:30", "--city", "乌鲁木齐", "--gender", "男"])
    assert r5["four_pillars_str"] == "壬申 乙巳 辛卯 壬辰", r5["four_pillars_str"]
    assert r5["meta"]["commander"]["commander_stem"] == "庚"

    b1 = run_json_script(script, ["--pillars", "甲申 壬申 乙巳 戊寅"])
    assert [x["type"] for x in b1["interactions"]["branch_xing"]] == ["寅巳申三刑（恃势之刑）"]

    b2 = run_json_script(script, ["--pillars", "辛卯 丁酉 庚午 丙子"])
    assert b2["pattern_candidates"]["is_yangren"] is True

    b4 = run_json_script(script, ["--pillars", "乙酉 乙酉 乙酉 甲申"])
    assert b4["day_master_roots"] == []
    assert b4["special_pattern_flags"]["potential_cong"] is True
    assert "CONG_BOUNDARY_ALERT" in [a["code"] for a in b4["alerts"]]

    b5 = run_json_script(script, ["--pillars", "癸亥 壬寅 乙卯 戊寅"])
    assert b5["pattern_candidates"]["is_yangren"] is False
    assert b5["pattern_candidates"]["is_yuejie"] is True

    # P0/P1: province-prefix stripping + prefecture-level city lookup (fictional chart) + tiandi_zihe
    p1 = run_json_script(script, ["--birth", "2001-08-12 12:40", "--city", "陕西汉中", "--gender", "女"])
    assert p1["meta"]["city"] == "汉中", p1["meta"]
    assert p1["meta"]["longitude"] == 107.03, p1["meta"]
    assert p1["has_hour_pillar"] is True
    p1_zh = run_json_script(script, ["--pillars", "戊子 辛酉 丙寅 甲午"])
    p1_zihe = {x["ganzhi"] for x in p1_zh["interactions"]["tiandi_zihe"]}
    assert {"戊子", "甲午"}.issubset(p1_zihe), p1_zh["interactions"]["tiandi_zihe"]

    # P1: municipality & province anti-collision checks
    c_bj = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "北京市朝阳区"])
    assert c_bj["meta"]["city"] == "北京" and c_bj["meta"]["longitude"] == 116.40, c_bj["meta"]
    c_cc = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "吉林省长春市"])
    assert c_cc["meta"]["city"] == "长春" and c_cc["meta"]["longitude"] == 125.32, c_cc["meta"]
    c_jl = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "吉林市"])
    assert c_jl["meta"]["city"] == "吉林" and c_jl["meta"]["longitude"] == 126.55, c_jl["meta"]
    c_qh = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "青海省海南藏族自治州"])
    assert c_qh["meta"]["city"] == "海南州" and c_qh["meta"]["longitude"] == 100.62, c_qh["meta"]
    c_hn = run_json_script(script, ["--birth", "2000-01-01 12:00", "--city", "海南省海口市"])
    assert c_hn["meta"]["city"] == "海口" and c_hn["meta"]["longitude"] == 110.20, c_hn["meta"]

    # P0: tiandi_zihe + branch_anhe + CONG_BOUNDARY_ALERT false-positive fix (pure pillars)
    p0_case = run_json_script(script, ["--pillars", "丁亥 丙午 乙亥 丁亥", "--gender", "男"])
    assert p0_case["four_pillars_str"] == "丁亥 丙午 乙亥 丁亥", p0_case["four_pillars_str"]
    p0_zihe_pillars = [x["pillar"] for x in p0_case["interactions"]["tiandi_zihe"] if x["ganzhi"] == "丁亥"]
    assert p0_zihe_pillars == ["年", "时"], p0_case["interactions"]["tiandi_zihe"]
    assert any("午亥" in x["detail"] for x in p0_case["interactions"]["branch_anhe"]), p0_case["interactions"]["branch_anhe"]
    assert p0_case["special_pattern_flags"]["potential_cong"] is False, p0_case["special_pattern_flags"]
    assert "CONG_BOUNDARY_ALERT" not in [a["code"] for a in p0_case["alerts"]], p0_case["alerts"]

    # Control: when 巳 clashes 亥 breaking the hidden resource roots, cong boundary MUST still fire
    p0_ctrl = run_json_script(script, ["--pillars", "丁亥 丙午 乙巳 丁亥"])
    assert p0_ctrl["special_pattern_flags"]["potential_cong"] is True, p0_ctrl["special_pattern_flags"]
    assert "CONG_BOUNDARY_ALERT" in [a["code"] for a in p0_ctrl["alerts"]], p0_ctrl["alerts"]

    # P1: PRC 1986-1991 historical DST detection & non-PRC exemption
    dst_auto = run_json_script(script, ["--birth", "1988-07-15 11:30", "--city", "北京"])
    assert dst_auto["meta"]["dst_applied"] is True, dst_auto["meta"]
    assert "CHINA_DST_ALERT" in [a["code"] for a in dst_auto["alerts"]], dst_auto["alerts"]
    assert dst_auto["meta"]["true_solar_time"].split()[1].startswith("10:"), dst_auto["meta"]
    assert dst_auto["four_pillars_str"].endswith("巳"), dst_auto["four_pillars_str"]

    dst_off = run_json_script(script, ["--birth", "1988-07-15 11:30", "--city", "北京", "--dst", "off"])
    assert dst_off["meta"]["dst_applied"] is False, dst_off["meta"]
    assert dst_off["meta"]["true_solar_time"].split()[1].startswith("11:"), dst_off["meta"]
    assert dst_off["four_pillars_str"].endswith("午"), dst_off["four_pillars_str"]

    dst_hk = run_json_script(script, ["--birth", "1988-07-15 11:30", "--city", "香港"])
    assert dst_hk["meta"]["dst_applied"] is False, dst_hk["meta"]
    assert "CHINA_DST_ALERT" not in [a["code"] for a in dst_hk["alerts"]], dst_hk["alerts"]

    # P2: 3-pillar mode (date-only, --no-hour, 6-char --pillars, solar-term day uncertainty)
    tp_date = run_json_script(script, ["--birth", "1992-05-15", "--city", "北京"])
    assert tp_date["has_hour_pillar"] is False and len(tp_date["pillars"]) == 3
    assert "MISSING_HOUR_ALERT" in [a["code"] for a in tp_date["alerts"]]
    assert tp_date["special_pattern_flags"]["potential_cong"] is False
    assert tp_date["special_pattern_flags"].get("three_pillar_caveat")

    tp_flag = run_json_script(script, ["--birth", "1992-05-15 10:30", "--city", "北京", "--no-hour"])
    assert tp_flag["has_hour_pillar"] is False and tp_flag["four_pillars_str"] == tp_date["four_pillars_str"]

    tp_6 = run_json_script(script, ["--pillars", "乙酉 乙酉 乙酉"])
    assert tp_6["has_hour_pillar"] is False and tp_6["special_pattern_flags"]["potential_cong"] is False
    assert "CONG_BOUNDARY_ALERT" not in [a["code"] for a in tp_6["alerts"]]

    tp_jq = run_json_script(script, ["--birth", "2024-02-04", "--city", "北京"])
    assert "JIEQI_DAY_UNCERTAIN_ALERT" in [a["code"] for a in tp_jq["alerts"]]
    assert tp_jq["meta"]["jieqi_day_candidates"]["before"] == "癸卯 乙丑"
    assert tp_jq["meta"]["jieqi_day_candidates"]["after"] == "甲辰 丙寅"

    # P2: Astronomical lunar -> solar (incl. leap month & PRC DST combo)
    ln_c = run_json_script(script, ["--lunar", "1992-04-13 10:30", "--city", "乌鲁木齐", "--gender", "男"])
    assert ln_c["four_pillars_str"] == r5["four_pillars_str"], (ln_c["four_pillars_str"], r5["four_pillars_str"])
    assert ln_c["meta"]["lunar_input"]["converted_solar"] == "1992-05-15 10:30"

    ln_leap = run_json_script(script, ["--lunar", "2020-04-01 12:00", "--leap-month", "--city", "北京"])
    assert ln_leap["meta"]["lunar_input"]["converted_solar"] == "2020-05-23 12:00"
    ln_leap_inline = run_json_script(script, ["--lunar", "2020-闰04-01 12:00", "--city", "北京"])
    assert ln_leap_inline["four_pillars_str"] == ln_leap["four_pillars_str"]

    ln_dst = run_json_script(script, ["--lunar", "1988-06-02 11:30", "--city", "北京"])
    assert ln_dst["meta"]["lunar_input"]["converted_solar"] == "1988-07-15 11:30"
    assert ln_dst["meta"]["dst_applied"] is True and "CHINA_DST_ALERT" in [a["code"] for a in ln_dst["alerts"]]

    print(f"OK: bazi_chart.py passed Mode A/B + TST west-city parity + P0/P1/P2 (2024 立春误差 {err_min:.2f} 分钟)")


def check_bazi_luck(root: Path, luck_skill: str) -> None:
    print("\n=== [5/7] bazi_luck.py REGRESSION SUITE ===")
    script = root / "skills" / luck_skill / "scripts" / "bazi_luck.py"
    assert script.is_file(), f"Missing script: {script}"
    compile_check(script)

    # Fictional chart: 1992-05-15 10:30 北京 男 (壬申 乙巳 辛卯 癸巳, 阳男顺排)
    u = run_json_script(
        script,
        [
            "--birth", "1992-05-15 10:30",
            "--city", "北京",
            "--gender", "男",
            "--years", "2017,2022,2028-2035",
            "--ref-year", "2026",
        ],
    )
    assert u["natal_summary"]["four_pillars_str"] == "壬申 乙巳 辛卯 癸巳"
    assert u["qiyun"]["is_forward"] is True
    assert 7.05 <= u["qiyun"]["start_age_years"] <= 7.20

    d1, _, d3, d4, d5 = u["dayun_schedule"][:5]
    assert d1["ganzhi"] == "丙午" and "同气" in d1["gaitou_jiejiao"]
    assert d3["ganzhi"] == "戊申" and d3["is_current"] is True and "干生支" in d3["gaitou_jiejiao"]
    assert d4["ganzhi"] == "己酉" and d4["start_year"] == 2029
    assert d5["ganzhi"] == "庚戌" and "支生干" in d5["gaitou_jiejiao"]

    ln_map = {x["year"]: x for x in u["liunian_analysis"]}
    assert "三刑全聚" in ln_map[2022]["signal_flags"]
    assert any("岁运天克地冲" in s for s in ln_map[2022]["tianke_dichong_dayun"])
    assert ln_map[2028]["suiyun_binglin"] is True
    assert ln_map[2029]["suiyun_binglin"] is True and ln_map[2029]["is_transition_year"] is True
    assert any("巳酉丑" in s for s in ln_map[2033]["new_assemblies_3layer"])
    assert any("岁运天克地冲" in s for s in ln_map[2035]["tianke_dichong_dayun"])
    assert any(a["code"] == "HUANYUN_TRANSITION_YEAR" for a in u["alerts"])

    # Polarity direction checks: 阳女逆 / 阴男逆 / 阴女顺
    t_yf = run_json_script(script, ["--birth", "1992-05-15 10:30", "--city", "北京", "--gender", "女", "--ref-year", "2026"])
    assert t_yf["qiyun"]["is_forward"] is False
    assert t_yf["dayun_schedule"][0]["ganzhi"] == "甲辰"
    assert t_yf["dayun_schedule"][1]["ganzhi"] == "癸卯"

    t_ym = run_json_script(script, ["--birth", "1993-05-15 10:30", "--city", "北京", "--gender", "男", "--ref-year", "2026"])
    assert t_ym["qiyun"]["is_forward"] is False

    t_yf2 = run_json_script(script, ["--birth", "1993-05-15 10:30", "--city", "北京", "--gender", "女", "--ref-year", "2026"])
    assert t_yf2["qiyun"]["is_forward"] is True

    # Mode B classical chart: 薛相公命 甲申 壬申 乙巳 戊寅
    mb = run_json_script(
        script,
        [
            "--pillars", "甲申 壬申 乙巳 戊寅",
            "--gender", "男",
            "--birth-year", "1992",
            "--start-age", "4.2",
            "--years", "2022,2026,2028",
            "--ref-year", "2026",
        ],
    )
    assert mb["natal_summary"]["four_pillars_str"] == "甲申 壬申 乙巳 戊寅"
    assert mb["qiyun"]["is_forward"] is True
    assert len(mb["dayun_schedule"]) == 9

    # P0: DaYun & Liunian liu_he / liu_hai / liu_po / an_he / tiandi_zihe (fictional Mode B birth-year 1947)
    l_p0 = run_json_script(
        script,
        [
            "--pillars", "丁亥 丙午 乙亥 丁亥",
            "--gender", "男",
            "--birth-year", "1947",
            "--start-age", "1.5",
            "--years", "1966-1970",
            "--ref-year", "1966",
        ],
    )
    dy3 = l_p0["dayun_schedule"][2]
    assert dy3["ganzhi"] == "癸卯" and any("卯午破" in s for s in dy3["liu_po"]), dy3
    ln_p0 = {x["year"]: x for x in l_p0["liunian_analysis"]}
    assert any("午亥暗合" in s for s in ln_p0[1966]["an_he_signals"]), ln_p0[1966]
    assert any("未午合" in s for s in ln_p0[1967]["liu_he_signals"]), ln_p0[1967]
    assert any("申亥穿害" in s for s in ln_p0[1968]["liu_hai_signals"]), ln_p0[1968]
    assert any("戌卯合" in s for s in ln_p0[1970]["liu_he_signals"]), ln_p0[1970]
    assert ln_p0[1967]["tiandi_zihe"] is None

    # P2: 12-month solar-term Liuyue engine + DaYun transition month split (fictional 1992 chart)
    l_ly = run_json_script(
        script,
        [
            "--birth", "1992-05-15 10:30",
            "--city", "北京",
            "--gender", "男",
            "--years", "2028-2030",
            "--months-for", "2029",
            "--ref-year", "2026",
        ],
    )
    assert "liuyue_analysis" in l_ly and len(l_ly["liuyue_analysis"]) == 1
    ly29 = l_ly["liuyue_analysis"][0]
    assert ly29["year"] == 2029 and ly29["year_ganzhi"] == "己酉" and len(ly29["months"]) == 12
    assert any(m["is_transition_month"] for m in ly29["months"]), ly29["months"]
    assert ly29["key_months_summary"], ly29
    assert all(m["intensity_tag"] in ("冲穿风控月", "高能引动月", "平缓蓄力月") for m in ly29["months"])

    # P2: Lunar DaYun parity & 3-pillar approximate DaYun
    l_lun = run_json_script(
        script,
        ["--lunar", "1992-04-13 10:30", "--city", "北京", "--gender", "男", "--ref-year", "2026"],
    )
    assert l_lun["natal_summary"]["four_pillars_str"] == u["natal_summary"]["four_pillars_str"]
    assert l_lun["qiyun"]["start_age_years"] == u["qiyun"]["start_age_years"]

    l_3p = run_json_script(
        script,
        ["--birth", "1992-05-15", "--city", "北京", "--gender", "男", "--ref-year", "2026"],
    )
    assert l_3p["natal_summary"]["has_hour_pillar"] is False
    assert l_3p["qiyun"]["is_approximate"] is True
    assert "MISSING_HOUR_APPROX_LUCK_ALERT" in [a["code"] for a in l_3p["alerts"]]

    # P1: DST parity in bazi_luck.py
    l_dst_auto = run_json_script(script, ["--birth", "1988-07-15 11:30", "--city", "北京", "--gender", "男", "--ref-year", "2026"])
    l_dst_off = run_json_script(script, ["--birth", "1988-07-15 11:30", "--city", "北京", "--gender", "男", "--dst", "off", "--ref-year", "2026"])
    assert l_dst_auto["meta"]["dst_applied"] is True and l_dst_off["meta"]["dst_applied"] is False
    assert "CHINA_DST_ALERT" in [a["code"] for a in l_dst_auto["alerts"]]
    assert l_dst_auto["natal_summary"]["four_pillars_str"].endswith("巳")
    assert l_dst_off["natal_summary"]["four_pillars_str"].endswith("午")

    print("OK: bazi_luck.py passed fictional chart, 4 directions, collisions, P0/P1/P2 (incl. 12-month liuyue), and Mode B")


def check_bazi_synastry(root: Path, synastry_skill: str) -> None:
    print("\n=== [6/7] bazi_synastry.py REGRESSION SUITE ===")
    script = root / "skills" / synastry_skill / "scripts" / "bazi_synastry.py"
    assert script.is_file(), f"Missing script: {script}"
    compile_check(script)

    t1 = run_json_script(
        script,
        [
            "--mode", "marriage",
            "--birth-a", "1995-06-15 10:00", "--city-a", "北京", "--gender-a", "男",
            "--birth-b", "1997-03-20 14:30", "--city-b", "上海", "--gender-b", "女",
            "--ref-year", "2026",
        ],
    )
    assert t1["person_a"]["has_hour_pillar"] is True
    assert t1["person_b"]["has_hour_pillar"] is True
    assert t1["dayun_synchronicity"]["available"] is True
    assert t1["cross_interactions"]["mutual_ten_gods"]["b_seen_by_a"]["target_dm_ten_god"]

    t2 = run_json_script(
        script,
        [
            "--mode", "marriage",
            "--birth-a", "1995-06-15 10:00", "--city-a", "北京", "--gender-a", "男",
            "--birth-b", "1997-03-20", "--gender-b", "女",
            "--ref-year", "2026",
        ],
    )
    assert t2["person_b"]["has_hour_pillar"] is False
    assert len(t2["person_b"]["pillars"]) == 3
    assert any(a["code"] == "MISSING_HOUR_B_ALERT" for a in t2["meta"]["alerts"])
    assert t2["dayun_synchronicity"]["available"] is False

    t3a = run_json_script(
        script,
        ["--mode", "partnership", "--pillars-a", "甲子 丙寅 戊午 壬戌", "--pillars-b", "庚午 壬申 甲子 丙寅"],
    )
    assert t3a["cross_interactions"]["day_pillar_pair"]["is_tianke_dichong"] is True
    assert t3a["cross_interactions"]["month_pillar_pair"]["is_tianke_dichong"] is True
    chongs = t3a["cross_interactions"]["cross_branch_hits"]["liu_chong"]
    assert any(c["hits_spouse_palace"] for c in chongs) and any(c["hits_month_branch"] for c in chongs)

    t3b = run_json_script(
        script,
        ["--mode", "marriage", "--pillars-a", "甲子 丙寅 己丑 辛未", "--pillars-b", "乙丑 丁卯 甲子"],
    )
    assert t3b["cross_interactions"]["day_pillar_pair"]["is_tianhe_dihe"] is True
    assert t3b["person_b"]["has_hour_pillar"] is False
    assert any(a["code"] == "MISSING_HOUR_B_ALERT" for a in t3b["meta"]["alerts"])

    # P0/P1: province-stripped city lookup, DST, tiandi_zihe, cross liu_po & an_he
    t4 = run_json_script(
        script,
        [
            "--mode", "marriage",
            "--birth-a", "1988-07-15 11:30", "--city-a", "陕西汉中", "--gender-a", "男",
            "--pillars-b", "丁亥 丙午 乙卯 丁亥", "--gender-b", "女",
            "--ref-year", "2026",
        ],
    )
    assert t4["person_a"]["season_climate"]["city_climate_hint"] is not None, t4["person_a"]["season_climate"]
    assert any(a["code"] == "CHINA_DST_A_ALERT" for a in t4["meta"]["alerts"]), t4["meta"]["alerts"]
    assert any(x["ganzhi"] == "丁亥" for x in t4["person_b"]["tiandi_zihe"]), t4["person_b"]["tiandi_zihe"]

    t5 = run_json_script(
        script,
        [
            "--mode", "marriage",
            "--pillars-a", "戊子 丙午 丁亥 己巳",
            "--pillars-b", "丁亥 乙卯 壬午 戊申",
        ],
    )
    assert {"戊子", "丁亥"}.issubset({x["ganzhi"] for x in t5["person_a"]["tiandi_zihe"]}), t5["person_a"]["tiandi_zihe"]
    assert any("午卯六破" in x["type"] for x in t5["cross_interactions"]["cross_branch_hits"]["liu_po"]), t5["cross_interactions"]["cross_branch_hits"]
    assert any("午亥暗合" in x["type"] for x in t5["cross_interactions"]["cross_branch_hits"]["an_he"]), t5["cross_interactions"]["cross_branch_hits"]

    # P2: lunar parity in synastry
    t6 = run_json_script(
        script,
        [
            "--mode", "marriage",
            "--lunar-a", "1992-04-13 10:30", "--city-a", "北京", "--gender-a", "男",
            "--pillars-b", "乙丑 丁卯 甲子 丙寅", "--gender-b", "女",
        ],
    )
    assert t6["person_a"]["four_pillars_str"] == "壬申 乙巳 辛卯 癸巳", t6["person_a"]

    print("OK: bazi_synastry.py passed marriage, 3-pillar degradation, DaYun sync, collisions, and P0/P1/P2")


SAMPLE_VALID_MD: dict[str, str] = {
    "bazi-natal-life": (
        "# 测试原局\n\n"
        "### 0. 你的命盘气象画像\n底色内容。\n\n"
        "### 一、你的核心天赋与内在卡点\n天赋与卡点。\n\n"
        "### 二、六大人生切片实景批断\n"
        "#### 1. 性格与情绪机制\n内容。\n"
        "#### 2. 学业与思维方式\n内容。\n"
        "#### 3. 事业赛道与组织角色\n内容。\n"
        "#### 4. 财运与消费习性\n内容。\n"
        "#### 5. 亲密关系与六亲相处\n内容。\n"
        "#### 6. 身心状态与作息提醒\n> 绝不构成医学诊断。\n内容。\n\n"
        "### 三、善格 · 你的平行人生故事\n"
        "#### 剧本 A｜主路径\n故事。\n"
        "#### 剧本 B｜延伸路径\n故事。\n"
        "#### 避坑切片｜耗神警示\n故事。\n"
        "#### 生活化地元小贴士\n建议。\n\n"
        "### 四、结语与「个人命盘档案卡」\n结语。\n"
        "#### 个人命盘档案卡\n- 四柱：`甲申 壬申 乙巳 戊寅`\n"
    ),
    "bazi-luck-life": (
        "### 0. 你的排运基本信息\n信息。\n"
        "### 一、一生大运起伏地图\n| 步序 | 干支 |\n| --- | --- |\n| 1 | 癸酉 |\n"
        "### 二、你当下正处的这十年“天气季节”\n体感。\n"
        "### 三、回看校准与未来 3–5 年逐年行动指南\n清单。\n"
        "### 四、这几年的生活与环境微调建议\n建议。\n"
    ),
    "bazi-synastry-life": (
        "### 0. 双盘基本画像与边界提醒\n画像。\n"
        "### 一、你们各自真正需要什么\n需求。\n"
        "### 二、凑在一起会发生什么\n交互。\n"
        "### 三、总评定性与避坑相处/分工协议\n协议。\n"
        "### 四、温和作结\n结语。\n"
    ),
    "bazi-natal-pro": (
        "### 盘面铁证\n四柱。\n"
        "### 调候与定格取相\n定格。\n"
        "### 病药成败与盲派点象\n病药。\n"
        "### 善格与地元直断\n善格。\n"
        "### 原局状态锚点卡\n- 四柱：`甲申 壬申 乙巳 戊寅`\n"
    ),
    "bazi-luck-pro": (
        "### 锚点与排运\n排运。\n"
        "### 一生大运鸟瞰\n表。\n"
        "### 当前大运直断\n直断。\n"
        "### 前事校准与近 3–5 年应期精断\n应期。\n"
        "### 动态善格收束\n收束。\n"
    ),
    "bazi-synastry-pro": (
        "### 双盘铁证与边界\n双盘。\n"
        "### 单盘接口直断\n接口。\n"
        "### 四维交互与大运同频\n交互。\n"
        "### 总评定性与三层冲突直断\n冲突。\n"
        "### 总论收束\n收尾。\n"
    ),
}


def check_export_docx(root: Path, skill_map: dict[str, str]) -> None:
    print("\n=== [7/7] export_docx.py & export_html.py SCHEMA LOCK, OOXML & OFFLINE HTML SUITE ===")
    scripts = [root / "skills" / s / "scripts" / "export_docx.py" for s in skill_map.values()]
    html_scripts = [root / "skills" / s / "scripts" / "export_html.py" for s in skill_map.values()]
    for sp in scripts + html_scripts:
        assert sp.is_file(), f"Missing exporter script: {sp}"
        compile_check(sp)

    is_pro = "pro" in skill_map["natal"]
    ed = "pro" if is_pro else "life"
    full_skill = f"bazi-full-{ed}"
    full_md_content = SAMPLE_VALID_MD[skill_map["natal"]] + "\n---\n\n" + SAMPLE_VALID_MD[skill_map["luck"]]

    # Build reusable fictional JSON fixtures for HTML dashboard rendering checks
    chart_json = run_json_script(
        root / "skills" / skill_map["natal"] / "scripts" / "bazi_chart.py",
        ["--birth", "1992-05-15 10:30", "--city", "北京", "--gender", "男"],
    )
    luck_json = run_json_script(
        root / "skills" / skill_map["luck"] / "scripts" / "bazi_luck.py",
        ["--birth", "1992-05-15 10:30", "--city", "北京", "--gender", "男", "--years", "2026-2030", "--months-for", "2029", "--ref-year", "2026"],
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        c_path = tmp / "chart.json"
        l_path = tmp / "luck.json"
        c_path.write_text(json.dumps(chart_json, ensure_ascii=False), encoding="utf-8")
        l_path.write_text(json.dumps(luck_json, ensure_ascii=False), encoding="utf-8")

        for sname in skill_map.values():
            sp = root / "skills" / sname / "scripts" / "export_docx.py"
            hp = root / "skills" / sname / "scripts" / "export_html.py"
            md_ok = tmp / f"{sname}_ok.md"
            docx_ok = tmp / f"{sname}_ok.docx"
            html_ok = tmp / f"{sname}_ok.html"
            md_ok.write_text(SAMPLE_VALID_MD[sname], encoding="utf-8")

            p_ok = subprocess.run(
                [sys.executable, "-B", str(sp), "--skill", sname, "--input", str(md_ok), "--output", str(docx_ok), "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            assert p_ok.returncode == 0, f"Positive strict docx test failed for {sname}: {p_ok.stderr}"
            assert docx_ok.is_file() and docx_ok.stat().st_size > 1000

            with zipfile.ZipFile(docx_ok, "r") as zf:
                for xml_name in ("[Content_Types].xml", "word/document.xml", "word/styles.xml", "word/footer1.xml"):
                    assert xml_name in zf.namelist(), f"Missing {xml_name} in {docx_ok}"
                    ET.fromstring(zf.read(xml_name))

            p_h = subprocess.run(
                [sys.executable, "-B", str(hp), "--skill", sname, "--input", str(md_ok), "--output", str(html_ok), "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            assert p_h.returncode == 0, f"Positive strict html test failed for {sname}: {p_h.stderr}"
            htxt = html_ok.read_text(encoding="utf-8")
            assert "<!DOCTYPE html>" in htxt and f"theme-{ed}" in htxt
            assert "http://" not in htxt and "https://" not in htxt, f"External URL detected in {html_ok}"

            md_bad = tmp / f"{sname}_bad.md"
            md_bad.write_text("### 二、原局格局深析\n我已经读取你提供的压缩包。\n", encoding="utf-8")
            p_bad = subprocess.run(
                [sys.executable, "-B", str(sp), "--skill", sname, "--input", str(md_bad), "--validate-only", "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            assert p_bad.returncode != 0, f"Negative strict docx test unexpectedly passed for {sname}"
            p_hbad = subprocess.run(
                [sys.executable, "-B", str(hp), "--skill", sname, "--input", str(md_bad), "--validate-only", "--strict"],
                capture_output=True, text=True, encoding="utf-8",
            )
            assert p_hbad.returncode != 0, f"Negative strict html test unexpectedly passed for {sname}"

        # Joint full-book validation (DOCX + interactive HTML with JSON + 12-month Liuyue)
        md_full = tmp / f"{full_skill}.md"
        docx_full = tmp / f"{full_skill}.docx"
        html_full = tmp / f"{full_skill}.html"
        md_full.write_text(full_md_content, encoding="utf-8")

        sp0 = root / "skills" / skill_map["natal"] / "scripts" / "export_docx.py"
        hp0 = root / "skills" / skill_map["natal"] / "scripts" / "export_html.py"
        assert subprocess.run(
            [sys.executable, "-B", str(sp0), "--skill", full_skill, "--input", str(md_full), "--output", str(docx_full), "--strict"],
            capture_output=True, text=True, encoding="utf-8",
        ).returncode == 0
        assert subprocess.run(
            [sys.executable, "-B", str(hp0), "--skill", full_skill, "--json", str(c_path), "--luck", str(l_path),
             "--input", str(md_full), "--output", str(html_full), "--strict"],
            capture_output=True, text=True, encoding="utf-8",
        ).returncode == 0
        full_htxt = html_full.read_text(encoding="utf-8")
        assert "<svg" in full_htxt and "panel-natal" in full_htxt and "panel-luck" in full_htxt
        assert "卷首" in full_htxt and "卷一" in full_htxt and "卷二" in full_htxt
        assert 'id="vol-0"' in full_htxt and 'id="vol-1"' in full_htxt and 'id="vol-2"' in full_htxt
        assert "liuyue" in full_htxt and "http://" not in full_htxt and "https://" not in full_htxt

        # Single-skill HTML with JSON fixture should also emit 卷首 & 卷一
        html_single_json = tmp / f"{skill_map['natal']}_dash.html"
        md_single = tmp / f"{skill_map['natal']}_single.md"
        md_single.write_text(SAMPLE_VALID_MD[skill_map["natal"]], encoding="utf-8")
        assert subprocess.run(
            [sys.executable, "-B", str(hp0), "--skill", skill_map["natal"], "--json", str(c_path),
             "--input", str(md_single), "--output", str(html_single_json), "--strict"],
            capture_output=True, text=True, encoding="utf-8",
        ).returncode == 0
        single_htxt = html_single_json.read_text(encoding="utf-8")
        assert 'id="vol-0"' in single_htxt and 'id="vol-1"' in single_htxt and 'id="vol-2"' not in single_htxt
        assert "http://" not in single_htxt and "https://" not in single_htxt

    print(f"OK: export_docx.py & export_html.py passed strict + full-book + offline SVG/HTML checks for {sorted(skill_map.values())} + {full_skill}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify bazi-ziping-pro / bazi-ziping-life plugins.")
    parser.add_argument("--plugin-root", default=str(Path(__file__).resolve().parent.parent))
    args = parser.parse_args()
    root = Path(args.plugin_root).resolve()
    print(f"Verifying plugin at: {root}")

    _, skill_map = check_manifest(root)
    md_files = check_skills_and_links(root, skill_map)
    check_terminology_hygiene(root, md_files)
    check_bazi_chart(root, skill_map["natal"])
    check_bazi_luck(root, skill_map["luck"])
    check_bazi_synastry(root, skill_map["synastry"])
    check_export_docx(root, skill_map)

    print("\nALL PLUGIN VERIFICATION CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
