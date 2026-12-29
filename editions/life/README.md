# 子平八字命理 · 大众取象故事版 (`bazi-ziping-life` · v1.0.0)

面向零基础普通用户的 Antigravity 命理咨询插件。**内核 100% 遵循经典正宗理法**（《滴天髓》《子平真诠》《穷通宝鉴》与段氏盲派取象），**外显彻底告别晦涩黑话**：

- **白话为主 + 轻量括号锚点**：像懂你的理性朋友在聊天，只在关键判断旁用短括号保留一句出处。
- **六大人生切片全量实断**：原局默认落地 **性格情绪、学业思维、事业赛道、财运习性、亲密与六亲、身心作息（附非医疗声明）**。
- **第二人称平行人生故事**：把枯燥的“善格建议”写成 **2 个顺势剧本 + 1 个避坑切片**，一眼看清走对路与踩雷区的真实日常差异。

本插件不附带全局常驻 `rules/AGENTS.md`，纯渐进披露，非命理对话零上下文开销。默认直接生成 `--strict` 校验的**离线交互式 HTML 命书**（现代柔和卡片流、`卷首 / 卷一 / 卷二` 五级排版、SVG 五行图与大运流年流月切换），亦可按需导出 `.docx` 或纯文字。

## 包含组件

| Skill | 职责 | 内置脚本（零第三方依赖） |
| :--- | :--- | :--- |
| `bazi-natal-life` | 气象画像 + 六大人生切片 + 第二人称平行人生故事 + 个人命盘档案卡 | `bazi_core.py` · `bazi_chart.py` · `export_html.py` · `export_docx.py` |
| `bazi-luck-life` | 十年天气季节、近 3–5 年行动节奏（冲/攒/稳）、关键流月与环境微调 | `bazi_core.py` · `bazi_luck.py` · `export_html.py` · `export_docx.py` |
| `bazi-synastry-life` | 白话合婚（关系原型对位）与合伙（分工与避坑规则） | `bazi_core.py` · `bazi_synastry.py` · `export_html.py` · `export_docx.py` |

## 安装与切换

- 将解压后的 `bazi-ziping-life/` 放入 `~/.gemini/config/plugins/`（Windows：`%USERPROFILE%\.gemini\config\plugins\`）即可启用。
- 每个 `skills/bazi-*-life/` 目录均 100% 自包含，也可单独复制给 Claude Code / Cursor / Codex 等支持 `SKILL.md` 的 Agent 使用。
- 请勿与专业评注版 `bazi-ziping-pro` 同时启用，以免同名场景重叠触发；可在插件管理页一键切换。
