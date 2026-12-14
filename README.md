# AI 生图提示词模板库

[![validate-prompt-repo](https://github.com/yujianwudi/ai-image-prompts/actions/workflows/validate.yml/badge.svg)](https://github.com/yujianwudi/ai-image-prompts/actions/workflows/validate.yml)
![Prompt Packs](https://img.shields.io/badge/Prompt%20Packs-44-blue)
![Characters](https://img.shields.io/badge/Characters-4-purple)
![Templates](https://img.shields.io/badge/Templates-26-green)
![Schema](https://img.shields.io/badge/JSON%20Schema-enabled-orange)
![Preview Images](https://img.shields.io/badge/Preview%20Images-4-lightgrey)

选一个角色，再选一张想拍的照片。这里有 **4 位角色、11 种用途、44 条可复制提示词**，包括手机抓拍、角色参考卡、海报和封面。每条都把人物、场景、动作、机位、光线和参数分开写，方便只改一处。

**[按角色和用途挑选](生成提示词/README.md)** · [按标签查找](生成提示词/标签索引.md) · [下载用的 prompts.json](生成提示词/prompts.json) · [自己组合模板](模板/README.md)

## 离线手册

已有《镜头笔记》HTML 文件，直接用浏览器打开即可。试搜 `流萤 海鸥`，切换三种长度，再复制正文或请求 JSON。可以按角色、用途和画幅筛选，也能收藏或临时改词。收藏保存在当前浏览器允许的本地存储中，临时改词刷新后清除。手册不上传图片，也不发起生图请求。

从源码生成手册：在仓库根目录运行以下命令，再打开 `本地输出/提示词手册.html`。修改配置后重新生成即可。手册只内嵌仓库原有的四张历史样张。

```powershell
python 工具/build_prompt_book.py
```

## 先试这六个镜头

打开任意一条，展开「极简版」先试机位，再按需要复制「单段简版」或「提示词」下的完整版。上面的参数填在工具的设置里，不要粘进提示词。每个场景均有四个角色版本。

| 想拍的画面 | 画幅 | 可以直接复制的版本 | 先看哪里 |
| --- | --- | --- | --- |
| 甜品店递盘 | 4:3 | [芙宁娜把蛋糕递给你](生成提示词/furina_dessert_counter.md) | 瓷盘低于胸针，手掌从下方承托 |
| 夜街牵手 | 4:3 | [芙宁娜回头等你](生成提示词/furina_night_walk.md) | 两条前臂从相反方向汇入握手处 |
| 摩天轮自拍 | 4:3 | [多莉在高处找摊位](生成提示词/dori_ferris_cabin.md) | 窗框绕开脸，自拍手机不入镜 |
| 海边飞鸟 | 4:3 | [流萤迎风张开双臂](生成提示词/firefly_sea_gulls.md) | 地平线低，发梢与衣摆同向 |
| 雪夜路灯 | 9:16 | [茜特菈莉在灯下听雪](生成提示词/citlali_snow_lamp.md) | 亮雪在身后，面部保留柔光 |
| 走廊对镜 | 9:16 | [茜特菈莉整理细辫](生成提示词/citlali_mirror_hall.md) | 只出现一部手机和一个倒影 |

想换动作或修正翻车图？[六种实拍场景](模板/19-六种实拍场景.md) 给出每组的机位、易错点和局部修正句。只想检查角色还原度，先试 [漫展随手拍](生成提示词/firefly_convention_phone.md) 或 [角色参考卡](生成提示词/citlali_character_card.md)。

## 预览图

以下四张是仓库原有的 4:3 展示图，适合比较递盘时的手部和夜街光线。它们不是新版提示词的实测结果。[预览清单与尺寸](预览图/manifest.json)

<table>
  <tr>
    <td align="center">
      <img src="预览图/furina-dessert-01.jpg" alt="甜品店场景 / 写实cos" width="220"><br>
      <sub>甜品店场景 / 写实cos</sub>
    </td>
    <td align="center">
      <img src="预览图/furina-dessert-02.jpg" alt="甜品店场景 / 道具互动" width="220"><br>
      <sub>甜品店场景 / 道具互动</sub>
    </td>
    <td align="center">
      <img src="预览图/furina-night-01.jpg" alt="城市夜景 / 跟拍感" width="220"><br>
      <sub>城市夜景 / 跟拍感</sub>
    </td>
    <td align="center">
      <img src="预览图/furina-night-02.jpg" alt="城市夜景 / 街拍感" width="220"><br>
      <sub>城市夜景 / 街拍感</sub>
    </td>
  </tr>
</table>

## 怎么选画幅

| 构图 | 本库预设 | 注意事项 |
| --- | --- | --- |
| 4:3 横图 | `1536x1152` | 适合两个人的手、窗外景色和海平线。不要把竖图强行拉宽。 |
| 严格 9:16 | `1008x1792` 或 `864x1536` | 雪夜和对镜模板使用前者。宽 × 16 必须等于高 × 9。 |
| 接近 9:16 | `1024x1824`、`1088x1936` | 保留旧版参数；不是严格 9:16。`1024x1536` 则是 2:3。 |

这些是仓库的构图与参数预设，不代表服务端实测。若生成工具只提供固定画幅，先选最接近的档位，给头饰、手部和道具留出裁切余量。详见 [平台参数](模板/70-平台参数模板.md)。

## 本地搜索和复制

在仓库根目录运行。搜索词以空格分隔，必须同时命中；角色排除词不参与搜索。以下命令只输出文本，不会请求生图服务。

```powershell
python 工具/build_prompt_pack.py --search "流萤 海鸥"
python 工具/build_prompt_pack.py --list --tag 横屏 --search "芙宁娜 夜景" --format json
python 工具/build_prompt_pack.py firefly_sea_gulls --format lite
python 工具/build_prompt_pack.py firefly_sea_gulls --format compact
python 工具/build_prompt_pack.py furina_night_walk --format api-json
```

单条默认给分段完整版，`lite` 适合快速试拍，`compact` 是单段简版。可以按 `蓝黑小礼帽` 这样的角色特征搜索，也可用 `镜面自拍`、`角色卡`、`横屏` 等别名。`竖图` 匹配 28 条，其中 8 条严格 9:16、20 条近似 9:16。**先验镜头，再看角色**：画幅或机位错就重构，单处手指、反光或偏色问题可用 [局部编辑示例](示例/04-通用gpt-image-2编辑修正.md)。

## 按用途取文件

| 我要做什么 | 文件 |
| --- | --- |
| 查找角色或改造型 | [角色索引](角色/README.md) · [可复制示例](示例/README.md) |
| 导入自己的提示词工具 | [prompts.json](生成提示词/prompts.json) 是平铺数组，三档正文分别在 `prompt_lite`、`prompt_compact`、`prompt`，`preview` 留空；不是直接请求体。[字段说明](配置/README.md) |
| 记录试拍与复盘 | [评分日志用法](评估/README.md#结构化出图评分记录) · 日志放在 `评估/本地/`，连续录入用 `--append`。示例与草稿不计入实测。 |
| 表格筛选、做前端或批处理 | [CSV](生成提示词/prompt_packs.index.csv) · [完整 JSON](生成提示词/prompt_packs.generated.json) · [逐行请求草稿](生成提示词/prompt_packs.api_requests.jsonl)（读取每行的 `request`） |
| 了解覆盖和质量 | [项目仪表盘](评估/项目仪表盘.md) · [角色防串](评估/角色防串审计报告.md) · [文本预检](评估/Prompt文本质量审计报告.md) · [评分表](评估/出图评分表.md) · [失败修正词库](评估/失败修正词库.md) |
| 了解借鉴方法 | [来源与具体取舍](参考仓库/仓库追踪清单.md) · [分类映射](参考仓库/分类映射表.md) |

## 新增或维护

1. 修改 [角色和场景配置](配置/prompt_packs.json)，不要手改 `生成提示词/` 或其导出清单。批量刷新遇到已改写的同名文件会停止，先备份个人修改或改用空目录。新标签先在 [标签表](配置/tag_taxonomy.json) 登记，新场景要补 [文本预检词](评估/prompt_quality_rules.json)。
2. 新增公开图片时，按 [预览图规则](预览图/README.md) 更新清单并运行 `python 工具/sync_preview_manifest.py`。不把私人参考照片、来源不明的图或未经授权的原图入库。
3. 更新首页数量徽章，刷新后再用只读模式检查生成物、链接、审计报告和单元测试。推送和拉取请求使用同一检查入口。

```powershell
python 工具/run_quality_gate.py --refresh-generated
python 工具/run_quality_gate.py
```

[工具说明](工具/README.md) · [质量检查](评估/仓库质量门禁.md) · [贡献规则](CONTRIBUTING.md) · [维护指引](AGENTS.md) · [变更记录](CHANGELOG.md)

## 授权与使用边界

本库以非低俗、不性感化的写实 cosplay 为主。角色名称用于识别造型，商业海报示例不代表官方联名或商用许可。公开使用前请核对角色、肖像、图片和品牌授权。

[授权与使用边界](授权与使用边界.md) · [内容安全政策](内容安全政策.md) · [免责声明](免责声明.md) · [问题反馈](SECURITY.md)
