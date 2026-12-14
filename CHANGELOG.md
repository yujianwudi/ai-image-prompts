# 变更记录

## 2026-12-14

### 审计后改进

- 新增可离线搜索、筛选、收藏和临时改词的单文件手册《镜头笔记》，四张旧图仅作参考。
- 保持全部 44 个 ID，新增极简版，三档正文同步到 Markdown 和 JSON。解决多莉的饼干与奶油冲突，按角色和场景选择修正词。
- 支持标签别名、角色识别点、全半角与交集筛选；列表支持 JSON，严格画幅和近似画幅分别校验。
- 批量导出用摘要清单保护手写文件；评分日志可校验后追加、保留上版备份、追溯正文及图片。实测统计排除草稿和示例。

### 角色与场景扩充

- 保留原 15 个 ID，新增流萤和六组实拍场景，形成 4 位角色 × 11 种用途的 44 条组合。
- 加入 4:3 横图校验，分开标注严格与近似 9:16；比例修正建议随目标模板变化。
- 增加关键词交集搜索、单段简版、纯文本源 `prompts.json`、六场景对照表及 5 条局部修正规则。
- 对照六个案例来源，未引入第三方提示词原文或私人照片；仪表盘将示例分数与实测结果区分。

## 2026-06-10

### Added

- 标签 taxonomy schema 和校验器新增未知字段、版本日期格式、分类 slug、空白文本与重复 alias 检查，进一步防止 tags 受控词表漂移。
- Prompt 文本质量规则 schema 和校验器新增 `$schema` 常量、日期前缀版本 slug、未知字段、空白字符串与重复词条检查，避免预检规则自身漂移。
- 预览图 manifest schema 和同步工具新增 `$schema` 常量、日期前缀版本 slug、未知字段、空白文案、重复图片、Prompt Pack 引用和 `public_safe=true` 检查，避免 README 公开预览区漂移。
- Prompt Pack 核心配置 schema 和校验器新增 `$schema` 常量、日期前缀版本 slug、未知字段、非空白文本、列表去重与 `api_profile` 未知字段检查，避免根配置草稿字段或重复项污染自动导出。
- 仓库质量检查现在会自检 `配置/prompt_packs.schema.json` 的 `$schema` 常量、版本格式、非空白文本、列表去重、additionalProperties 和 slug 约束，避免 schema 自身退化。
- 全量 JSON bundle schema 现在由 `工具/build_prompt_pack.py --all` 自动导出，并在质量门禁中与生成器结果比对同步；schema 也新增非空白文本、slug propertyNames 和列表去重约束。
- API 请求 JSONL schema 和校验器新增未知字段、非空白 title/prompt、tags 去重与 tags 同步检查，减少批量请求草稿在脚本读取时才暴露的数据问题。
- 失败修正词库 schema 和校验器新增未知字段、非空白文本与 applies_to / detect_terms / must_include 去重检查，避免草稿字段、空白修正词或重复识别线索污染修正建议。
- 结构化出图评分校验器新增未知顶层/记录字段检查，并要求评分记录 `id` 与 schema 一样使用小写 slug，避免草稿字段或不稳定 ID 混入评估数据。
- 结构化出图评分 schema 和校验器新增空白字符串检查，`version`、`description`、`issues`、`next_action` 和 `notes` 必须包含非空白字符。
- 结构化出图评分 schema 和校验器新增 issues / notes 空文本检查，避免问题记录或备注字段被空字符串污染。
- 结构化出图评分校验现在会验证 `date` 是真实日历日期，评分骨架 CLI 也会在输出前拦截无效日期。
- `工具/new_output_evaluation.py` 现在会在输出前复用结构化评分校验器，直接拦截非图片 `image_file` 等无效评分骨架，并保证 Windows 管道下的错误输出为 UTF-8。
- 结构化出图评分校验和 schema 新增 `image_file` 图片后缀约束，只允许 jpg/jpeg/png/webp，避免把 README 或其他非图片文件误登记为评分图片。
- 失败修正建议现在只为 `edit` / `regenerate` / `reject` 评分记录输出待修提示，避免 `keep` 记录被误当成仍需修正。
- 结构化出图评分 schema、校验器和评分骨架工具新增 `failure_ids` 去重检查，避免同一失败类型在汇总与修正建议中被重复统计。
- Prompt Pack 配置和 schema 新增角色/模板/Pack ID 小写 slug 校验，防止生成文件名、JSONL 记录和配置引用漂移。
- 质量门禁新增预览图 manifest 与 README 展示顺序/重复检查，避免公开预览区加图时出现重复或排序漂移。
- README 预览图新增与 manifest caption 对齐的 `alt` 文本，质量门禁和单元测试会阻止预览图展示文案漂移。
- Prompt Pack 模板新增 `api_profile`，把 `gpt-image-2` 推荐 `model`、`size`、`quality`、`output_format`、`output_compression` 和 `background` 与每类输出绑定；Markdown、JSON bundle、CSV 索引和单元测试同步导出/校验。
- 新增 `工具/build_prompt_pack.py --format api-json` 和 `生成提示词/prompt_packs.api_requests.jsonl`，可导出单条或批量 `gpt-image-2` 请求 payload 草稿。
- 新增 `生成提示词/prompt_packs.api_requests.schema.json` 和 `工具/validate_api_requests.py`，把 API 请求 JSONL 的行结构与同步校验独立出来。
- 新增 `工具/suggest_failure_fixes.py` 和 `评估/失败修正建议.md`，可把出图评分记录里的 `failure_ids` 自动转换为可复制修正提示词。
- 新增 `模板/06-gpt-image-2官方规格自检清单.md` 和 `工具/validate_gpt_image2_parameters.py`，把 OpenAI `gpt-image-2` 推荐尺寸档位、9:16 接近度和 API 参数避坑做成可复制清单与本地校验入口。
- 新增 `配置/tag_taxonomy.json` 和 `配置/tag_taxonomy.schema.json`，把 Prompt Pack 模板 tags 变成受控词表，防止 `商业海报` / `商业海报图` 这类同义词漂移。
- 自动导出新增 `生成提示词/标签覆盖矩阵.md`，展示每个正式 tag 覆盖了哪些模板、角色和 Prompt Pack。
- 新增 `工具/new_output_evaluation.py`，可按 Prompt Pack 和图片路径生成结构化出图评分 JSON 骨架，并校验 `failure_ids` 是否存在。
- 新增 `工具/build_project_dashboard.py` 和 `评估/项目仪表盘.md`，自动汇总角色、模板、Prompt Pack、tags、预览图、失败规则和评分记录数量。
- 结构化出图评分记录新增 `failure_ids`，可引用 `评估/failure_fix_lexicon.json` 中的失败类型，并在评分汇总中统计失败类型分布。
- 失败修正词库新增 `composition_ratio_mismatch`，用于记录 9:16 构图比例不符、横图或方图等问题。
- 自动导出新增 `生成提示词/标签索引.md`，按 tags 分组 Prompt Pack，方便人工查找。
- `工具/build_prompt_pack.py` 新增 `--tag`，可按精确 tag 查询 Prompt Pack。
- Prompt Pack 模板新增 `tags` 元数据，生成的 JSON bundle 和 CSV 索引会带上 tags，方便前端、脚本和表格按用途筛选。
- 新增结构化失败修正词库 `评估/failure_fix_lexicon.json` 和 `评估/failure_fix_lexicon.schema.json`，把常见出图失败类型、识别线索、修正词和下一步动作机器可读化。
- 新增 `工具/validate_failure_fix_lexicon.py`，用于校验失败修正词库并自动生成 `评估/失败修正词库.md`。
- 新增 `AGENTS.md`，记录 Codex / 自动化维护者的质量门禁、生成文件、gpt-image-2 参数、内容安全和 GitHub CI 检查规则。
- 新增 `授权与使用边界.md`，说明原创模板、第三方 IP、预览图和商用场景边界。
- `工具/build_prompt_pack.py` 新增 `--format json`，可输出带角色、模板和 prompt 的机器可读记录。
- `工具/build_prompt_pack.py --all` 现在会导出 `生成提示词/prompt_packs.generated.json` 全量 JSON bundle。
- 新增 `生成提示词/prompt_packs.generated.schema.json`，并为全量 JSON bundle 增加 `$schema`。
- 全量 JSON bundle 新增 `source_config_sha256` 和 `generator` 元数据，方便外部工具核对来源配置与生成入口。
- 自动导出新增 `生成提示词/prompt_packs.index.csv`，方便用表格筛选 Prompt Pack、角色和模板。
- 新增 `工具/run_quality_gate.py`，统一运行 Prompt Pack 校验、仓库质量检查和单元测试。
- 新增 `工具/lint_prompt_quality.py`、`评估/prompt_quality_rules.json` 和 `评估/Prompt文本质量审计报告.md`，用于生成前检查 Prompt 文本结构、安全、质量、模板意图、角色词和长度范围。
- Prompt 文本质量规则新增 `forbidden_terms`，防止 Midjourney / Stable Diffusion / LoRA 等平台参数或关键词风格混入 `gpt-image-2` Prompt Pack。
- 新增 `工具/validate_output_evaluations.py`、`评估/output_evaluations.example.json` 和 `评估/output_evaluations.schema.json`，用于结构化记录并校验出图评分。
- 新增 `工具/summarize_output_evaluations.py` 和 `评估/出图评分汇总.md`，用于汇总结构化出图评分记录。
- 新增 `工具/sync_preview_manifest.py`，可自动同步 README 预览图的宽高、比例和方向元数据。
- 新增 `工具/audit_character_prompts.py` 和 `评估/角色防串审计报告.md`，自动检查角色锚点、防串、安全约束和芙宁娜污染源防护。
- 新增 `预览图/README.md`、`预览图/manifest.json` 和 `预览图/manifest.schema.json`，记录公开预览图的角色、场景、Prompt Pack 和安全状态。
- 新增 `内容安全政策.md` 和 `SECURITY.md`，明确公开预览、Issue/PR 和 Prompt Pack 的安全规则。
- README 新增 CI、Prompt Pack、角色、模板、预览图数量和 JSON Schema 状态徽章。
- 新增 `.gitattributes` 和 `.editorconfig`，统一文本换行、编码和缩进规则。
- 新增 Pull Request 模板，提醒安全约束、Prompt Pack 导出和本地验证。
- 新增 GitHub Issue 模板：角色提示词、模板优化、出图问题反馈。
- 新增 `配置/prompt_packs.schema.json`，为 Prompt Pack 配置提供 JSON Schema。
- 补齐三位角色 × 五类输出类型的 Prompt Pack，共 15 个自动组合提示词。
- 新增 `生成提示词/覆盖矩阵.md`，展示角色与输出类型覆盖情况。
- 新增 `tests/test_prompt_pack_tools.py`，覆盖 Prompt Pack 配置、渲染、批量导出和 CLI。
- `工具/build_prompt_pack.py` 新增 `--all` 批量导出能力。
- 新增 `生成提示词/`，保存由 Prompt Pack 自动导出的可复制 Markdown 提示词。
- 新增 Prompt Pack 自动组合示例文档。
- 新增 `工具/build_prompt_pack.py`，支持列出、校验和输出可复制提示词。
- 新增 `配置/prompt_packs.json`，把角色锚点、模板字段和组合案例做成机器可读 Prompt Pack。
- 新增 GitHub Actions 工作流，push / pull request 时自动运行仓库质量检查。
- 新增 `工具/check_prompt_repo.py`，可本地检查仓库结构、链接、角色约束和参考仓库追踪。
- 新增仓库质量门禁文档，用于约束目录、链接、预览图和角色安全规则。
- 新增封面缩略图、长图教程/Slides、地图导览三类内容包装模板。
- 新增 Prompt as Code 字段化模板，用于固定任务类型、主体锁定、版式、文字策略和防串约束。
- 新增 `角色/` 与 `模板/` 两类目录结构。
- 新增 `示例/`、`评估/`、`预览图/` 交付目录。
- 新增 `参考仓库/` 和 `工具/`，用于持续追踪外部 awesome-gpt-image-2 仓库。
- 新增芙宁娜、茜特菈莉、朵莉亚/多莉角色提示词。
- 新增室内漫展、生活街拍、镜头、灯光、材质、动作、负面词等模板分类。
- 新增 OpenAI `gpt-image-2` 自然语言分段提示词指南。
- 新增商业海报、电商主图、信息图、UI截图、角色卡、分镜板模板。
- 新增 README 预览图。
- 新增可直接复制的完整示例提示词。
- 新增出图评分表、失败修正词库和迭代记录模板。
- 新增外部分类映射表、持续优化流程和仓库摘要刷新脚本。

### Changed

- Markdown 健康检查新增未闭合 fenced code block 检测，避免提示词代码块漏关后影响 README、模板和自动生成提示词渲染。
- 质量门禁新增实际文本文件卫生检查：文本文件必须使用 LF、不能带 UTF-8 BOM，并且非空文件必须保留末尾换行；生成脚本统一用 LF 写出文件。
- 统一质量门禁新增 `python -m compileall -q 工具 tests`，并由仓库检查和单元测试确认该步骤存在，防止未导入脚本藏语法错误。
- GitHub Actions 工作流升级到 `actions/checkout@v6` 和 `actions/setup-python@v6`，并补充 `contents: read` 最小权限与 10 分钟超时，提前规避 Node.js 20 runner 弃用提醒。
- 统一质量门禁和单元测试现在会检查失败修正建议是否与评分记录和失败修正词库同步。
- 统一质量门禁和单元测试现在会检查 gpt-image-2 推荐尺寸档位是否合规，并提醒 `1024x1536` 是 2:3 备选而不是严格 9:16。
- `工具/build_prompt_pack.py --validate` 现在会同时校验 `配置/tag_taxonomy.json`，模板 tags 必须来自正式标签；alias 只能提示替换，不能直接进入模板。
- `工具/build_prompt_pack.py --all` 现在会同时导出标签覆盖矩阵，质量门禁会检查它是否过期。
- 单元测试现在覆盖出图评分记录骨架生成和 `--list-failures` CLI，减少手写评分 JSON 漏字段风险。
- 统一质量门禁现在会生成并校验项目仪表盘，防止全局统计信息过期。
- `validate_output_evaluations.py` 和 `summarize_output_evaluations.py` 现在会校验并汇总 failure_ids。
- 质量门禁和单元测试现在会检查标签索引是否与 `配置/prompt_packs.json` 同步。
- Prompt Pack schema、生成器、JSON bundle schema、CSV 索引和单元测试已同步校验 tags 字段。
- 统一质量门禁和单元测试现在会检查失败修正词库 JSON 结构、核心失败类型、必含修正词和 Markdown 同步状态。
- 质量门禁现在会检查 `AGENTS.md` 是否存在，并校验关键维护指引没有丢失。
- 根据 2026-06-10 二次联网复核的 OpenAI `gpt-image-2` 图片生成资料，强化模板的任务模式、不可变主体锚点、必须保留项、短文字策略和编辑保留/修改/禁止结构。
- 将 OpenAI 竖图参数建议从默认 `1024x1536` 调整为更接近严格 9:16 的 `1024x1824`，并标注 `1024x1536` 是 2:3 备选。
- README 预览图数量徽章现在会跟随 `预览图/manifest.json` 自动校验，避免公开预览图数量过期。
- 预览图 manifest 现在记录真实 `width`、`height`、`aspect_ratio` 和 `orientation`，质量门禁会核对实际图片尺寸。
- 统一质量门禁现在会运行 `工具/sync_preview_manifest.py --check`，防止预览图尺寸元数据过期。
- 统一质量门禁现在会运行 `工具/lint_prompt_quality.py --check`，防止 Prompt 文本质量审计报告过期。
- 统一质量门禁现在会运行 `工具/validate_output_evaluations.py --check`，确保结构化出图评分示例有效。
- 统一质量门禁现在会运行 `工具/summarize_output_evaluations.py --check`，确保出图评分汇总不过期。
- 质量门禁现在会检查授权与使用边界文件及 SECURITY 入口。
- 质量门禁新增轻量密钥扫描，检查常见 API key、GitHub token、AWS key 和高风险明文 secret。
- 扩展 `.gitignore`，并将 Python 缓存、虚拟环境、本地密钥和原始素材忽略规则纳入质量门禁。
- GitHub Actions 现在调用统一质量门禁入口 `python 工具/run_quality_gate.py`。
- 统一质量门禁现在会检查角色防串审计报告是否与 Prompt Pack 配置同步。
- 自动生成提示词索引现在包含「角色 × 用途」快速复制入口和命令行复制示例。
- 质量门禁现在会检查预览图 manifest/schema、README 引用、Prompt Pack 关联和 `public_safe=true`。
- README、贡献说明、工具说明和仓库质量门禁文档改为优先推荐统一质量门禁。
- 质量门禁现在会检查 GitHub Actions 工作流是否接入统一质量门禁。
- 根据 2026-06-10 联网复核的 OpenAI 图片生成资料，优化 `gpt-image-2` 模板结构，补充输出用途、主体锁定、文字策略、图像编辑保留项和参数建议。
- 更新固定室内漫展模板为分段自然语言版本，强化非低俗、真实材质和三角色防串约束。
- 同步优化 Prompt Pack 模板字段，并重新导出 15 个自动生成提示词。
- 质量门禁现在会检查内容安全政策和 SECURITY 入口。
- 修正 README 模板数量徽章，并将 README 徽章计数纳入质量门禁。
- 质量门禁现在会检查仓库格式配置是否保留关键规则。
- 质量门禁现在会检查 GitHub Issue / PR 协作模板是否存在。
- 质量门禁和单元测试现在会检查 Prompt Pack `$schema` 引用。
- 覆盖矩阵现在显示三位角色已完整覆盖全部输出类型。
- 质量门禁和单元测试现在会检查覆盖矩阵是否与配置同步。
- `工具/build_prompt_pack.py --all` 现在会同时导出覆盖矩阵。
- 质量门禁现在要求 `tests/` 测试目录存在。
- GitHub Actions 现在同时运行仓库质量门禁和 Python 单元测试。
- 质量门禁现在会检查 `生成提示词/` 是否与 `配置/prompt_packs.json` 保持同步。
- 质量门禁现在会校验 Prompt Pack 配置引用和生成结果中的安全/防串字段。
- 补齐芙宁娜、茜特菈莉、多莉角色文件中的统一安全与防串约束。
- 修复参考仓库摘要脚本在 Windows GBK 控制台遇到 emoji 描述时报错的问题。
- 将原本的大模板文件拆分为分类文件，减少混淆。
- 将角色提示词和通用模板分开管理。
- 将负面词改写为更适合 gpt-image-2 的自然语言约束。
