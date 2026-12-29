---
name: bazi-synastry-pro
description: >-
  Practitioner-grade Ziping BaZi synastry analysis for marriage (合婚) and
  partnership (合伙) in concise commentary style. Uses spouse-palace 3D matrices
  (作用 × 状态 × 财官星 → 顺取财官/另寻体用), partnership 3-axis role-and-risk
  audits, blind-school cross-chart mechanics (穿害/卯破午/宾主/虚实), and optional
  DaYun synchronicity scanning.
---

# 子平双盘合盘 · 专业评注版（`bazi-synastry-pro`）

> 铁律：**内全外精，不打伪分数，不和稀泥。** 内部跑完双盘碰撞脚本与四轨推演，外显直切宫位体用、双向供需对称性、同频分叉与三层冲突机制。

> [!IMPORTANT]
> **外显渲染硬锁（跨模型最高优先级）**：
> - `references/` 仅作内部隐式核验依据；严禁将内部矩阵核查草稿、全量藏干十二长生表或冗余科普写入正文。
> - **严格章节白名单**：仅输出下方 5 个冻结 `###` 标题；**严禁私自新增**额外技术专章或多余 `##`。
> - **严禁系统穿帮**：绝不提及“压缩包”“参考文档”“脚本显示”等系统元话语。
> - **篇幅硬控**：全篇约 **800–1,400 字**，直切要害。

---

## 一、执行铁律与评注文风

1. **脚本铁证优先**：
   - 完整/缺时辰出生时间（亦支持 `--lunar-a` / `--lunar-b` 及 `--leap-month-a` / `--leap-month-b`）：`python -B ./scripts/bazi_synastry.py --mode marriage|partnership --birth-a "YYYY-MM-DD[ HH:MM]" [--city-a "城市"] [--gender-a 男|女] [--dst-a auto|on|off] --birth-b "YYYY-MM-DD[ HH:MM]" [--city-b "城市"] [--gender-b 男|女] [--dst-b auto|on|off] [--ref-year 2026] [--window-years 10]`
   - 直接四柱/三柱：`--pillars-a "..." --pillars-b "..."`（支持 6 字三柱，严禁脑补时柱）。
   - **前置输入门控**：缺**性别**时严禁脑补性别排大运同频或定传统财官配偶星，须先追问确认；缺**时辰**诚实按三柱处理并明示缺失维度；遇 `CHINA_DST_*_ALERT` 时简明提示已自动扣 1 小时（可用 `--dst-a/--dst-b off` 复核）。
2. **核心心法**：
   - **合婚**：逐盘走 `夫妻宫之象 × 作用（救场/增病/闲神）× 状态（均衡/无制/受制）× 传统财官星` 三维矩阵，定 **顺应而取（用财官）** 或 **另寻体用（印/食伤/比劫/克泄化病/角色互换）**；兼核盲派 `配偶星须入宫或与日主/宫位冲合刑穿` 与 `穿害/卯破午`。
   - **合伙**：`月令提纲相容 × 病药供需互补 × 十神天然分工` + 四大雷区（比劫夺财、伤官见官、枭印夺食、互冲提纲争权）。
3. **文风与双轨红线**：删尽脚手架播报，短句紧扣因果，不打百分制伪分；格神/相神 vs 病神/真药（喜用神），禁裸用“用神”。总评限定四档：`互为真药·高契合` / `互补有情·轻中度磨合` / `单向滋养·需防失衡` / `结构互斥·慎合`，并明标 **双向供需是否不对称**。

---

## 二、渐进式按需读取路由

| 类别 | 文件路径 | 读取时机 |
| --- | --- | --- |
| **必读** | [01-synastry-core-and-protocol.md](./references/01-synastry-core-and-protocol.md) | 每次必读（四维引擎、盲派精验、四档总评与三层冲突协议） |
| **合婚选读** | [02-marriage-palace-archetypes.md](./references/02-marriage-palace-archetypes.md) | 合婚模式 |
| **合伙选读** | [03-partnership-roles-risks.md](./references/03-partnership-roles-risks.md) | 合伙模式 |

---

## 三、外显输出结构（逐字冻结 5 个 `###` 标题，严禁增删或改名）

> **默认交付离线交互 HTML 命书（必须逐字沿用以下 5 个 `###` 标题，禁用多余 `##`）**：
> - 除非用户明确要求“纯文字 / 仅在对话输出 / 不要文件”或当前环境无终端/文件系统，**默认直接运行 `export_html.py --strict` 生成离线交互 HTML 合盘命书**，输出至工作区 `./命书输出/`（严禁写入插件目录）。
> - 对话回复中仅呈现 **4–6 行核心摘要（总评档位 + 供需对称性 + 关键冲突提示）+ HTML 命书可点击 `file:///` 链接**，不整篇刷屏正文（无终端或用户要求纯文字时再完整贴出 Markdown）；若用户要求 Word 版，再调用 `export_docx.py --strict`。
> `python -B ./scripts/export_html.py --skill bazi-synastry-pro --json synastry.json --input report.md --output ./命书输出/命书-Pro专业合盘.html --strict`
> `python -B ./scripts/export_docx.py --skill bazi-synastry-pro --input report.md --output ./命书输出/合盘评注.docx --strict`

### 双盘铁证与边界
≤4 行表列出四柱/三柱、日主阴阳、月令气候与湿燥土、宫位藏干及 `alerts`（含缺时辰/临界提示）。

### 单盘接口直断
甲、乙各一段：合婚直定夫妻宫三维矩阵与“顺取财官 / 另寻体用”；合伙直定提纲、病药与天然职能盲区。

### 四维交互与大运同频
生态气候互补、双向供需校验（甲→乙 / 乙→甲分开断）、宫位/角色对接及跨盘优先碰撞；具备完整生辰时附同频期/落差期/双触发年份。

### 总评定性与三层冲突直断
四档主判 + 供需对称性一句；2–4 条冲突严格按 `命理机制 → 现实高频雷区 → 可落地缓冲/协议` 浓缩输出。

### 总论收束
一句话精准收尾。
