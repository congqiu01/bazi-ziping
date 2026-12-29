# Changelog

All notable changes to the **bazi-ziping** dual-edition plugin suite are documented in this file.
Format follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-29

Initial clean baseline release prepared for large-scale cross-model evaluation and open distribution.

### Architecture & Streamlining
- **Single-Core, Dual-Edition Architecture** producing two zero-collision Antigravity plugins from one shared source tree (`core/` + `editions/{pro,life}/`):
  - **`bazi-ziping-pro`** (`bazi-natal-pro`, `bazi-luck-pro`, `bazi-synastry-pro`): Practitioner-grade concise linear commentary inspired by 《千里命稿》.
  - **`bazi-ziping-life`** (`bazi-natal-life`, `bazi-luck-life`, `bazi-synastry-life`): Everyday consultation edition with plain language, subtle parenthetical anchors, 6 real-life slices (with non-medical disclaimer), and second-person parallel-life stories.
- **Shared Python Core (`bazi_core.py`)**: Extracted astronomical solar terms (Meeus Ch.18/22/25/28), True Solar Time, 330+ China prefecture-level city + Taiwan/overseas longitude & climate table (with province-prefix stripping and anti-collision guards), PRC 1986–1991 historical Daylight Saving Time detection/correction (`--dst auto|on|off`), canonical Ziping tables, blind-school `tiandi_zihe` / `BRANCH_ANHE` / `BLIND_HEAVY_PO` detectors, and core ten-god/collision helpers out of `bazi_chart.py`, `bazi_luck.py`, and `bazi_synastry.py` while keeping every bundled skill 100% self-contained.
- **Engine Collision & Precision Enhancements (in-place v1.0.0 refresh)**:
  - `bazi_chart.py`: Structured `interactions.tiandi_zihe` and `interactions.branch_anhe` outputs; added `--dst auto|on|off`; fixed `CONG_BOUNDARY_ALERT` false positives when un-clashed strong hidden resource roots anchor the day master (e.g. `丁亥 丙午 乙亥 丁亥`).
  - `bazi_luck.py`: Added DaYun `liu_po` / `an_he` / `tiandi_zihe`, Liunian `liu_he_signals` / `liu_hai_signals` / `liu_po_signals` / `an_he_signals` / `tiandi_zihe` (including blind-school heavy-break `卯破午` / `子破卯`), standardized `穿害` phrasing, and added `--dst auto|on|off`.
  - `bazi_synastry.py`: Added single-chart `tiandi_zihe`, cross-chart `liu_po` / `an_he`, and per-person `--dst-a` / `--dst-b`.
  - All 6 `SKILL.md` files: Added concise pre-flight input gates (missing gender hard stop for DaYun/synastry, missing hour honesty, and `CHINA_DST_ALERT` handling) without altering any frozen heading contract.
- **P2 Full-Suite Enhancements (in-place v1.0.0 refresh)**:
  - **Three-Pillar Mode & Astronomical Lunar Calendar (1900–2100)**: Zero-dependency Meeus Ch.49 + GB/T 33661-2017 lunar-solar conversion (`--lunar` / `--leap-month`, including inline `YYYY-闰MM-DD`), plus native `--no-hour` / date-only 3-pillar degradation in `bazi_chart.py` and `bazi_luck.py` with `JIEQI_DAY_UNCERTAIN_ALERT` dual candidates and special-pattern safeguards.
  - **12-Month Solar-Term Liuyue Engine (`bazi_luck.py --months-for`)**: Exact solar-term month boundaries (寅→丑), automatic DaYun transition-month splitting, 4-layer collision audits (流月→流年→大运→原局), and intensity tags (`冲穿风控月` / `高能引动月` / `平缓蓄力月`).
  - **Self-Contained Interactive HTML Book Exporter (`export_html.py`)**: Zero-CDN offline single-file HTML with bespoke `Pro` (Xuan paper `#FAF7F0` + ink slate + Ziping gold + seal) and `Life` (modern card flow + soft 5-element palette + story cards) themes, deterministic SVG charts (five-element bars + Yin-Yang ring), clickable DaYun timeline, switchable 12-month Liuyue grid, synastry dashboard, and `@media print` vector PDF styling.
  - **Full-Book Joint Schemas (`bazi-full-pro` / `bazi-full-life`)**: Supported in both `export_docx.py` and `export_html.py` with `--strict` heading verification.
- **Consolidated Reference Library** (no separate `shared/` overlay):
  - Natal: **5** cohesive files (`01-ziping-core.md` through `05-imagery-shange-liuqin.md`, including complete 120-grid 《穷通宝鉴》 climate table and Duan's 《调候正解》).
  - Luck: **4** cohesive files (`01-luck-core-and-timing.md` through `04-mangpai-yingqi-chonghe.md`, covering 六冲七法, 宾主合绊, 太岁反客为主, 穿害与卯破午, and 干支虚实).
  - Synastry: **3** cohesive files (`01-synastry-core-and-protocol.md` through `03-partnership-roles-risks.md`, covering spouse-palace 3D matrices, partnership 3-axis role-and-risk audits, 4-tier qualitative verdicts, and 3-layer conflict playbooks).
- **Zero-dependency Word export & strict validator (`export_docx.py`)**: Enforces frozen verbatim heading skeletons, zero meta-leakage, and non-medical disclaimers via `--strict`, and renders styled A4 OOXML `.docx` reports.

### Cross-Model Hard Contracts & Hygiene
- Embedded concise style discipline and override precedence directly inside all 6 `SKILL.md` files (`references/` serve strictly as internal reasoning evidence).
- Sanitized all examples, documentation, and regression tests (`verify_plugin.py` `[1/7]`–`[7/7]`) to use exclusively classical or fictional charts with relative paths and zero personal data.
- Maintained zero always-on `rules/AGENTS.md` overhead and strict dual-track terminology (`格神/相神` vs `病神/真药（喜用神）`).
