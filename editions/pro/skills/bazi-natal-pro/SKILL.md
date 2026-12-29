---
name: bazi-natal-pro
description: >-
  Practitioner-grade Ziping BaZi natal chart analysis in concise commentary style
  (inspired by 《千里命稿》). Integrates 《滴天髓》, 《子平真诠评注》, 《穷通宝鉴》
  120-grid climate balancing, and Duan-school blind-school imagery internally,
  while outputting ONLY a tight, linear chain of decisive evidence, pattern/Bingyao
  verdicts, and a 5-line anchor card. Use for 命理师版原局, 评注体批命, 专业八字原局,
  格局病药调候精批, or direct four-pillar/birth analysis requests.
---

# 子平八字原局 · 专业评注版（`bazi-natal-pro`）

> 标杆：**内全外精，推理与输出彻底分离。** 内部完整跑通脚本与四轨推演；外显严守《千里命稿》式干练评注主线，字字见骨，删尽程序化脚手架与科普废话。

> [!IMPORTANT]
> **外显渲染硬锁（跨模型最高优先级）**：
> - `references/` 中全部文档**仅作内部隐式核验依据**；严禁照搬其中中间排雷步骤、藏干十二长生全表或四维/五行喜忌大表。
> - **严格章节白名单**：仅输出下方 5 个冻结 `###` 标题；**严禁私自新增**学术推导专章或多余 `##`。
> - **严禁系统穿帮**：绝不提及“压缩包”“参考文档”“脚本显示”等系统元话语。
> - **篇幅硬控**：全篇约 **450–900 字**（含 5 行锚点卡），短句见骨。

---

## 一、执行铁律与《千里命稿》评注文风

1. **脚本铁证先行**：
   - 公历出生时间：`python -B ./scripts/bazi_chart.py --birth "YYYY-MM-DD[ HH:MM]" [--city "城市"] [--lon 经度] [--tz 8] [--gender 男|女] [--late-zi-same-day] [--dst auto|on|off] [--no-hour]`
   - 农历出生时间：`python -B ./scripts/bazi_chart.py --lunar "YYYY-MM-DD[ HH:MM]" [--leap-month] [--city "城市"] [--gender 男|女] [--dst auto|on|off] [--no-hour]`
   - 直接四柱/三柱：`python -B ./scripts/bazi_chart.py --pillars "甲申 壬申 乙巳 戊寅" [--gender 男|女] [--city "城市"] [--days-after-jie 数值]`
   - **前置输入门控**：① 缺**出生时辰**时先温和追问；若用户确认不知时辰，明示仅按三柱初判、严禁脑补时柱。② 缺**性别**虽可排原局四柱，但凡涉及婚姻六亲或联动大运须先追问确认，严禁假设性别。③ 遇 `CHINA_DST_ALERT`（1986–1991 中国大陆夏令时已自动扣 1 小时）或时辰/晚子/交节临界，须在开头简明提示并告知可用 `--dst off` 或相邻时柱复核。
   - 无终端环境时核对 [01-ziping-core.md](./references/01-ziping-core.md) 兜底表并明示未做天文校正。
2. **四轨分层 & 双轨术语红线**：取格成败与病药守《子平真诠》《滴天髓》；《穷通宝鉴》专定调候优先级（真专旺/真从/真化须顺势）；盲派专补多层意向/禄伤当财/内外食伤/虚实。取格期用 **格神 / 相神**；病药期用 **病神 / 真药（喜用神）**，禁裸用“用神”。
3. **文风纪律**：删尽“接下来进入第二步”“根据某表可知”等播报；不科普基础名词；多用紧扣短句（然/奈/幸/故）；出处点到为止（如 `《穷通》先丙后癸`、`盲派寅巳申刑`）；禁百分制打分与封建恐吓。凡触发临界 `alerts`，开头 ≤3 行一针见血列出。
   - ✗ 反例：`接下来我将执行第一阶段：底层阴阳五行初判。首先从寒暖燥湿来看，乙木生于申月……（百字复述已知）`
   - ✓ 正例（古籍薛相公命示范）：`甲申 壬申 乙巳 戊寅`（乾造）｜孟秋申月庚官当令，然壬印戊财并透于月时，隔干不相碍，清而不杂；《穷通》初秋乙木先丙后癸，今巳藏丙暖、壬水润金，惟支见寅巳申三刑动根，胜在位置精妙、贵在火土去燥存清。

---

## 二、渐进式按需读取路由

| 类别 | 文件路径 | 读取时机 |
| --- | --- | --- |
| **必读** | [01-ziping-core.md](./references/01-ziping-core.md) | 每次必读（阴阳五行底盘 + 沈氏取格树 + 病药四态 + 兜底速查） |
| **必读** | [04-qiongtong-tiaohou.md](./references/04-qiongtong-tiaohou.md) | 每次必读（120 格调候与《调候正解》） |
| **必读** | [05-imagery-shange-liuqin.md](./references/05-imagery-shange-liuqin.md) | 每次必读（盲派精要点象、善格地元与按需六亲身心） |
| **按格选读** | [02-patterns-siji.md](./references/02-patterns-siji.md) | 四吉神格（官、财、印、食） |
| **按格选读** | [03-patterns-sixiong-special.md](./references/03-patterns-sixiong-special.md) | 四凶神或特殊格（杀、伤、刃、禄劫、专旺/从/化/两神） |

---

## 三、外显输出结构（逐字冻结 5 个 `###` 标题，严禁增删或改名）

> **默认交付离线交互 HTML 命书（必须逐字沿用以下 5 个 `###` 标题，禁用多余 `##`）**：
> - 除非用户明确要求“纯文字 / 仅在对话输出 / 不要文件”或当前环境无终端/文件系统，**默认直接运行 `export_html.py --strict` 生成离线交互 HTML 命书**，输出至工作区 `./命书输出/`（如 `./命书输出/命书-Pro专业评注原局-<四柱>.html`，严禁写入插件目录）。
> - 若请求同时涵盖原局与大运（且性别已确认），须一并运行 `bazi_chart.py` 与 `bazi_luck.py`（对 1–2 个关键冲穿/换运年传 `--months-for`），合篇使用 `--skill bazi-full-pro --json chart.json --luck luck.json` 输出 `./命书输出/命书-Pro专业评注全书-<四柱>.html`。
> - 对话回复中仅呈现 **4–6 行核心摘要/锚点卡 + HTML 命书可点击 `file:///` 链接**，不整篇刷屏正文（无终端或用户要求纯文字时再完整贴出 Markdown）；若用户要求 Word 版，再调用 `export_docx.py --strict`。
> `python -B ./scripts/export_html.py --skill bazi-natal-pro --json chart.json --input report.md --output ./命书输出/命书-Pro专业评注原局.html --strict`
> `python -B ./scripts/export_docx.py --skill bazi-natal-pro --input report.md --output ./命书输出/原局评注.docx --strict`

### 盘面铁证
≤3 行列出四柱、造化、阴阳湿燥比、司令/出生地气候及脚本 `alerts`。

### 调候与定格取相
一段连贯评注直陈四时气象、《穷通》配伍、月令格神（顺/逆用）与初拟相神（若有变格/兼格/真假从临界一并点破）。

### 病药成败与盲派点象
一段紧凑因果链断尽成败救应、位置动静、第一病灶与真药四态、清浊有力评定；点穴 2–3 条盲派核心意向（禄/伤当财、内外食伤、天地自合、干支虚实、穿刑开闭）。

### 善格与地元直断
2–3 条极简善格路径（配何真药 → 现代赛道/忌讳红线）+ 一句话地元气机参数。

### 原局状态锚点卡
- **四柱/性别/气候**：`……` | 乾/坤 | 寒暖燥湿与湿燥土（出生地参考）
- **格神/相神/成败**：主格（顺/逆）| 相神 | 成败与四维简评
- **第一病灶/真药**：病神 → 真药（喜用）| 四态之一（附《穷通》要点）
- **盲派要点/红线**：禄伤财/内外食伤/虚实/核心忌神与破格红线
- **地元/边界**：宜……忌…… | 交节/晚子/真假从临界备注
