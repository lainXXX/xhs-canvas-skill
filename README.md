# Markdown Card Writer Skill (小红书风格排版卡片生成与排版 Linter)

这是一个专为大语言模型（Claude Code, GPT-4, Cursor, DeepSeek）以及内容创作者设计的 **Markdown 卡片生成与排版优化 Skill (AI 能力外挂)**。

它能完美指导 AI 如何在极其有限的物理像素高度和安全边界内，创作出既符合美学视觉、又绝对不溢出/截断的高保真卡片级 Markdown 段落。

---

## 📂 目录结构 (Directory Layout)

```
card-writer/
├── SKILL.md                  # Main AI Skill (AI 核心行为、工作流、排版知觉及自检规范)
├── README.md                 # Human Doc (本说明文档)
├── references/               # 7 种独立主题风格的微观创作指南与极致卡片案例
│   ├── academic.md           # 学术科普风
│   ├── book.md               # 经典纸质书
│   ├── bookmac.md            # 书卷窗口
│   ├── macbook.md            # MacBook 桌面
│   ├── note.md               # 标签化笔记
│   ├── tech.md               # 极客科技风
│   └── text.md               # 极简文字
└── scripts/                  # 卡片工具脚本库
    ├── batch_render_export.py  # 批量渲染 & PNG 导出
    └── card_ast/               # 排版引擎核心库
```

---

## 🛠️ 如何使用这套 Skill 外挂

### 1. 导入到 Claude Code (CLId)
将本目录放入你的项目根目录或全局技能配置中，Claude 会在检索到 "card", "小红书", "卡片排版" 等关键词时自动触发 `card-writer/SKILL.md`，化身排版大师。

### 2. 导入到 Cursor / Claude.ai (Custom Instructions)
将 `SKILL.md` 的内容直接复制到你的 **Cursor System Prompt / Settings -> Rules for AI** 中，或者在 Claude.ai 网页版对话中直接上传该文档，命令它遵循其规定的闭环验证流程。

---

## 💻 脚本工具 (Scripts)

### 批量渲染所有模板组合

```bash
python3 scripts/batch_render_export.py
```

输出 HTML 和 1080×1440 PNG 到 `scripts/batch_pngs/`。

---

## 🌟 7 种内置排版风格定位一览

| 模板 ID | 主题名称 | 最佳文字承载密度上限 | 推荐场景 |
| :--- | :--- | :--- | :--- |
| **academic** | Academic 学术风 | **中等** (约 150 字) | 深度分析、严谨学术、理论科普 |
| **tech** | Tech 科技风 | **较高** (约 160 字) | 极客终端、代码配置、路径指令 |
| **book** | Book 纸质书 | **中等** (约 140 字) | 文学哲思、古典散文、细腻语录 |
| **bookmac** | Bookmac 书卷窗口 | **紧凑** (约 110 字) | 人文黑客期刊、独立开发周报 |
| **macbook** | MacBook | **紧凑** (约 110 字) | 独立软件推荐、高效生产力命令 |
| **note** | Note 笔记 | **中等** (约 150 字) | 结构化笔记、核心大纲、概念解析 |
| **text** | Text 极简文字 | **中等** (约 120 字) | 禅意留白、日式极简语录、散文大白话 |
