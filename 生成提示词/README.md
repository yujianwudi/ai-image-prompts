# 自动生成提示词

## 快速复制入口

点角色名打开提示词。极简版用于试拍，单段简版用于日常出图，完整版用于控制细节。参数单独填写。

[纯文本源 prompts.json](prompts.json) · [按标签查找](标签索引.md) · [画幅与拍法](../模板/19-六种实拍场景.md)

### 按角色 × 用途

| 用途 | 画幅 / 尺寸 | 芙宁娜 | 茜特菈莉 | 多莉 | 流萤 |
| --- | --- | --- | --- | --- | --- |
| 写实 cos 手机随手拍 | 接近 9:16 · `1024x1824` | [芙宁娜](furina_convention_phone.md) | [茜特菈莉](citlali_convention_phone.md) | [多莉](dori_convention_phone.md) | [流萤](firefly_convention_phone.md) |
| GitHub README 公开预览图 | 接近 9:16 · `1024x1824` | [芙宁娜](furina_readme_preview.md) | [茜特菈莉](citlali_readme_preview.md) | [多莉](dori_readme_preview.md) | [流萤](firefly_readme_preview.md) |
| 角色参考卡 | 接近 9:16 · `1088x1936` | [芙宁娜](furina_character_card.md) | [茜特菈莉](citlali_character_card.md) | [多莉](dori_character_card.md) | [流萤](firefly_character_card.md) |
| 商业联名海报 / 电商主图 | 接近 9:16 · `1024x1824` | [芙宁娜](furina_commercial_poster.md) | [茜特菈莉](citlali_commercial_poster.md) | [多莉](dori_commercial_poster.md) | [流萤](firefly_commercial_poster.md) |
| 竖版社媒封面缩略图 | 接近 9:16 · `1024x1824` | [芙宁娜](furina_vertical_thumbnail.md) | [茜特菈莉](citlali_vertical_thumbnail.md) | [多莉](dori_vertical_thumbnail.md) | [流萤](firefly_vertical_thumbnail.md) |
| 甜品店递盘抓拍 | 4:3 横图 · `1536x1152` | [芙宁娜](furina_dessert_counter.md) | [茜特菈莉](citlali_dessert_counter.md) | [多莉](dori_dessert_counter.md) | [流萤](firefly_dessert_counter.md) |
| 夜街牵手回望 | 4:3 横图 · `1536x1152` | [芙宁娜](furina_night_walk.md) | [茜特菈莉](citlali_night_walk.md) | [多莉](dori_night_walk.md) | [流萤](firefly_night_walk.md) |
| 摩天轮座舱自拍 | 4:3 横图 · `1536x1152` | [芙宁娜](furina_ferris_cabin.md) | [茜特菈莉](citlali_ferris_cabin.md) | [多莉](dori_ferris_cabin.md) | [流萤](firefly_ferris_cabin.md) |
| 雪夜路灯回眸 | 严格 9:16 · `1008x1792` | [芙宁娜](furina_snow_lamp.md) | [茜特菈莉](citlali_snow_lamp.md) | [多莉](dori_snow_lamp.md) | [流萤](firefly_snow_lamp.md) |
| 海风与飞鸟 | 4:3 横图 · `1536x1152` | [芙宁娜](furina_sea_gulls.md) | [茜特菈莉](citlali_sea_gulls.md) | [多莉](dori_sea_gulls.md) | [流萤](firefly_sea_gulls.md) |
| 展馆走廊对镜自拍 | 严格 9:16 · `1008x1792` | [芙宁娜](furina_mirror_hall.md) | [茜特菈莉](citlali_mirror_hall.md) | [多莉](dori_mirror_hall.md) | [流萤](firefly_mirror_hall.md) |

### 命令行复制

```powershell
python 工具/build_prompt_pack.py --search "流萤 海鸥"
python 工具/build_prompt_pack.py furina_convention_phone
python 工具/build_prompt_pack.py firefly_sea_gulls --format compact
python 工具/build_prompt_pack.py citlali_readme_preview
python 工具/build_prompt_pack.py dori_character_card
```

输出 Markdown 文件：

```powershell
python 工具/build_prompt_pack.py dori_commercial_poster --format markdown --out 示例/自动生成-多莉商业海报.md
```

输出 JSON 给脚本或前端使用：

```powershell
python 工具/build_prompt_pack.py furina_convention_phone --format json
```

输出可直接接 API 的单条请求 JSON：

```powershell
python 工具/build_prompt_pack.py furina_convention_phone --format api-json
```

每个 Markdown 文件顶部都会给出 `gpt-image-2` 推荐 API 参数；纯文本输出仍只保留可复制提示词，JSON 输出会包含 `api_profile`，`api-json` 输出只保留请求 payload，方便脚本直接取 `model` / `prompt` / `size` / `quality` / `output_format`。

此目录由 `配置/prompt_packs.json` 生成，不要手改。维护时运行 `python 工具/run_quality_gate.py --refresh-generated`。

## 覆盖矩阵

- [`覆盖矩阵.md`](覆盖矩阵.md)：查看每个角色已覆盖/未覆盖的输出类型。
- [`标签索引.md`](标签索引.md)：按 tags 查找 Prompt Pack。
- [`标签覆盖矩阵.md`](标签覆盖矩阵.md)：查看每个正式 tag 覆盖了哪些模板、角色和 Prompt Pack。
- [`prompt_packs.generated.json`](prompt_packs.generated.json)：全部 Prompt Pack 的机器可读 JSON bundle，包含 `source_config_sha256`、tags 和 `api_profile` 方便核对来源配置并直接接 API。
- [`prompt_packs.generated.schema.json`](prompt_packs.generated.schema.json)：JSON bundle 的结构说明。
- [`prompt_packs.api_requests.jsonl`](prompt_packs.api_requests.jsonl)：全部 Prompt Pack 的逐行 API 请求草稿，适合批量脚本逐行读取。
- [`prompt_packs.api_requests.schema.json`](prompt_packs.api_requests.schema.json)：API 请求 JSONL 每一行的结构说明。
- [`prompt_packs.index.csv`](prompt_packs.index.csv)：可用表格软件打开的 Prompt Pack 索引，含 tags 列方便筛选。

## 文件列表

| Prompt Pack | 文件 | 说明 |
| --- | --- | --- |
| `furina_convention_phone` | [`furina_convention_phone.md`](furina_convention_phone.md) | 芙宁娜室内漫展手机随手拍 |
| `furina_readme_preview` | [`furina_readme_preview.md`](furina_readme_preview.md) | 芙宁娜 README 公开预览图 |
| `furina_character_card` | [`furina_character_card.md`](furina_character_card.md) | 芙宁娜角色参考卡 |
| `furina_commercial_poster` | [`furina_commercial_poster.md`](furina_commercial_poster.md) | 芙宁娜枫丹甜品联名海报 |
| `furina_vertical_thumbnail` | [`furina_vertical_thumbnail.md`](furina_vertical_thumbnail.md) | 芙宁娜角色防串教程封面 |
| `citlali_convention_phone` | [`citlali_convention_phone.md`](citlali_convention_phone.md) | 茜特菈莉室内漫展手机随手拍 |
| `citlali_readme_preview` | [`citlali_readme_preview.md`](citlali_readme_preview.md) | 茜特菈莉 README 公开预览图 |
| `citlali_character_card` | [`citlali_character_card.md`](citlali_character_card.md) | 茜特菈莉角色参考卡 |
| `citlali_commercial_poster` | [`citlali_commercial_poster.md`](citlali_commercial_poster.md) | 茜特菈莉夜神主题联名海报 |
| `citlali_vertical_thumbnail` | [`citlali_vertical_thumbnail.md`](citlali_vertical_thumbnail.md) | 茜特菈莉角色防串教程封面 |
| `dori_convention_phone` | [`dori_convention_phone.md`](dori_convention_phone.md) | 多莉室内漫展手机随手拍 |
| `dori_readme_preview` | [`dori_readme_preview.md`](dori_readme_preview.md) | 多莉 README 公开预览图 |
| `dori_character_card` | [`dori_character_card.md`](dori_character_card.md) | 多莉角色参考卡 |
| `dori_commercial_poster` | [`dori_commercial_poster.md`](dori_commercial_poster.md) | 多莉商业联名海报 |
| `dori_vertical_thumbnail` | [`dori_vertical_thumbnail.md`](dori_vertical_thumbnail.md) | 多莉角色防串教程封面 |
| `firefly_convention_phone` | [`firefly_convention_phone.md`](firefly_convention_phone.md) | 流萤展馆灯箱旁的回眸 |
| `firefly_readme_preview` | [`firefly_readme_preview.md`](firefly_readme_preview.md) | 流萤靠窗列车座位预览 |
| `firefly_character_card` | [`firefly_character_card.md`](firefly_character_card.md) | 流萤服装与发饰参考卡 |
| `firefly_commercial_poster` | [`firefly_commercial_poster.md`](firefly_commercial_poster.md) | 流萤海风汽水海报 |
| `firefly_vertical_thumbnail` | [`firefly_vertical_thumbnail.md`](firefly_vertical_thumbnail.md) | 流萤海边摄影封面 |
| `furina_dessert_counter` | [`furina_dessert_counter.md`](furina_dessert_counter.md) | 芙宁娜把蓝莓蛋糕递给你 |
| `citlali_dessert_counter` | [`citlali_dessert_counter.md`](citlali_dessert_counter.md) | 茜特菈莉选好最后一块莓果塔 |
| `dori_dessert_counter` | [`dori_dessert_counter.md`](dori_dessert_counter.md) | 多莉展示一枚金币饼干 |
| `firefly_dessert_counter` | [`firefly_dessert_counter.md`](firefly_dessert_counter.md) | 流萤把薄荷蛋糕推过桌面 |
| `furina_night_walk` | [`furina_night_walk.md`](furina_night_walk.md) | 芙宁娜夜街回头等你 |
| `citlali_night_walk` | [`citlali_night_walk.md`](citlali_night_walk.md) | 茜特菈莉在灯下放慢脚步 |
| `dori_night_walk` | [`dori_night_walk.md`](dori_night_walk.md) | 多莉带你去夜市看摊 |
| `firefly_night_walk` | [`firefly_night_walk.md`](firefly_night_walk.md) | 流萤沿海港灯带回眸 |
| `furina_ferris_cabin` | [`furina_ferris_cabin.md`](furina_ferris_cabin.md) | 芙宁娜在摩天轮座舱里比心 |
| `citlali_ferris_cabin` | [`citlali_ferris_cabin.md`](citlali_ferris_cabin.md) | 茜特菈莉隔窗看城市亮灯 |
| `dori_ferris_cabin` | [`dori_ferris_cabin.md`](dori_ferris_cabin.md) | 多莉在摩天轮上找摊位 |
| `firefly_ferris_cabin` | [`firefly_ferris_cabin.md`](firefly_ferris_cabin.md) | 流萤与最后一线晚霞合影 |
| `furina_snow_lamp` | [`furina_snow_lamp.md`](furina_snow_lamp.md) | 芙宁娜雪中扶帽回头 |
| `citlali_snow_lamp` | [`citlali_snow_lamp.md`](citlali_snow_lamp.md) | 茜特菈莉路灯下听雪 |
| `dori_snow_lamp` | [`dori_snow_lamp.md`](dori_snow_lamp.md) | 多莉收摊后的第一场雪 |
| `firefly_snow_lamp` | [`firefly_snow_lamp.md`](firefly_snow_lamp.md) | 流萤雪夜等末班车 |
| `furina_sea_gulls` | [`furina_sea_gulls.md`](furina_sea_gulls.md) | 芙宁娜堤岸上追着鸟影看 |
| `citlali_sea_gulls` | [`citlali_sea_gulls.md`](citlali_sea_gulls.md) | 茜特菈莉看海鸥越过防波堤 |
| `dori_sea_gulls` | [`dori_sea_gulls.md`](dori_sea_gulls.md) | 多莉码头边护住商人帽 |
| `firefly_sea_gulls` | [`firefly_sea_gulls.md`](firefly_sea_gulls.md) | 流萤海风里张开双臂 |
| `furina_mirror_hall` | [`furina_mirror_hall.md`](furina_mirror_hall.md) | 芙宁娜散场前对镜扶帽 |
| `citlali_mirror_hall` | [`citlali_mirror_hall.md`](citlali_mirror_hall.md) | 茜特菈莉对镜整理前侧细辫 |
| `dori_mirror_hall` | [`dori_mirror_hall.md`](dori_mirror_hall.md) | 多莉对镜检查眼镜和衣领 |
| `firefly_mirror_hall` | [`firefly_mirror_hall.md`](firefly_mirror_hall.md) | 流萤对镜理好青绿领结 |
