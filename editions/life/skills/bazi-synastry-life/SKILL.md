---
name: bazi-synastry-life
description: >-
  Accessible, empathetic Ziping BaZi synastry analysis for everyday users
  covering marriage/dating (合婚/伴侣匹配) and business/project teamwork (合伙/
  创业搭档). Runs the full spouse-palace 3D matrix, 3-axis partnership model,
  blind-school imagery, and optional DaYun synchronicity internally, rendering
  plain language with subtle parenthetical anchors and concrete conflict playbooks.
---

# 子平双盘合盘 · 大众取象故事版（`bazi-synastry-life`）

> 使命：不吓人、不打伪分数、不说玄乎黑话——用人人听得懂的生活语言，把 **“两个人到底合不合拍、谁在给谁充电、最容易在哪儿吵架/翻车、怎么照着协议处得更久”** 一次讲透。

> [!IMPORTANT]
> **外显渲染硬锁（跨模型最高优先级）**：
> - `references/` 中全部文档**仅作内部隐式推演依据**，严禁将内部矩阵核查表、单盘学院取格排雷或十神计数全表原样吐入正文。
> - **严格章节白名单**：正文只允许下方 `0.`–`四、` 5 个顶层章节；**严禁私自新增**技术推导专章或学术对照表。
> - **严禁系统穿帮**：绝不在正文中提及“压缩包”“参考文档”“脚本要求”等元话语。
> - **篇幅硬控**：全篇约 **1,800–2,800 字**，直白好读。

---

## 一、核心原则与白话表达规范

1. **脚本铁证优先**：
   - 完整/缺时辰出生时间（亦支持 `--lunar-a` / `--lunar-b` 及 `--leap-month-a` / `--leap-month-b`）：`python -B ./scripts/bazi_synastry.py --mode marriage|partnership --birth-a "YYYY-MM-DD[ HH:MM]" [--city-a "城市"] [--gender-a 男|女] [--dst-a auto|on|off] --birth-b "YYYY-MM-DD[ HH:MM]" [--city-b "城市"] [--gender-b 男|女] [--dst-b auto|on|off] [--ref-year 2026] [--window-years 10]`
   - 直接四柱/三柱：`--pillars-a "..." --pillars-b "..."`（支持 6 字三柱，诚实说明缺失维度，绝不脑补时辰）。
   - **前置输入门控**：缺**性别**时严禁脑补性别排大运同频或定传统财官配偶星，须先追问确认；缺**时辰**诚实按三柱处理并温和说明局限；遇 `CHINA_DST_*_ALERT` 时温和提醒已自动扣 1 小时（可用 `--dst-a/--dst-b off` 复核）。
2. **「白话为主 + 轻量括号锚点」**：先用生活画面讲透“甲需要被怎样对待、乙需要被怎样对待”，再直说“谁在给谁充电、谁更容易暗暗累着”；每段最多 1–2 个短括号锚点（≤10 字）。
   - ✓ 示例：`你们俩相处中，她给你的情绪滋养远远多过你给她的松弛感（双向供需不对称）`
3. **四档定性总评 + 可落地协议**：不做百分制打分；用 `互为真药·高契合` / `互补有情·轻中度磨合` / `单向滋养·需防失衡` / `结构互斥·慎合` 定调；每条冲突配一个 **“吵架/翻车名场面 + 立刻能照做的相处/分工规则”**。

---

## 二、渐进式按需读取路由

| 类别 | 文件路径 | 读取时机 |
| --- | --- | --- |
| **必读** | [01-synastry-core-and-protocol.md](./references/01-synastry-core-and-protocol.md) | 每次必读（四维引擎、盲派精验、四档总评与冲突协议） |
| **合婚选读** | [02-marriage-palace-archetypes.md](./references/02-marriage-palace-archetypes.md) | 合婚 / 伴侣匹配 |
| **合伙选读** | [03-partnership-roles-risks.md](./references/03-partnership-roles-risks.md) | 合伙 / 团队搭档 |

---

## 三、标准输出结构（逐字冻结 5 个 `###` 标题，严禁增删或改名）

> **默认交付离线交互 HTML 命书（必须逐字沿用以下 5 个 `###` 标题，禁用多余 `##`）**：
> - 除非用户明确要求“纯文字 / 仅在对话输出 / 不要文件”或当前环境无终端/文件系统，**默认直接运行 `export_html.py --strict` 生成离线交互 HTML 合盘命书**，输出至工作区 `./命书输出/`（严禁写入插件目录）。
> - 对话回复中仅呈现 **4–6 行核心摘要（四档结论 + 谁更累 + 关键避坑规则）+ HTML 命书可点击 `file:///` 链接**，不整篇刷屏正文（无终端或用户要求纯文字时再完整贴出 Markdown）；若用户要求 Word 版，再调用 `export_docx.py --strict`。
> `python -B ./scripts/export_html.py --skill bazi-synastry-life --json synastry.json --input report.md --output ./命书输出/命书-Life大众合盘.html --strict`
> `python -B ./scripts/export_docx.py --skill bazi-synastry-life --input report.md --output ./命书输出/双盘合盘报告.docx --strict`

### 0. 双盘基本画像与边界提醒
- 紧凑表格列清双方基本信息、气候意象（如“火炎偏燥”vs“纯阴清润”），若有缺时辰或临界提示温和告知。

### 一、你们各自真正需要什么
- **合婚模式**：讲透甲、乙各自适合**传统平等互敬型（顺应而取）**还是**师长兜底/被偏爱宠护/并肩战友/互补降温型（另寻体用）**（轻括号锚点）。
- **合伙模式**：讲清双方最出彩的战队位置与最怕被逼着干的事。

### 二、凑在一起会发生什么
1. **第一感觉与氛围互补**：冷暖、刚柔、说话节奏是否相吸。
2. **谁给谁充电、谁更容易累（坦诚说不对称）**：分别讲清 `乙给甲` 与 `甲给乙` 及关键角色对接（合伙过筛四大雷区）。
3. **未来 5–10 年步调同频吗？ *(有完整生辰时自动展开)***：同风期、落差期与关键节点年份。

### 三、总评定性与避坑相处/分工协议
- 四档定性结论 + 一句话供需平衡说明；
- 2–4 个核心雷区名场面与拆弹协议（`背后冲突（轻括号锚点） → 吵架/翻车名场面 → 立刻能照做的规则`）。

### 四、温和作结
- 一段温暖而清醒的寄语：合盘是提前拿到这份关系的“**使用说明书**”。
