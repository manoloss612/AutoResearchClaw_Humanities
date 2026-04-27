# AutoResearchClaw Humanities

AutoResearchClaw Humanities 是一个面向中文人文社科论文写作的自动化研究流水线。当前版本默认服务文学、哲学、翻译学等论文写作场景，重点不再是实验、代码生成和指标比较，而是围绕研究问题、文献材料、理论框架、文本证据、论证结构、同行评审和 rebuttal 修订形成可投稿论文终稿。

项目仍保留旧理工科流水线作为 `legacy_stem` 模式，但默认入口已经切换为人文社科写作模式。

## 核心功能

- 为每篇论文创建独立项目目录，资料和输出互不混淆。
- 读取本地一手文本、PDF、BibTeX、RIS、CSV/TSV 笔记、Zotero/CSL JSON 导出。
- 复用开放学术检索接口获取文献元数据。
- 支持 Browser Use 检索导出结果接入，适合 CNKI、万方、Google Scholar、JSTOR 等网页检索场景。
- 生成中文研究论文的研究问题、文献综述、理论框架、论证图、细读分析、论文初稿。
- 进行论证质检，检查引用、文本证据和无证据断言。
- 至少三位审稿人模拟 peer review。
- 根据审稿意见生成 rebuttal 和修订稿。
- 导出可投稿终稿、GB/T 7714 风格参考文献和证据索引。

## 安装

```powershell
cd F:\AutoResearchClaw-0.3.1
python -m pip install -e .[dev]
```

如果只运行基础功能，至少需要：

```powershell
python -m pip install pyyaml rich pytest
```

## 快速开始

### 1. 创建一篇论文项目

每篇论文建议单独创建一个项目目录：

```powershell
python -m researchclaw init-project `
  --slug godot-binary-structure `
  --topic "《等待戈多》中的二元结构"
```

这会创建：

```text
projects/
  godot-binary-structure/
    config.yaml
    materials/
      primary_texts/
      pdfs/
      bibtex/
      ris/
      notes/
      browser_exports/
    artifacts/
    README.md
```

### 2. 放入研究资料

把当前论文相关资料放到该论文项目下：

```text
projects/godot-binary-structure/materials/
  primary_texts/      # 原典、译文、摘录、TXT/MD
  pdfs/               # 已下载 PDF
  bibtex/             # BibTeX 导出
  ris/                # RIS / EndNote 导出
  notes/              # CSV/TSV 阅读笔记、摘录表
  browser_exports/    # Browser Use 检索导出结果
```

项目配置中的资料入口在：

```yaml
humanities:
  local_sources:
    paths:
      - "materials/primary_texts"
      - "materials/pdfs"
      - "materials/bibtex"
      - "materials/ris"
      - "materials/notes"
      - "materials/browser_exports"
    extract_level: "metadata_excerpt"
```

### 3. 配置模型

编辑 `projects/<slug>/config.yaml`：

```yaml
llm:
  provider: "openai-compatible"
  base_url: "https://api.openai.com/v1"
  api_key_env: "OPENAI_API_KEY"
  primary_model: "gpt-4o"
```

设置环境变量：

```powershell
$env:OPENAI_API_KEY="sk-..."
```

### 4. 运行论文流水线

```powershell
python -m researchclaw run `
  --config projects/godot-binary-structure/config.yaml `
  --output projects/godot-binary-structure/artifacts
```

调试时可以跳过模型预检：

```powershell
python -m researchclaw run `
  --config projects/godot-binary-structure/config.yaml `
  --output projects/godot-binary-structure/artifacts `
  --skip-preflight
```

## 17 阶段人文社科流水线

默认 `research_mode: humanities` 会运行以下阶段：

1. `TOPIC_INIT`：选题与写作目标确认
2. `RESEARCH_QUESTION`：研究问题与中心论点雏形
3. `MATERIAL_INTAKE`：一手文本、译本、语料、概念材料摄取
4. `LITERATURE_STRATEGY`：中外文文献检索策略
5. `LITERATURE_COLLECT`：本地资料、开放检索、Browser Use 导出汇总
6. `LITERATURE_SCREEN`：相关性、权威性、可用性筛选
7. `EVIDENCE_EXTRACT`：元数据、摘要、关键词、可引用摘录
8. `LITERATURE_REVIEW`：研究史与问题谱系综述
9. `THEORY_FRAME`：理论框架、核心概念、方法路径
10. `ARGUMENT_BLUEPRINT`：中心论点、分论点、证据映射
11. `CLOSE_READING`：文本细读、概念分析或译本比较
12. `PAPER_OUTLINE`：中文研究论文大纲
13. `PAPER_DRAFT`：完整论文初稿
14. `ARGUMENT_REVIEW`：论证、引用、文本证据质检
15. `PEER_REVIEW`：至少三位审稿人审核初稿并提出修改意见
16. `REBUTTAL`：根据审稿意见生成 rebuttal 和修订稿
17. `PAPER_REVISION_EXPORT`：形成可投稿终稿并导出参考文献和证据索引

## 输出产物

运行后，主要输出在论文项目的 `artifacts/` 中。关键文件包括：

```text
stage-13/paper_draft.md
stage-14/argument_review.json
stage-15/peer_reviews.md
stage-16/rebuttal.md
stage-16/paper_revised.md
stage-17/paper_final.md
stage-17/references_gbt7714.md
stage-17/evidence_index.jsonl
pipeline_summary.json
checkpoint.json
```

其中：

- `paper_draft.md` 是论文初稿。
- `peer_reviews.md` 是三位审稿人的意见。
- `rebuttal.md` 是逐条回应和修改说明。
- `paper_revised.md` 是根据审稿意见生成的修订稿。
- `paper_final.md` 是可投稿终稿。
- `references_gbt7714.md` 是 GB/T 7714 风格参考文献草稿。
- `evidence_index.jsonl` 是证据卡索引。

## 本地资料格式

当前支持：

- `.txt` / `.md`：作为一手文本或摘录读取。
- `.csv` / `.tsv`：读取题名、作者、年份、摘要、关键词、摘录、页码等列。
- `.bib`：读取 BibTeX，并保留 cite key。
- `.ris` / `.enw`：读取 RIS / EndNote 导出。
- `.json` / `.csljson`：读取 Zotero / CSL JSON。
- `.pdf`：当前优先尝试文本摘录；无法解析时降级为元数据记录。

建议 CSV/TSV 笔记使用这些列名：

```csv
title,author,year,venue,abstract,keywords,excerpt,page,topic,argument
```

中文列名也可使用：

```csv
题名,作者,年份,来源,摘要,关键词,摘录,页码,主题,论证提示
```

## Browser Use 文献检索

Browser Use 适合处理网页型数据库和需要登录态/VPN 的检索场景，例如：

- Google Scholar
- CNKI
- 万方
- 维普
- JSTOR
- Project MUSE

配置入口：

```yaml
humanities:
  browser_search:
    enabled: true
    sources:
      - "google_scholar"
      - "cnki"
      - "wanfang"
      - "jstor"
    download_pdfs: false
    export_citations: true
    max_results_per_source: 20
    output_dir: "materials/browser_exports"
```

运行到 `LITERATURE_COLLECT` 阶段时，系统会在：

```text
materials/browser_exports/browser_search_tasks.json
```

写出浏览器检索任务。你可以用 Browser Use 根据这些任务打开网页、检索、导出结果，然后把导出的 `.jsonl` / `.json` / `.csv` / `.tsv` 放回：

```text
materials/browser_exports/
```

导出记录建议包含：

```json
{
  "title": "论文题名",
  "authors": ["作者一", "作者二"],
  "year": "2024",
  "venue": "期刊或会议",
  "url": "https://example.invalid/paper",
  "source": "cnki",
  "abstract": "摘要",
  "cite_key": "author2024title"
}
```

下一次运行 `LITERATURE_COLLECT` 时，这些 Browser Use 导出结果会被合并进 `sources.jsonl`。

## 用 OpenClaw、Claude Code 或 Codex 驱动

本项目可以由 OpenClaw、Claude Code、Codex 等 agent 驱动。推荐先把它们作为“项目操作者”使用，等本地 ACP 环境稳定后，再切换为 pipeline 的 LLM 后端。

### 方式一：作为外部操作者

这是最稳的方式。Agent 负责读取 README、创建论文项目、整理资料、修改配置、运行命令并检查输出。

示例命令：

```powershell
python -m researchclaw init-project `
  --slug translation-subjectivity `
  --topic "文学翻译中的译者主体性"
```

```powershell
python -m researchclaw run `
  --config projects/translation-subjectivity/config.yaml `
  --output projects/translation-subjectivity/artifacts
```

这种模式下，OpenClaw、Claude Code 或 Codex 不需要成为模型后端；它们只是帮助你操作同一个项目目录。

### 方式二：作为 ACP 模型后端

如果你的本地环境已经安装并配置好 ACP/acpx，可以把 Claude Code、Codex、Gemini CLI 等作为 pipeline 的 LLM 后端。

在项目配置中设置：

```yaml
llm:
  provider: "acp"
  acp:
    agent: "claude"   # 也可以是 codex / gemini / opencode 等
    cwd: "."
    session_name: "researchclaw"
    timeout_sec: 1800
```

使用 Codex 时可改为：

```yaml
llm:
  provider: "acp"
  acp:
    agent: "codex"
    cwd: "."
    session_name: "researchclaw"
    timeout_sec: 1800
```

这时 humanities pipeline 的各个阶段会把写作任务交给本地 agent 后端，例如研究问题生成、文献综述、理论框架、论文初稿、peer review、rebuttal 和终稿修订。

### OpenClaw 集成建议

OpenClaw 更适合做项目级入口：它可以创建项目、读取资料目录、运行 pipeline、检查 `artifacts/` 输出，并在需要时协助 Browser Use 检索。

保留默认配置即可：

```yaml
openclaw_bridge:
  use_cron: false
  use_message: false
  use_memory: false
  use_sessions_spawn: false
  use_web_fetch: false
  use_browser: false
```

如果后续要让 OpenClaw 更深度接管定时任务、消息通知、浏览器检索或跨会话记忆，再逐项打开这些能力。

## 多论文资料管理

推荐规则：一篇论文一个 `projects/<slug>/`。

```text
projects/
  godot-binary-structure/
    config.yaml
    materials/
    artifacts/

  translation-subjectivity/
    config.yaml
    materials/
    artifacts/
```

公共理论文献可以放在共享库：

```text
shared_library/
  theory/
  translation_studies/
  philosophy/
```

然后在某篇论文的 `config.yaml` 中同时引用项目资料和共享资料：

```yaml
humanities:
  local_sources:
    paths:
      - "materials"
      - "../../shared_library/theory"
      - "../../shared_library/translation_studies"
```

## 常用命令

校验配置：

```powershell
python -m researchclaw validate `
  --config projects/godot-binary-structure/config.yaml `
  --no-check-paths
```

从指定阶段继续：

```powershell
python -m researchclaw run `
  --config projects/godot-binary-structure/config.yaml `
  --output projects/godot-binary-structure/artifacts `
  --from-stage PEER_REVIEW
```

从 checkpoint 续跑：

```powershell
python -m researchclaw run `
  --config projects/godot-binary-structure/config.yaml `
  --output projects/godot-binary-structure/artifacts `
  --resume
```

## 旧理工科模式

旧的实验、代码生成、BenchmarkAgent、FigureAgent、Docker sandbox 等模块仍保留，但不再是默认流程。

如需使用旧流程，在配置中设置：

```yaml
research_mode: "legacy_stem"
```

## 开发验证

运行 humanities 相关测试：

```powershell
python -m pytest `
  tests/test_humanities_config.py `
  tests/test_humanities_ingest.py `
  tests/test_humanities_pipeline.py `
  tests/test_humanities_quality.py `
  tests/test_humanities_projects.py `
  tests/test_humanities_browser_search.py `
  -q
```

编译检查：

```powershell
python -m compileall researchclaw tests -q
```

## 目录说明

```text
researchclaw/
  humanities/
    browser_search/      # Browser Use 导出适配
    ingest/              # 本地资料摄取
    contracts.py         # 17 阶段 I/O 契约
    executor.py          # 阶段执行逻辑
    models.py            # SourceRecord / EvidenceCard / ArgumentNode
    projects.py          # 单论文项目脚手架
    quality.py           # 论证、引用、证据质检
    runner.py            # checkpoint / heartbeat / summary
    stages.py            # 17 阶段枚举

prompts.humanities.zh-CN.yaml
config.researchclaw.example.yaml
```

## 当前边界

- PDF 解析目前是轻量级实现；扫描版 PDF 和复杂版式需要后续 OCR/专用解析器增强。
- Browser Use 后端当前以“任务文件 + 导出文件”方式接入，不在普通 CLI 进程中直接控制浏览器。
- CNKI、万方、JSTOR 等付费库的账号、VPN、下载行为不硬编码进核心流程。
- GB/T 7714 参考文献当前是草稿级格式，投稿前仍建议人工核对。
