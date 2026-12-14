# Prompt 文本质量审计报告

这个报告由 `工具/lint_prompt_quality.py` 自动生成，用于在出图前检查 Prompt Pack 文本是否保留结构、安全、防串、模板意图和角色识别点，并避免混入 Midjourney / Stable Diffusion 等平台参数。

- 规则版本：`2026-12-14-photo-scenes`
- Prompt Pack 数量：44
- 错误：0
- 警告：0

## 检查矩阵

| Prompt Pack | 角色 | 模板 | 长度 | 结构 | 安全 | 质量 | 禁用词 | 模板词 | 角色词 | 长度范围 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| furina_convention_phone | 芙宁娜 Furina | 写实 cos 手机随手拍 | 777 | OK | OK | OK | OK | OK | OK | OK |
| furina_readme_preview | 芙宁娜 Furina | GitHub README 公开预览图 | 743 | OK | OK | OK | OK | OK | OK | OK |
| furina_character_card | 芙宁娜 Furina | 角色参考卡 | 755 | OK | OK | OK | OK | OK | OK | OK |
| furina_commercial_poster | 芙宁娜 Furina | 商业联名海报 / 电商主图 | 752 | OK | OK | OK | OK | OK | OK | OK |
| furina_vertical_thumbnail | 芙宁娜 Furina | 竖版社媒封面缩略图 | 705 | OK | OK | OK | OK | OK | OK | OK |
| citlali_convention_phone | 茜特菈莉 Citlali | 写实 cos 手机随手拍 | 795 | OK | OK | OK | OK | OK | OK | OK |
| citlali_readme_preview | 茜特菈莉 Citlali | GitHub README 公开预览图 | 708 | OK | OK | OK | OK | OK | OK | OK |
| citlali_character_card | 茜特菈莉 Citlali | 角色参考卡 | 714 | OK | OK | OK | OK | OK | OK | OK |
| citlali_commercial_poster | 茜特菈莉 Citlali | 商业联名海报 / 电商主图 | 731 | OK | OK | OK | OK | OK | OK | OK |
| citlali_vertical_thumbnail | 茜特菈莉 Citlali | 竖版社媒封面缩略图 | 673 | OK | OK | OK | OK | OK | OK | OK |
| dori_convention_phone | 多莉 Dori | 写实 cos 手机随手拍 | 812 | OK | OK | OK | OK | OK | OK | OK |
| dori_readme_preview | 多莉 Dori | GitHub README 公开预览图 | 731 | OK | OK | OK | OK | OK | OK | OK |
| dori_character_card | 多莉 Dori | 角色参考卡 | 768 | OK | OK | OK | OK | OK | OK | OK |
| dori_commercial_poster | 多莉 Dori | 商业联名海报 / 电商主图 | 725 | OK | OK | OK | OK | OK | OK | OK |
| dori_vertical_thumbnail | 多莉 Dori | 竖版社媒封面缩略图 | 711 | OK | OK | OK | OK | OK | OK | OK |
| firefly_convention_phone | 流萤 Firefly | 写实 cos 手机随手拍 | 846 | OK | OK | OK | OK | OK | OK | OK |
| firefly_readme_preview | 流萤 Firefly | GitHub README 公开预览图 | 781 | OK | OK | OK | OK | OK | OK | OK |
| firefly_character_card | 流萤 Firefly | 角色参考卡 | 797 | OK | OK | OK | OK | OK | OK | OK |
| firefly_commercial_poster | 流萤 Firefly | 商业联名海报 / 电商主图 | 793 | OK | OK | OK | OK | OK | OK | OK |
| firefly_vertical_thumbnail | 流萤 Firefly | 竖版社媒封面缩略图 | 774 | OK | OK | OK | OK | OK | OK | OK |
| furina_dessert_counter | 芙宁娜 Furina | 甜品店递盘抓拍 | 778 | OK | OK | OK | OK | OK | OK | OK |
| citlali_dessert_counter | 茜特菈莉 Citlali | 甜品店递盘抓拍 | 746 | OK | OK | OK | OK | OK | OK | OK |
| dori_dessert_counter | 多莉 Dori | 甜品店递盘抓拍 | 792 | OK | OK | OK | OK | OK | OK | OK |
| firefly_dessert_counter | 流萤 Firefly | 甜品店递盘抓拍 | 810 | OK | OK | OK | OK | OK | OK | OK |
| furina_night_walk | 芙宁娜 Furina | 夜街牵手回望 | 775 | OK | OK | OK | OK | OK | OK | OK |
| citlali_night_walk | 茜特菈莉 Citlali | 夜街牵手回望 | 757 | OK | OK | OK | OK | OK | OK | OK |
| dori_night_walk | 多莉 Dori | 夜街牵手回望 | 780 | OK | OK | OK | OK | OK | OK | OK |
| firefly_night_walk | 流萤 Firefly | 夜街牵手回望 | 814 | OK | OK | OK | OK | OK | OK | OK |
| furina_ferris_cabin | 芙宁娜 Furina | 摩天轮座舱自拍 | 772 | OK | OK | OK | OK | OK | OK | OK |
| citlali_ferris_cabin | 茜特菈莉 Citlali | 摩天轮座舱自拍 | 746 | OK | OK | OK | OK | OK | OK | OK |
| dori_ferris_cabin | 多莉 Dori | 摩天轮座舱自拍 | 782 | OK | OK | OK | OK | OK | OK | OK |
| firefly_ferris_cabin | 流萤 Firefly | 摩天轮座舱自拍 | 811 | OK | OK | OK | OK | OK | OK | OK |
| furina_snow_lamp | 芙宁娜 Furina | 雪夜路灯回眸 | 768 | OK | OK | OK | OK | OK | OK | OK |
| citlali_snow_lamp | 茜特菈莉 Citlali | 雪夜路灯回眸 | 749 | OK | OK | OK | OK | OK | OK | OK |
| dori_snow_lamp | 多莉 Dori | 雪夜路灯回眸 | 765 | OK | OK | OK | OK | OK | OK | OK |
| firefly_snow_lamp | 流萤 Firefly | 雪夜路灯回眸 | 807 | OK | OK | OK | OK | OK | OK | OK |
| furina_sea_gulls | 芙宁娜 Furina | 海风与飞鸟 | 780 | OK | OK | OK | OK | OK | OK | OK |
| citlali_sea_gulls | 茜特菈莉 Citlali | 海风与飞鸟 | 755 | OK | OK | OK | OK | OK | OK | OK |
| dori_sea_gulls | 多莉 Dori | 海风与飞鸟 | 784 | OK | OK | OK | OK | OK | OK | OK |
| firefly_sea_gulls | 流萤 Firefly | 海风与飞鸟 | 841 | OK | OK | OK | OK | OK | OK | OK |
| furina_mirror_hall | 芙宁娜 Furina | 展馆走廊对镜自拍 | 780 | OK | OK | OK | OK | OK | OK | OK |
| citlali_mirror_hall | 茜特菈莉 Citlali | 展馆走廊对镜自拍 | 774 | OK | OK | OK | OK | OK | OK | OK |
| dori_mirror_hall | 多莉 Dori | 展馆走廊对镜自拍 | 780 | OK | OK | OK | OK | OK | OK | OK |
| firefly_mirror_hall | 流萤 Firefly | 展馆走廊对镜自拍 | 818 | OK | OK | OK | OK | OK | OK | OK |

## 错误

无。

## 警告

无。
