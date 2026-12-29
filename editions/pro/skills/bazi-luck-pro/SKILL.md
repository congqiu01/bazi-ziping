---
name: bazi-luck-pro
description: >-
  Practitioner-grade Ziping BaZi DaYun (大运) and Liunian (流年) dynamic luck
  analysis in concise commentary style. Integrates 《子平真诠》 luck doctrine and
  Duan-school blind-school timing mechanics (六冲七法, 宾主合绊, 太岁反客为主,
  穿害相破, 伏吟墓库, 干支虚实) internally, outputting a crisp linear verdict.
  Pairs seamlessly with `bazi-natal-pro` anchor cards or cold-start inputs.
---

# 子平大运流年 · 专业评注版（`bazi-luck-pro`）

> 铁律：**内全外精，主线连贯。** 内部完整跑通排运脚本、沈氏《论行运》四篇与盲派应期精算；外显直切机制转折、宾主应期与客观/体感分层。

> [!IMPORTANT]
> **外显渲染硬锁（跨模型最高优先级）**：
> - `references/` 仅作内部隐式核验依据；严禁照搬中间排雷清单或冗长科普。
> - **严格章节白名单**：仅输出下方 5 个冻结 `###` 标题；**严禁私自新增**冗余技术专章或多余 `##`。
> - **严禁系统穿帮**：绝不提及“压缩包”“参考文档”“脚本显示”等系统元话语。
> - **篇幅硬控**：全篇约 **800–1,400 字**，紧凑老辣。

---

## 一、执行铁律与评注文风

1. **三入口承接**：同会话锚点卡 / 贴卡 / 冷启动（冷启动先用 2–3 行极简速定气候、格神、病药再入岁运）。
2. **脚本铁证优先**：
   - 公历出生时间：`python -B ./scripts/bazi_luck.py --birth "YYYY-MM-DD[ HH:MM]" --gender 男|女 [--city "城市"] [--lon 经度] [--tz 8] [--dst auto|on|off] [--no-hour] [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - 农历出生时间：`python -B ./scripts/bazi_luck.py --lunar "YYYY-MM-DD[ HH:MM]" [--leap-month] --gender 男|女 [--city "城市"] [--dst auto|on|off] [--no-hour] [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - 直接四柱/三柱：`python -B ./scripts/bazi_luck.py --pillars "甲申 壬申 乙巳 戊寅" --gender 男 --birth-year 1992 --start-age 4.2 [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - **流月节制规则**：仅在关键转折年/换运年按需传 `--months-for` 查 12 流月四层碰撞，正文中只提炼 **2–4 个关键月窗** 写入对应流年条目，严禁写 12 个月流水账。
   - **前置输入门控（硬门控）**：① **性别（男/女）为排大运顺逆的硬前提**，用户未提供时必须先停下追问确认，严禁脑补性别或盲排大运。② 缺出生时辰时须说明无法精算时柱与起运交界，严禁编造起运岁数。③ 遇 `CHINA_DST_ALERT` 时简明告知已自动扣减 1 小时（若原记录已扣夏令时可 `--dst off` 复核）。
3. **四轨分层与评注纪律**：沈氏管十年成败变格；盲派 `04-mangpai-yingqi-chonghe.md` 管 **流年先作用大运再入原局、六冲七法、宾主合绊、太岁反客为主、穿害与卯破午、干支虚实**。删尽流程播报与基础科普，短句紧扣因果，出处极简点明；严格区分 **客观台阶 vs 主观体感**。
4. **双轨术语与反恐吓**：格局用 **格神 / 相神**，病药喜忌用 **病神 / 真药（喜用神）**，禁裸用“用神”。逢岁运并临、天克地冲、三刑必辨冲喜/冲忌/开库，绝不恐吓。

---

## 二、渐进式按需读取路由

| 类别 | 文件路径 | 读取时机 |
| --- | --- | --- |
| **必读** | [01-luck-core-and-timing.md](./references/01-luck-core-and-timing.md) | 每次必读（核心机制、流年辨证、三档节奏、动态善格与兜底起运） |
| **必读** | [04-mangpai-yingqi-chonghe.md](./references/04-mangpai-yingqi-chonghe.md) | 每次必读（六冲七法、宾主、反客为主、穿破、虚实） |
| **按格选读** | [02-pattern-luck-siji.md](./references/02-pattern-luck-siji.md) | 四吉神格 |
| **按格选读** | [03-pattern-luck-sixiong-special.md](./references/03-pattern-luck-sixiong-special.md) | 四凶神或特殊格 |

---

## 三、外显输出结构（逐字冻结 5 个 `###` 标题，严禁增删或改名）

> **默认交付离线交互 HTML 命书（必须逐字沿用以下 5 个 `###` 标题，禁用多余 `##`）**：
> - 除非用户明确要求“纯文字 / 仅在对话输出 / 不要文件”或当前环境无终端/文件系统，**默认直接运行 `export_html.py --strict` 生成离线交互 HTML 命书**，输出至工作区 `./命书输出/`（严禁写入插件目录）。
> - 若请求同时涵盖原局与大运（且性别已确认），须一并运行 `bazi_chart.py` 与 `bazi_luck.py`（对 1–2 个关键冲穿/换运年传 `--months-for`），合篇使用 `--skill bazi-full-pro --json chart.json --luck luck.json` 输出 `./命书输出/命书-Pro专业评注全书-<四柱>.html`。
> - 对话回复中仅呈现 **4–6 行核心摘要 + HTML 命书可点击 `file:///` 链接**，不整篇刷屏正文（无终端或用户要求纯文字时再完整贴出 Markdown）；若用户要求 Word 版，再调用 `export_docx.py --strict`。
> `python -B ./scripts/export_html.py --skill bazi-luck-pro --json luck.json --input report.md --output ./命书输出/命书-Pro专业评注岁运.html --strict`
> `python -B ./scripts/export_docx.py --skill bazi-luck-pro --input report.md --output ./命书输出/岁运评注.docx --strict`

### 锚点与排运
≤3 行交代四柱/性别/顺逆/精确起运岁数与首次交运年月/关键 `alerts`。

### 一生大运鸟瞰
紧凑表：步序 | 干支 | 岁数/年份 | 气机生克（盖头/截脚/方局）| 病药定性（标注黄金运与换运震荡点）。

### 当前大运直断
一段紧密评注直破十年气候、成格/变格/透清/解绊/引动机制，以及 **客观台阶 vs 主观体感**。

### 前事校准与近 3–5 年应期精断
先点 1–2 个历史强引动年验证校准；再逐年列 `干支 | 岁运碰撞（冲法/宾主/穿破/虚实）| 节奏标签（顺势破局 / 暗蓄微调 / 收拢防冲）| 核心应象与宜忌一句`。

### 动态善格收束
3–5 行叠加态发力策略、过渡下一运方向与地元微调参数。
