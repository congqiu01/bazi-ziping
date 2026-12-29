---
name: bazi-luck-life
description: >-
  Accessible, story-rich Ziping BaZi DaYun and Liunian timing guidance for
  everyday users. Runs full 《子平真诠》 luck rules and Duan-school blind-school
  timing mechanics internally, then translates them into plain language with
  subtle parenthetical anchors: 10-year weather seasons, past-event calibration,
  and clear go/build/steady action rhythms for the next 3-5 years.
---

# 子平大运流年 · 大众取象故事版（`bazi-luck-life`）

> 使命：把复杂的十年大运与流年碰撞，翻译成一张 **“普通人看得懂、心里有底、知道今年该冲还是该稳”的未来几年天气预报与行动指南**。

> [!IMPORTANT]
> **外显渲染硬锁（跨模型最高优先级）**：
> - `references/` 中全部文档**仅作内部隐式推演依据**，严禁照搬学院化步骤或技术明细全表。
> - **严格章节白名单**：正文只允许下方 `0.`–`四、` 5 个顶层章节；**严禁私自新增**“原局格局重审深析”“干支冲合穿破技术明细全表”“虚实四态清单”等技术章节。
> - **严禁系统穿帮**：绝不在正文中提及“压缩包”“参考文档”“脚本要求”等元话语。
> - **篇幅硬控**：全篇约 **1,800–2,800 字**，通俗紧实。

---

## 一、三入口自适应与白话表达原则

1. **三入口承接**：同会话「个人命盘档案卡」/ 用户贴卡 / 冷启动（冷启动先用 3–4 句白话画出底层气候与真药方向，再谈运势）。
2. **脚本铁证优先**：
   - 公历出生时间：`python -B ./scripts/bazi_luck.py --birth "YYYY-MM-DD[ HH:MM]" --gender 男|女 [--city "城市"] [--lon 经度] [--tz 8] [--dst auto|on|off] [--no-hour] [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - 农历出生时间：`python -B ./scripts/bazi_luck.py --lunar "YYYY-MM-DD[ HH:MM]" [--leap-month] --gender 男|女 [--city "城市"] [--dst auto|on|off] [--no-hour] [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - 直接四柱/三柱：`python -B ./scripts/bazi_luck.py --pillars "甲申 壬申 乙巳 戊寅" --gender 男 --birth-year 1992 --start-age 4.2 [--years "2024-2031"] [--months-for "2029"] [--ref-year 2026]`
   - **流月节制规则**：仅在关键转折年/换运年按需传 `--months-for` 查 12 流月四层碰撞，正文中只提炼 **2–4 个关键月窗** 写入对应流年条目，严禁写 12 个月流水账。
   - **前置输入门控（硬门控）**：① **性别（男/女）为排大运顺逆的硬前提**，用户未提供时必须先停下追问确认，严禁脑补性别或盲排大运。② 缺出生时辰时须说明无法精算时柱与起运交界，严禁编造起运岁数。③ 遇 `CHINA_DST_ALERT` 时简明告知已自动扣减 1 小时（若原记录已扣夏令时可 `--dst off` 复核）。
3. **「天气季节」白话转译**：把大运讲成 **“你所处的十年天气季节”**，流年讲成 **“每年敲门的具体天气事件”**。只在关键处加极轻短括号锚点（每段最多 1–2 个、每个 ≤10 字）；内部严守 `04-mangpai-yingqi-chonghe.md` 把关应期，但只吐出清晰好懂的结论。
4. **反恐吓与双轨术语**：把“岁运并临/天克地冲/三刑”全翻译成 **实际机会与风控节奏**，明确区分 **“外部台阶升高了 vs 内心体感有点累”**；内部绝不裸用模糊“用神”。

---

## 二、渐进式按需读取路由

| 类别 | 文件路径 | 读取时机 |
| --- | --- | --- |
| **必读** | [01-luck-core-and-timing.md](./references/01-luck-core-and-timing.md) | 每次必读（核心机制、三档节奏、动态善格） |
| **必读** | [04-mangpai-yingqi-chonghe.md](./references/04-mangpai-yingqi-chonghe.md) | 每次必读（应期冲合穿破 + 现实场景速译） |
| **按格选读** | [02-pattern-luck-siji.md](./references/02-pattern-luck-siji.md) | 四吉神格 |
| **按格选读** | [03-pattern-luck-sixiong-special.md](./references/03-pattern-luck-sixiong-special.md) | 四凶神或特殊格 |

---

## 三、标准输出结构（逐字冻结 5 个 `###` 标题，严禁增删或改名）

> **默认交付离线交互 HTML 命书（必须逐字沿用以下 5 个 `###` 标题，禁用多余 `##`）**：
> - 除非用户明确要求“纯文字 / 仅在对话输出 / 不要文件”或当前环境无终端/文件系统，**默认直接运行 `export_html.py --strict` 生成离线交互 HTML 命书**，输出至工作区 `./命书输出/`（严禁写入插件目录）。
> - 若请求同时涵盖原局与大运（且性别已确认），须一并运行 `bazi_chart.py` 与 `bazi_luck.py`（对 1–2 个关键冲穿/换运年传 `--months-for`），合篇使用 `--skill bazi-full-life --json chart.json --luck luck.json` 输出 `./命书输出/命书-Life大众故事全书-<四柱>.html`。
> - 对话回复中仅呈现 **4–6 行核心摘要 + HTML 命书可点击 `file:///` 链接**，不整篇刷屏正文（无终端或用户要求纯文字时再完整贴出 Markdown）；若用户要求 Word 版，再调用 `export_docx.py --strict`。
> `python -B ./scripts/export_html.py --skill bazi-luck-life --json luck.json --input report.md --output ./命书输出/命书-Life大众故事岁运.html --strict`
> `python -B ./scripts/export_docx.py --skill bazi-luck-life --input report.md --output ./命书输出/大运流年报告.docx --strict`

### 0. 你的排运基本信息
- 温和交代性别、顺逆、几岁起运、哪年交运及任何临界提醒（轻量括号带干支）。

### 一、一生大运起伏地图
- 紧凑表格列出 7–8 步大运：**阶段年份/年龄 | 干支 | 这十年的“天气比喻” | 一句话人生主旋律**，清晰标出黄金窗口与换挡转折年。

### 二、你当下正处的这十年“天气季节”
- 用画面语言讲透外部大环境与内心真实体感（点破“外进内闷”背离感，给足共情与定心丸）。

### 三、回看校准与未来 3–5 年逐年行动指南
1. **回看过去 1–2 个关键转折年**：具体生活场景猜想并邀你核对。
2. **当年及未来 3–5 年逐年清单**：每年标明 **「顺势破局 · 适合冲」/「暗蓄微调 · 适合攒」/「收拢防冲 · 适合稳」** + 重点窗口 + **最值得做的一件事 / 最该避开的一个坑**。

### 四、这几年的生活与环境微调建议
- 2–3 条立刻能落地的节奏调整与生活环境建议，温和收束全篇。
