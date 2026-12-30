<p align="center">
  <img src="assets/logo.svg" alt="bazi-ziping logo" width="96" height="96" />
</p>

<h1 align="center">bazi-ziping · 子平八字命理双版 AI Agent 插件</h1>

<p align="center">
  Zero-dependency Python astronomical BaZi engine, 4-track classical doctrine library, and interactive offline HTML book generator — shipped as <strong>Pro</strong> &amp; <strong>Life</strong> dual editions from one single source of truth.
</p>

<p align="center">
  <a href="https://github.com/congqiu01/bazi-ziping/actions/workflows/ci.yml"><img src="https://github.com/congqiu01/bazi-ziping/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://congqiu01.github.io/bazi-ziping/"><img src="https://img.shields.io/badge/demo-GitHub%20Pages-9B2C24.svg" alt="Live Demo"></a>
  <a href="https://github.com/congqiu01/bazi-ziping/releases/tag/v1.0.0"><img src="https://img.shields.io/badge/release-v1.0.0-B88A32.svg" alt="Release v1.0.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1E293B.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B%20Zero--Dep-1F7A5C.svg" alt="Python Zero Dependency">
</p>

---

## 在线体验与界面预览

点击即可在浏览器中直接交互体验（**演示命例为完全虚构测试盘**：公历 `1992-05-15 10:30` 北京 · 男 · `壬申 乙巳 辛卯 癸巳`，零真实个人数据）：

- **[在线演示总览页（GitHub Pages）](https://congqiu01.github.io/bazi-ziping/)**
- **[Pro 版交互命书 · 宣纸典籍风](https://congqiu01.github.io/bazi-ziping/demo-pro.html)** — 《千里命稿》式高密度评注 + 宋体古铜金卷标
- **[Life 版交互命书 · 现代卡片风](https://congqiu01.github.io/bazi-ziping/demo-life.html)** — 大白话六大人生切片 + 平行人生故事 + 行动节奏标签

| Pro 版 · 卷首排盘底盘与 SVG 五行阴阳图 | Life 版 · 交互式大运时间轴与 12 流月看板 |
| :---: | :---: |
| ![Pro 版卷首排盘与 SVG 图](docs/screenshots/pro-overview.png) | ![交互式大运流年与 12 流月看板](docs/screenshots/luck-interactive.png) |

<p align="center">
  <img src="docs/screenshots/pro-commentary.png" alt="Pro 版卷一原局评注正文" width="88%" />
  <br />
  <sub>Pro 版《卷一 · 原局气象与格局评注》五级字体字号色彩层次（宋体古铜金卷标 / 无衬线深墨节标 / 16.5px 正文）</sub>
</p>

---

## 一核双版（Single-Core, Dual-Edition）

同一套零第三方依赖的天文排盘与四轨理法内核，一键构建并发行面向两类用户的独立插件：

| 发行插件 | 面向人群 | 包含 Skill | 外显文风与默认交付 |
| :--- | :--- | :--- | :--- |
| **`bazi-ziping-pro`** | 命理研习者 / 实务者 | `bazi-natal-pro` · `bazi-luck-pro` · `bazi-synastry-pro` | 对标《千里命稿》的现代评注主线体——内全外精、字字见骨；默认交付**宣纸典籍风**离线交互 HTML 命书 |
| **`bazi-ziping-life`** | 零基础普通咨询者 | `bazi-natal-life` · `bazi-luck-life` · `bazi-synastry-life` | 白话为主 + 轻量括号锚点、六大人生切片实断（附非医疗声明）、第二人称平行人生故事；默认交付**现代柔和卡片风**离线交互 HTML 命书 |

- **零全局常驻开销**：不附带 `rules/AGENTS.md`，纯渐进披露，非命理对话零上下文污染。
- **100% 自包含可拆包**：构建后每个 `skills/bazi-*/` 目录均内置完整依赖脚本与参考文档，可直接单独迁入 Antigravity、Claude Code、Cursor、Codex 等支持 `SKILL.md` 的 Agent 环境。

---

## 核心特性

### 1. 确定性天文历法与碰撞引擎（纯 Python 标准库）
- **天文节气与真太阳时**：内置 Meeus Ch.18/22/25/28 太阳黄经求解节气与均时差，覆盖 **409 座城市**（中国地级市 + 港澳台 + 主要海外城市），支持省份前缀剥离与防重名校正。
- **中国大陆 1986–1991 历史夏令时**：自动按当年法定起止日扣减 1 小时并触发 `CHINA_DST_ALERT`（支持 `--dst auto|on|off`，港澳台及海外豁免）。
- **纯内置公农历互转（1900–2100）**：基于 Meeus Ch.49 朔望月与 GB/T 33661-2017 置闰规则，原生支持 `--lunar`、`--leap-month` 及 `YYYY-闰MM-DD`。
- **三柱缺时辰诚实降级**：支持纯日期、`--no-hour` 与 6 字三柱输入，自动禁用特殊从格误判、提示节气交界双候选日（`JIEQI_DAY_UNCERTAIN_ALERT`）并标注近似起运。
- **12 流月四层碰撞引擎（`--months-for`）**：精准划分立春→立春 13 个节气边界，自动拆分换运交界月，审计“流月 → 流年 → 大运 → 原局”四层新局/刑冲/穿害/相破，标注 `冲穿风控月 / 高能引动月 / 平缓蓄力月`。
- **盲派与合盘精细机制**：结构化输出天地自合（`tiandi_zihe`）、地支暗合（`branch_anhe`）、六穿（`穿害`）、重破（`卯破午 / 子破卯`）、大运同频与双盘湿燥土互补。

### 2. 四轨严格分层理法库（防门派打架）
1. **立骨（格局与病药）**：《子平真诠评注》 + 《滴天髓》（含《神峰通考》病药四态）
2. **定候（寒暖燥湿）**：《穷通宝鉴》120 格调候全表 + 段氏《调候正解》
3. **取象应期（现实画面）**：段建业盲派讲义（六冲七法、宾主合绊、太岁反客为主、穿害相破、伏吟墓库、干支虚实、禄/伤当财、内外食伤）
4. **定文风**：`Pro` 遵循《千里命稿》评注体；`Life` 遵循白话故事 + 轻量括号锚点

### 3. 离线单文件交互式 HTML 命书 & OOXML Word 导出
- **`export_html.py`**：零外部 CDN/字体链接，单文件即可离线打开。内置 **`卷首 / 卷一 / 卷二`** 三卷体系、五级字体字号色彩层次、SVG 五行对比柱状图与阴阳环、可点击切换的**一生大运时间轴**、**12 流月节气看板**、窄屏/移动端响应式适配与 `@media print` PDF 打印样式。
- **`export_docx.py`**：纯标准库生成精装 A4 `.docx`，并内置 **`--strict` 跨模型标题硬校验**（含 `bazi-full-pro` / `bazi-full-life` 全书合篇 schema），严防标题漂移与系统元话语穿帮。

---

## 快速开始

### 方式一：Antigravity 插件安装（推荐）
1. 前往 [Releases v1.0.0](https://github.com/congqiu01/bazi-ziping/releases/tag/v1.0.0) 下载：
   - 专业评注版：`bazi-ziping-pro-v1.0.0.zip`
   - 大众故事版：`bazi-ziping-life-v1.0.0.zip`
2. 解压至本地插件目录：
   - **Windows**：`%USERPROFILE%\.gemini\config\plugins\`
   - **macOS / Linux**：`~/.gemini/config/plugins/`
3. 建议**二选一启用**（可在插件管理页随时切换，避免同名场景重叠触发）。

### 方式二：其他 Agent / Skill 宿主
从解压包或本地构建目录中，复制任意自包含的 `skills/bazi-{natal,luck,synastry}-{pro,life}/` 文件夹到对应工具的 skills 目录即可（如 Claude Code、Cursor、Codex）。

### 方式三：直接用 Python CLI 调用引擎（零依赖）

```bash
# 1) 公历原局排盘（支持城市真太阳时校正、1986–1991 夏令时、农历 --lunar、缺时辰 --no-hour）
python3 core/scripts/bazi_chart.py --birth "1992-05-15 10:30" --city 北京 --gender 男

# 2) 直接四柱排盘
python3 core/scripts/bazi_chart.py --pillars "甲申 壬申 乙巳 戊寅" --gender 男

# 3) 大运、流年与指定年份 12 流月四层碰撞
python3 core/scripts/bazi_luck.py --birth "1992-05-15 10:30" --city 北京 --gender 男 --years "2026-2030" --months-for "2029" --ref-year 2026

# 4) 合婚 / 合伙双盘交叉与大运同频
python3 core/scripts/bazi_synastry.py --mode marriage \
  --birth-a "1995-06-15 10:00" --city-a 北京 --gender-a 男 \
  --birth-b "1997-03-20 14:30" --city-b 上海 --gender-b 女

# 5) 严格校验 Markdown 并导出离线交互 HTML 全书 / Word 报告
python3 core/scripts/export_html.py --skill bazi-full-pro --json chart.json --luck luck.json --input report.md --output ./命书输出/命书-Pro全书.html --strict
python3 core/scripts/export_docx.py --skill bazi-full-life --input report.md --output ./命书输出/命书-Life全书.docx --strict
```

---

## 本地构建与自动化回归测试

仓库同时提供跨平台 Python 构建器（Linux / macOS / Windows CI 共用）和 Windows 一键部署脚本：

```bash
# 跨平台构建并运行 [1/7]..[7/7] 全量回归校验
python3 -B tools/build_and_verify.py --edition all

# 同时导出 Pro 与 Life 双版发布 ZIP
python3 -B tools/build_and_verify.py --edition all --export-zip
```

```powershell
# Windows：构建、校验、同步部署到 Antigravity 全局插件目录并导出 ZIP
powershell -ExecutionPolicy Bypass -File ".\tools\sync_plugin.ps1" -Edition all -ExportZip
```

---

## 目录结构

```text
bazi-ziping/
├── .github/workflows/ci.yml   # Ubuntu & Windows 双平台自动化回归测试 CI
├── core/                      # 唯一共享内核（Single Source of Truth）
│   ├── scripts/               # bazi_core / chart / luck / synastry / export_docx / export_html
│   └── references/            # 12 份精炼四轨理法知识库（natal 5 / luck 4 / synastry 3）
├── editions/
│   ├── pro/                   # Pro 薄壳：plugin.json + README.md + 3 份 SKILL.md
│   └── life/                  # Life 薄壳：plugin.json + README.md + 3 份 SKILL.md
├── assets/logo.svg            # 共用矢量图标
├── tools/
│   ├── build_and_verify.py    # 跨平台构建校验与打包器
│   ├── sync_plugin.ps1        # Windows 一键构建部署到本机插件目录
│   └── verify_plugin.py       # [1/7]..[7/7] 契约/术语/链接/回归/DOCX/HTML 校验套件
├── CHANGELOG.md
├── LICENSE                    # MIT License
└── README.md
```

---

## 术语与声明

- **双轨术语约定**：格局成败轨称 **格神 / 相神**，病药调候轨称 **病神 / 真药（喜用神）**，避免概念混用。
- **隐私干净承诺**：仓库与自动化测试仅使用古籍典例或虚构日期，不包含任何真实用户个人数据。
- **理性与非医疗声明**：本项目定位为**中国传统文化历法研究、文本结构化生成与自我觉察辅助工具**，不提供任何医疗诊断、投资理财保证或宿命论断；如有身体不适请务必及时就医。

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 congqiu01.
