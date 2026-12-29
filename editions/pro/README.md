# 子平八字命理 · 专业评注版 (`bazi-ziping-pro` · v1.0.0)

面向命理研习者与实务者的 Antigravity 插件，立足 **四轨严格分层架构**：

- **格局与病药主干**：《子平真诠评注》 + 《滴天髓》（含《神峰通考》病药体系）
- **调候优先级补强**：《穷通宝鉴》120 格全表 + 段氏《调候正解》
- **取象与应期精算**：段建业盲派讲义（六冲七法、六合宾主、太岁反客为主、穿害与卯破午、伏吟墓库、干支虚实、禄伤当财、内外食伤、天地自合）
- **外显文风标杆**：民国韦千里《千里命稿》现代评注体——**内全外精，推理与输出彻底分离**

本插件不附带全局常驻 `rules/AGENTS.md`，纯渐进披露，非命理对话零上下文开销。默认直接生成 `--strict` 校验的**离线交互式 HTML 命书**（宣纸典籍风、`卷首 / 卷一 / 卷二` 五级排版、SVG 五行图与大运流年流月切换），亦可按需导出 `.docx` 或纯文字。

## 包含组件

| Skill | 职责 | 内置脚本（零第三方依赖） |
| :--- | :--- | :--- |
| `bazi-natal-pro` | 高密度评注体原局精批 + 紧凑 5 行原局状态锚点卡 | `bazi_core.py` · `bazi_chart.py` · `export_html.py` · `export_docx.py` |
| `bazi-luck-pro` | 大运成败变格、宾主穿害与流年/12流月应期精断 | `bazi_core.py` · `bazi_luck.py` · `export_html.py` · `export_docx.py` |
| `bazi-synastry-pro` | 合婚（夫妻宫三维矩阵）与合伙（三轴模型 + 四大雷区）直断 | `bazi_core.py` · `bazi_synastry.py` · `export_html.py` · `export_docx.py` |

## 安装与切换

- 将解压后的 `bazi-ziping-pro/` 放入 `~/.gemini/config/plugins/`（Windows：`%USERPROFILE%\.gemini\config\plugins\`）即可启用。
- 每个 `skills/bazi-*-pro/` 目录均 100% 自包含，也可单独复制给 Claude Code / Cursor / Codex 等支持 `SKILL.md` 的 Agent 使用。
- 请勿与大众版 `bazi-ziping-life` 同时启用，以免同名场景重叠触发；可在插件管理页一键切换。
