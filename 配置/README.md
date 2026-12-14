# 配置

这里放机器可读的 Prompt as Code 配置。
目前核心文件是：

```text
配置/prompt_packs.json
配置/prompt_packs.schema.json
配置/tag_taxonomy.json
配置/tag_taxonomy.schema.json
```

## 用途

把角色锚点、输出类型、标签、场景、构图、光线、材质、文字策略、安全约束和防串约束拆成可复用字段。
这样以后新增角色或模板时，可以先更新配置，再用工具自动组合提示词。

## 使用命令

查看可用组合：

```powershell
python 工具/build_prompt_pack.py --list
```

输出某个组合：

```powershell
python 工具/build_prompt_pack.py furina_convention_phone
```

批量导出：

```powershell
python 工具/build_prompt_pack.py --all
```

默认输出到 `生成提示词/`。

保存到文件：

```powershell
python 工具/build_prompt_pack.py dori_commercial_poster --out 示例/自动生成-多莉商业海报.md
```

## JSON Schema

`prompt_packs.json` 已绑定本地 schema：

```json
"$schema": "prompt_packs.schema.json"
```

支持 JSON Schema 的编辑器可以根据 `配置/prompt_packs.schema.json` 提示字段结构。质量门禁也会检查 `$schema` 是否存在、是否指向配置目录内的 schema 文件，角色/模板/Pack ID 是否保持小写 slug，是否混入未知字段、空白文本或重复列表项，并用生成器复核模板 `api_profile` 是否符合本仓库的 gpt-image-2 横竖画幅约定。

`tag_taxonomy.json` 也绑定本地 schema：

```json
"$schema": "tag_taxonomy.schema.json"
```

新增模板标签前，先把标签登记到 `tag_taxonomy.json`，再写进 `prompt_packs.json`。

## 维护规则

- `characters` 放角色锚点、必须保留元素和禁止混入元素。`hair` 用于发型修正，`lite_anchor` 用一两句保留最重要的识别点；`avoid` 只作排除，不参与检索。
- `templates` 放输出类型、tags、`api_profile`、构图、光线、材质、文字策略和安全约束。`lite_scene` 写短场景与机位，`aspect_policy` 声明画幅规则。
- `packs` 放具体组合案例，只引用已有角色和模板。`lite_action` 写这个角色的关键动作。`extra_constraints` 会进入正向段和单段版，不要在这里混入其他角色的识别点。
- 所有列表项都应是非空白文本，并避免重复；临时备注不要直接写进 JSON，可放到文档或 PR 描述里。
- `tags` 用于 JSON bundle、CSV 索引和前端筛选；每个模板必须包含 `公开安全`，并且必须来自 `tag_taxonomy.json` 的正式标签。
- `api_profile` 用于记录推荐 `model`、`size`、`quality`、`output_format`、`output_compression` 和 `background`；jpeg/webp 必须写 0-100 压缩率，png 不写压缩率，并会进入 JSON bundle、CSV 索引、API 请求 JSONL 和 JSONL schema 校验流程。
- 同义词不要直接写进模板 tags，例如 `商业海报图` 应登记为 `商业海报` 的 alias，模板里仍使用正式标签 `商业海报`。`--tag` 与 `--search` 支持这些别名和全半角归一；不同角色不能当作同义词。
- 不要把外部仓库的长提示词直接复制进配置，只保留结构化字段。

## 当前覆盖

当前 `prompt_packs.json` 已覆盖四位角色与十一类输出类型：

- 芙宁娜 Furina
- 茜特菈莉 Citlali
- 多莉 Dori
- 流萤 Firefly

输出类型：

- 写实 cos 手机随手拍
- GitHub README 公开预览图
- 角色参考卡
- 商业联名海报 / 电商主图
- 竖版社媒封面缩略图
- 4:3 横图：甜品店递盘、夜街牵手、摩天轮座舱、海边飞鸟
- 9:16 竖图：雪夜路灯、走廊对镜

## 画幅与导出

每个模板必须恰有一个画幅标签（`9:16` 或 `4:3`），`composition` 也写同一比例。`aspect_policy=exact` 要求宽高严格等比，用于全部横图及雪夜、对镜竖图；`near` 只允许在竖图中使用，相对误差不超过 1%。新增严格竖图建议 `1008x1792`。

[生成提示词/prompts.json](../生成提示词/prompts.json) 是 UTF-8 JSON 数组，每个对象含 `id`、`title`、`category`（角色）、`sub_category`（用途）、`mode`、`needs_ref`、`preview`、`author`、`tags`、`size` 和 `prompt`。`mode=generate`，`needs_ref=false`；当前全为独立文生图文本，`preview` 留空，不把旧样张冒充新结果。若客户端强制要求图片 URL，需先按其规范适配。本文件不是请求体，API 请求草稿见 [JSONL](../生成提示词/prompt_packs.api_requests.jsonl) 的 `request` 字段。

平铺数组与完整 JSON 还包含 `aspect_policy`、`prompt_lite`（极简）、`prompt_compact`（单段）；`prompt` 仍为完整版。极简版由短角色锚点、场景和动作拼成，不截断长文。同步提交导出清单 `exports.manifest.json`，不要手改其中的摘要。

具体覆盖情况看：

```text
生成提示词/覆盖矩阵.md
```

按标签筛选看：

```text
生成提示词/标签索引.md
```

也可以直接运行：

```powershell
python 工具/build_prompt_pack.py --tag 公开安全
```
