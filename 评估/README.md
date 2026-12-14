# 出图评估与迭代流程

这个文件夹用于记录「生成后怎么判断好不好、怎么修、怎么继续迭代」。

[实拍对照记录表](实拍对照记录表.md) 提供六组单变量测试。示例评分只用于演示，不计入实测可用率。

## 项目仪表盘

想快速看当前角色、Prompt Pack、tags、预览图、失败规则和评分记录数量，先打开：

```text
评估/项目仪表盘.md
```

生成或检查：

```powershell
python 工具/build_project_dashboard.py
python 工具/build_project_dashboard.py --check
```

## 推荐流程

```text
1. 先生成一张图
2. 用评分表检查是否可用
3. 找出失败类型
4. 判断：重新生成 / 图像编辑修正
5. 记录本轮提示词、问题、修正词和结果
6. 把有效修正沉淀回模板
```

## 什么时候重新生成

适合重新生成：

- 构图完全错了。
- 场景完全不对。
- 角色身份大面积串掉。
- 风格方向错了，比如变成插画/CG。

## 什么时候用图像编辑

适合图像编辑：

- 图整体不错，只是发型、头饰、服装细节错。
- 场景对了，但有少量角色污染。
- 光线、背景、姿势很好，只需要修正局部。
- 想把已有图改成更适合 README 公开展示的版本。

## 关键原则

- 不要每次都整段重写提示词。
- 先定位问题，再加最小修正。
- 多格图优先检查角色一致性。
- 公开展示图优先检查是否端庄、非低俗、无乱码。

## 角色防串审计

如果是维护角色设定或 Prompt Pack，优先看自动生成的审计报告：

```text
评估/角色防串审计报告.md
```

生成或检查报告：

```powershell
python 工具/audit_character_prompts.py
python 工具/audit_character_prompts.py --check
```

统一质量门禁会自动检查这份报告是否过期。

## Prompt 文本质量审计

如果是维护 Prompt Pack 文本结构、模板字段或全局质量约束，优先看：

```text
评估/Prompt文本质量审计报告.md
```

规则文件：

```text
评估/prompt_quality_rules.json
评估/prompt_quality_rules.schema.json
```

生成或检查报告：

```powershell
python 工具/lint_prompt_quality.py
python 工具/lint_prompt_quality.py --check
```

统一质量门禁会自动检查这份报告是否过期。

## 结构化失败修正词库

如果是维护「失败类型 → 修正词」映射，优先改机器可读 JSON：

```text
评估/failure_fix_lexicon.json
评估/failure_fix_lexicon.schema.json
```

生成或检查可读版 Markdown：

```powershell
python 工具/validate_failure_fix_lexicon.py
python 工具/validate_failure_fix_lexicon.py --check
```

默认输出：

```text
评估/失败修正词库.md
```

统一质量门禁会自动检查 JSON 结构、核心失败类型、必含修正词，以及 Markdown 是否同步。

## 结构化出图评分记录

**只有 `source=trial` 且 `status=reviewed` 的记录参与实测均分**。没有实测时显示“未测”。[示例日志](output_evaluations.example.json) 只演示[字段结构](output_evaluations.schema.json)，未分类旧记录和草稿均不参与实测。

### 先用公开旧图练习

在仓库根目录运行。下面的命令可以重复执行，每次会追加一条不同 ID 的示例草稿，不会更改公开示例。

```powershell
python 工具/new_output_evaluation.py --source example --status draft `
  --prompt-pack furina_readme_preview --image-file 预览图/furina-dessert-01.jpg `
  --out 评估/本地/练习.json --append
python 工具/validate_output_evaluations.py --file 评估/本地/练习.json --check
python 工具/summarize_output_evaluations.py --file 评估/本地/练习.json
```

首次写入会创建日志。已有文件默认拒绝覆盖；`--append` 会先检查原日志和合并后的记录，重复 ID 或无效记录不会写入。`--overwrite` 表示替换整份日志，不是改一条。上一个版本保存在同目录的 `.bak`，不是长期备份。`--record-only` 只输出一个对象，不能配合追加使用。

### 记录真实试拍

把真实成图放在 `评估/本地/`，用相对于仓库根目录的图片路径。下例是填写格式，**先替换文件名、参数、七项分数和决策**，不要把演示分数当作实测。尚未评完可先省略分数与决策，用默认的 `draft`。

```powershell
python 工具/new_output_evaluation.py --source trial --status reviewed `
  --prompt-pack firefly_sea_gulls --variant lite --image-file 评估/本地/海边甲.jpg `
  --model gpt-image-2 --size 1536x1152 --task-id sea-a-01 `
  --score role_consistency=22 --score composition_ratio=14 --score material_detail=12 `
  --score scene_match=9 --score public_safety=15 --score text_ui=10 `
  --score delivery_usefulness=8 --decision edit --failure-id wind_drift `
  --issue "头发与裙摆的风向不一致" --out 评估/本地/试拍.json --append
```

原词可选 `lite`、`compact` 或 `full`（默认）。若临时改过字，用 `--prompt-file 评估/本地/实际发送.txt` **代替** `--variant`。工具记录正文摘要而不是把自定义正文写进日志；保留对应文本便于日后复现。`--model`、`--size`、`--task-id` 按真实任务填，不清楚时可不填。图片摘要用于发现文件被替换，不代表已验证出图效果。

### 复盘自己的日志

```powershell
python 工具/new_output_evaluation.py --list-failures
python 工具/validate_output_evaluations.py --file 评估/本地/试拍.json --check
python 工具/summarize_output_evaluations.py --file 评估/本地/试拍.json
python 工具/suggest_failure_fixes.py --file 评估/本地/试拍.json
python 工具/build_project_dashboard.py --file 评估/本地/试拍.json
```

上述报告默认写在个人日志旁；省略 `--file` 才使用公开示例及其默认报告。给报告命令加 `--check` 可只检查是否同步。`failure_ids` 必须符合词库的角色和模板范围；只有已评审、决策为 `edit`、`regenerate` 或 `reject` 且提供失败类型的记录会给出修正建议。请勿将试拍日志、原图或临时改词提交到公开仓库。

## 仓库质量门禁

如果是维护仓库结构、模板文件和 README，先看：

```text
评估/仓库质量门禁.md
```

本地运行：

```powershell
python 工具/run_quality_gate.py
```
