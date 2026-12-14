from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import io
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

from validate_gpt_image2_parameters import validate_size_spec
from safe_publish import atomic_text, publish

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "配置" / "prompt_packs.json"
DEFAULT_TAG_TAXONOMY = ROOT / "配置" / "tag_taxonomy.json"
DEFAULT_OUTPUT_DIR = ROOT / "生成提示词"
GENERATED_FEED = "prompts.json"
GENERATED_JSON_BUNDLE = "prompt_packs.generated.json"
GENERATED_JSON_BUNDLE_SCHEMA = "prompt_packs.generated.schema.json"
GENERATED_API_REQUESTS_JSONL = "prompt_packs.api_requests.jsonl"
GENERATED_API_REQUESTS_SCHEMA = "prompt_packs.api_requests.schema.json"
GENERATED_CSV_INDEX = "prompt_packs.index.csv"
GENERATED_TAG_INDEX = "标签索引.md"
GENERATED_TAG_COVERAGE_MATRIX = "标签覆盖矩阵.md"

REQUIRED_CHARACTER_KEYS = ["display_name", "anchor", "hair", "lite_anchor", "must_keep", "avoid"]
REQUIRED_TEMPLATE_KEYS = [
    "lite_scene",
    "aspect_policy",
    "task_type",
    "tags",
    "api_profile",
    "composition",
    "lighting",
    "material",
    "text_strategy",
    "safety",
]
REQUIRED_PACK_KEYS = ["id", "title", "character", "template", "scene", "action", "extra_constraints", "lite_action"]
API_PROFILE_ORDER = ["model", "size", "quality", "output_format", "output_compression", "background"]
VALID_API_QUALITIES = {"low", "medium", "high", "auto"}
VALID_API_OUTPUT_FORMATS = {"png", "jpeg", "webp"}
SLUG_ID_RE = re.compile(r"^[a-z0-9_]+$")
CONFIG_VERSION_RE = re.compile(r"^20[0-9]{2}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9-]*$")
TAXONOMY_VERSION_RE = re.compile(r"^20[0-9]{2}-[0-9]{2}-[0-9]{2}$")
CONFIG_FIELDS = {"$schema", "version", "description", "characters", "templates", "packs", "global_quality_constraints"}
CHARACTER_FIELDS = set(REQUIRED_CHARACTER_KEYS)
TEMPLATE_FIELDS = set(REQUIRED_TEMPLATE_KEYS)
PACK_FIELDS = set(REQUIRED_PACK_KEYS)
API_PROFILE_FIELDS = set(API_PROFILE_ORDER)
TAG_TAXONOMY_FIELDS = {"$schema", "version", "description", "categories", "tags"}
TAG_CATEGORY_FIELDS = {"id", "name", "description"}
TAG_FIELDS = {"id", "category", "description", "aliases"}


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("配置根节点必须是 JSON object")
    return data


def load_tag_taxonomy(path: Path = DEFAULT_TAG_TAXONOMY) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("标签词表根节点必须是 JSON object")
    return data


def validate_tag_taxonomy(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if data.get("$schema") != "tag_taxonomy.schema.json":
        errors.append("tag_taxonomy.json 的 $schema 应为 tag_taxonomy.schema.json")
    extra_fields = sorted(set(data) - TAG_TAXONOMY_FIELDS)
    if extra_fields:
        errors.append("tag_taxonomy.json 存在未知字段：" + "、".join(extra_fields))
    version = str(data.get("version", "")).strip()
    if not version:
        errors.append("tag_taxonomy.json 缺少 version")
    elif not TAXONOMY_VERSION_RE.match(version):
        errors.append(f"tag_taxonomy.json version 必须是 YYYY-MM-DD：{version}")
    if not str(data.get("description", "")).strip():
        errors.append("tag_taxonomy.json 缺少 description")

    categories = data.get("categories")
    if not isinstance(categories, list) or not categories:
        errors.append("tag_taxonomy.json categories 必须是非空 array")
        categories = []
    category_ids: set[str] = set()
    for index, category in enumerate(categories):
        if not isinstance(category, dict):
            errors.append(f"tag_taxonomy.categories[{index}] 必须是 object")
            continue
        extra_fields = sorted(set(category) - TAG_CATEGORY_FIELDS)
        if extra_fields:
            errors.append(f"tag_taxonomy.categories[{index}] 存在未知字段：" + "、".join(extra_fields))
        category_id = str(category.get("id", "")).strip()
        if not category_id:
            errors.append(f"tag_taxonomy.categories[{index}].id 不能为空")
            continue
        if not is_slug_id(category_id):
            errors.append(f"tag_taxonomy.categories.{category_id}.id 必须只包含小写字母、数字和下划线")
        if category_id in category_ids:
            errors.append(f"tag_taxonomy category id 重复：{category_id}")
        category_ids.add(category_id)
        for key in ["name", "description"]:
            if not str(category.get(key, "")).strip():
                errors.append(f"tag_taxonomy.categories.{category_id}.{key} 不能为空")

    tags = data.get("tags")
    if not isinstance(tags, list) or not tags:
        errors.append("tag_taxonomy.json tags 必须是非空 array")
        tags = []
    tag_ids: set[str] = set()
    alias_to_tag: dict[str, str] = {}
    for index, tag in enumerate(tags):
        if not isinstance(tag, dict):
            errors.append(f"tag_taxonomy.tags[{index}] 必须是 object")
            continue
        extra_fields = sorted(set(tag) - TAG_FIELDS)
        if extra_fields:
            errors.append(f"tag_taxonomy.tags[{index}] 存在未知字段：" + "、".join(extra_fields))
        tag_id = str(tag.get("id", "")).strip()
        if not tag_id:
            errors.append(f"tag_taxonomy.tags[{index}].id 不能为空")
            continue
        if tag_id in tag_ids:
            errors.append(f"tag_taxonomy tag id 重复：{tag_id}")
        tag_ids.add(tag_id)
        category = str(tag.get("category", "")).strip()
        if category not in category_ids:
            errors.append(f"tag_taxonomy.tags.{tag_id}.category 未登记：{category}")
        if not str(tag.get("description", "")).strip():
            errors.append(f"tag_taxonomy.tags.{tag_id}.description 不能为空")
        aliases = tag.get("aliases", [])
        if aliases is None:
            aliases = []
        if not isinstance(aliases, list):
            errors.append(f"tag_taxonomy.tags.{tag_id}.aliases 必须是 array")
            continue
        seen_aliases: set[str] = set()
        for alias in aliases:
            alias = str(alias).strip()
            if not alias:
                errors.append(f"tag_taxonomy.tags.{tag_id}.aliases 不能包含空值")
                continue
            if alias in seen_aliases:
                errors.append(f"tag_taxonomy.tags.{tag_id}.aliases 重复：{alias}")
            seen_aliases.add(alias)
            if alias == tag_id:
                errors.append(f"tag_taxonomy.tags.{tag_id}.aliases 不应重复主标签")
            if alias in tag_ids:
                errors.append(f"tag_taxonomy alias 已经是正式标签：{alias}")
            previous = alias_to_tag.get(alias)
            if previous and previous != tag_id:
                errors.append(f"tag_taxonomy alias 重复：{alias} 同时指向 {previous} 和 {tag_id}")
            alias_to_tag[alias] = tag_id

    if "公开安全" not in tag_ids:
        errors.append("tag_taxonomy.json 必须登记 公开安全")
    return errors


def taxonomy_tag_ids(data: dict[str, Any]) -> set[str]:
    return {str(tag.get("id", "")).strip() for tag in data.get("tags", []) if isinstance(tag, dict)}


def taxonomy_aliases(data: dict[str, Any]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for tag in data.get("tags", []):
        if not isinstance(tag, dict):
            continue
        tag_id = str(tag.get("id", "")).strip()
        for alias in tag.get("aliases", []) or []:
            alias = str(alias).strip()
            if alias and tag_id:
                aliases[alias] = tag_id
    return aliases


def _require_dict(data: dict[str, Any], key: str, errors: list[str]) -> dict[str, Any]:
    value = data.get(key)
    if not isinstance(value, dict) or not value:
        errors.append(f"{key} 必须是非空 object")
        return {}
    return value


def _require_list(data: dict[str, Any], key: str, errors: list[str]) -> list[Any]:
    value = data.get(key)
    if not isinstance(value, list) or not value:
        errors.append(f"{key} 必须是非空 array")
        return []
    return value


def is_slug_id(value: str) -> bool:
    return bool(SLUG_ID_RE.fullmatch(value))


def duplicate_values(values: list[str]) -> list[str]:
    return sorted({value for value in values if values.count(value) > 1})


def validate_string_list(value: Any, context: str, errors: list[str], *, min_items: int = 1) -> list[str]:
    if not isinstance(value, list) or len(value) < min_items:
        errors.append(f"{context} 必须是至少 {min_items} 项的 array")
        return []

    items: list[str] = []
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{context}[{index}] 不能是空白字符串")
            continue
        items.append(item.strip())

    duplicates = duplicate_values(items)
    if duplicates:
        errors.append(f"{context} 存在重复值：{', '.join(duplicates)}")
    return items


def validate_api_profile(profile: Any, context: str, *, ratio: str = "9:16", exact: bool = False) -> list[str]:
    errors: list[str] = []
    if not isinstance(profile, dict):
        return [f"{context}.api_profile 必须是 object"]

    extra_fields = sorted(set(profile) - API_PROFILE_FIELDS)
    if extra_fields:
        errors.append(f"{context}.api_profile 存在未知字段：" + "、".join(extra_fields))

    required = ["model", "size", "quality", "output_format", "background"]
    for key in required:
        if key not in profile:
            errors.append(f"{context}.api_profile 缺少 {key}")

    if profile.get("model") != "gpt-image-2":
        errors.append(f"{context}.api_profile.model 必须是 gpt-image-2")

    size = str(profile.get("size", "")).strip()
    if not size:
        errors.append(f"{context}.api_profile.size 不能为空")
    else:
        try:
            validation = validate_size_spec(size, require_9_16=ratio == "9:16", require_4_3=ratio == "4:3")
        except ValueError as exc:
            errors.append(f"{context}.api_profile.size 格式错误：{exc}")
        else:
            if exact and ratio == "9:16" and not validation.is_exact_9_16:
                errors.append(f"{context}.api_profile.size 必须是严格 9:16，例如 1008x1792")
            for item in validation.errors:
                errors.append(f"{context}.api_profile.size 不符合 gpt-image-2 规格：{item}")
            for item in validation.warnings:
                errors.append(f"{context}.api_profile.size 不符合本仓库 {ratio} 画幅约定：{item}")

    quality = profile.get("quality")
    if quality not in VALID_API_QUALITIES:
        errors.append(f"{context}.api_profile.quality 必须是 low / medium / high / auto")

    output_format = profile.get("output_format")
    if output_format not in VALID_API_OUTPUT_FORMATS:
        errors.append(f"{context}.api_profile.output_format 必须是 png / jpeg / webp")

    compression = profile.get("output_compression")
    if output_format in {"jpeg", "webp"}:
        if type(compression) is not int or not 0 <= compression <= 100:
            errors.append(f"{context}.api_profile.output_compression 在 jpeg/webp 时必须是 0-100 的整数")
    elif output_format == "png" and "output_compression" in profile:
        errors.append(f"{context}.api_profile.output_compression 不应和 png 一起使用")

    if profile.get("background") != "opaque":
        errors.append(f"{context}.api_profile.background 必须是 opaque")

    return errors


def validate_config(data: dict[str, Any], tag_taxonomy: dict[str, Any] | None = None) -> list[str]:
    errors: list[str] = []
    if data.get("$schema") != "prompt_packs.schema.json":
        errors.append("prompt_packs.json 的 $schema 应为 prompt_packs.schema.json")
    extra_fields = sorted(set(data) - CONFIG_FIELDS)
    if extra_fields:
        errors.append("prompt_packs.json 存在未知字段：" + "、".join(extra_fields))
    version = str(data.get("version", "")).strip()
    if not version:
        errors.append("prompt_packs.json 缺少 version")
    elif not CONFIG_VERSION_RE.match(version):
        errors.append(f"prompt_packs.json version 必须是日期前缀小写 slug：{version}")
    if not str(data.get("description", "")).strip():
        errors.append("prompt_packs.json 缺少 description")

    characters = _require_dict(data, "characters", errors)
    templates = _require_dict(data, "templates", errors)
    packs = _require_list(data, "packs", errors)
    global_constraints = _require_list(data, "global_quality_constraints", errors)
    known_tags: set[str] = set()
    tag_aliases: dict[str, str] = {}

    if tag_taxonomy is None:
        if DEFAULT_TAG_TAXONOMY.exists():
            try:
                tag_taxonomy = load_tag_taxonomy(DEFAULT_TAG_TAXONOMY)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"无法读取标签词表：{exc}")
        else:
            errors.append("缺少标签词表：配置/tag_taxonomy.json")
    if tag_taxonomy is not None:
        errors.extend(validate_tag_taxonomy(tag_taxonomy))
        known_tags = taxonomy_tag_ids(tag_taxonomy)
        tag_aliases = taxonomy_aliases(tag_taxonomy)

    for char_id, char in characters.items():
        if not is_slug_id(str(char_id)):
            errors.append(f"characters id 必须只包含小写字母、数字和下划线：{char_id}")
        if not isinstance(char, dict):
            errors.append(f"characters.{char_id} 必须是 object")
            continue
        extra_fields = sorted(set(char) - CHARACTER_FIELDS)
        if extra_fields:
            errors.append(f"characters.{char_id} 存在未知字段：" + "、".join(extra_fields))
        for key in REQUIRED_CHARACTER_KEYS:
            if key not in char:
                errors.append(f"characters.{char_id} 缺少 {key}")
        for key in ["display_name", "anchor", "hair", "lite_anchor"]:
            if not isinstance(char.get(key), str) or not char[key].strip():
                errors.append(f"characters.{char_id}.{key} 不能为空")
        validate_string_list(char.get("must_keep"), f"characters.{char_id}.must_keep", errors, min_items=3)
        validate_string_list(char.get("avoid"), f"characters.{char_id}.avoid", errors, min_items=2)
        if isinstance(char.get("must_keep"), list) and len(char["must_keep"]) < 3:
            errors.append(f"characters.{char_id}.must_keep 至少需要 3 个识别点")
        if isinstance(char.get("avoid"), list) and len(char["avoid"]) < 2:
            errors.append(f"characters.{char_id}.avoid 至少需要 2 个防串项")

    for template_id, template in templates.items():
        if not is_slug_id(str(template_id)):
            errors.append(f"templates id 必须只包含小写字母、数字和下划线：{template_id}")
        if not isinstance(template, dict):
            errors.append(f"templates.{template_id} 必须是 object")
            continue
        extra_fields = sorted(set(template) - TEMPLATE_FIELDS)
        if extra_fields:
            errors.append(f"templates.{template_id} 存在未知字段：" + "、".join(extra_fields))
        for key in REQUIRED_TEMPLATE_KEYS:
            if key not in template:
                errors.append(f"templates.{template_id} 缺少 {key}")
        for key in ["task_type", "lite_scene", "composition", "lighting", "material", "text_strategy", "safety"]:
            if not isinstance(template.get(key), str) or not template[key].strip():
                errors.append(f"templates.{template_id}.{key} 不能为空")
        safety = str(template.get("safety", ""))
        for term in ["非低俗", "不性感化"]:
            if term not in safety:
                errors.append(f"templates.{template_id}.safety 缺少 {term}")
        tags = template.get("tags")
        tag_values = validate_string_list(tags, f"templates.{template_id}.tags", errors)
        ratios = {"9:16", "4:3"}.intersection(tag_values)
        if len(ratios) != 1:
            errors.append(f"templates.{template_id}.tags 必须且只能包含一个画幅标签：9:16 或 4:3")
        else:
            ratio = next(iter(ratios))
            layout = str(template.get("composition", ""))
            if ratio not in layout or ("9:16" if ratio == "4:3" else "4:3") in layout:
                errors.append(f"templates.{template_id}.composition 与画幅标签 {ratio} 不一致")
        policy = template.get("aspect_policy")
        if policy not in ("exact", "near") or ("4:3" in ratios and policy != "exact"):
            errors.append(f"templates.{template_id}.aspect_policy 必须为 exact 或 near，横图只允许 exact")
        errors.extend(validate_api_profile(
            template.get("api_profile"), f"templates.{template_id}",
            ratio="4:3" if "4:3" in ratios else "9:16", exact=policy == "exact",
        ))
        if tag_values and "公开安全" not in tag_values:
            errors.append(f"templates.{template_id}.tags 必须包含 公开安全")
        if isinstance(tags, list):
            for tag in tags:
                tag_text = str(tag).strip()
                if not tag_text:
                    continue
                if known_tags and tag_text not in known_tags:
                    if tag_text in tag_aliases:
                        errors.append(f"templates.{template_id}.tags 使用了别名 {tag_text}，请改为正式标签 {tag_aliases[tag_text]}")
                    else:
                        errors.append(f"templates.{template_id}.tags 未登记到 配置/tag_taxonomy.json：{tag_text}")

    seen_pack_ids: set[str] = set()
    for index, pack in enumerate(packs):
        if not isinstance(pack, dict):
            errors.append(f"packs[{index}] 必须是 object")
            continue
        extra_fields = sorted(set(pack) - PACK_FIELDS)
        if extra_fields:
            errors.append(f"packs[{index}] 存在未知字段：" + "、".join(extra_fields))
        for key in REQUIRED_PACK_KEYS:
            if key not in pack:
                errors.append(f"packs[{index}] 缺少 {key}")
        pack_id = str(pack.get("id", ""))
        if not pack_id:
            errors.append(f"packs[{index}].id 不能为空")
            continue
        if not is_slug_id(pack_id):
            errors.append(f"packs.{pack_id}.id 必须只包含小写字母、数字和下划线")
        if pack_id in seen_pack_ids:
            errors.append(f"packs id 重复：{pack_id}")
        seen_pack_ids.add(pack_id)
        if pack.get("character") not in characters:
            errors.append(f"packs.{pack_id} 引用了不存在的角色：{pack.get('character')}")
        if pack.get("template") not in templates:
            errors.append(f"packs.{pack_id} 引用了不存在的模板：{pack.get('template')}")
        for key in ["title", "scene", "action", "lite_action"]:
            if not isinstance(pack.get(key), str) or not pack[key].strip():
                errors.append(f"packs.{pack_id}.{key} 不能为空")
        validate_string_list(pack.get("extra_constraints"), f"packs.{pack_id}.extra_constraints", errors)

    validate_string_list(global_constraints, "global_quality_constraints", errors)
    joined_global = "\n".join(str(item) for item in global_constraints)
    for term in ["不要混入", "不要水印", "不插画风"]:
        if term not in joined_global:
            errors.append(f"global_quality_constraints 缺少 {term}")

    return errors


def get_pack(data: dict[str, Any], pack_id: str) -> dict[str, Any]:
    for pack in data.get("packs", []):
        if pack.get("id") == pack_id:
            return pack
    similar = difflib.get_close_matches(pack_id, [p["id"] for p in data["packs"]], n=3)
    hint = "相近 ID：" + "、".join(similar) if similar else "请用 --list 查看可用 ID"
    raise KeyError(f"找不到提示词：{pack_id}。{hint}")


def format_api_profile(profile: dict[str, Any]) -> str:
    lines = []
    for key in API_PROFILE_ORDER:
        if key in profile:
            lines.append(f"{key}: {profile[key]}")
    return "\n".join(lines)


def task_instruction(template: dict[str, Any]) -> str:
    task = template["task_type"]
    if "手机随手拍" in template["tags"]:
        return f"生成一张写实手机照片，主题是「{task}」"
    return f"生成一张{task}"


def render_pack(data: dict[str, Any], pack_id: str, markdown: bool = False) -> str:
    pack = get_pack(data, pack_id)
    char = data["characters"][pack["character"]]
    template = data["templates"][pack["template"]]

    lines: list[str] = []
    if markdown:
        lines.append(f"# {pack['title']}")
        lines.append("")
        lines.append("## 推荐 API 参数")
        lines.append("")
        lines.append("```yaml")
        lines.append(format_api_profile(template["api_profile"]))
        lines.append("```")
        lines.append("")
        lines.extend([
            "<details>", "<summary>极简版 · 快速试拍</summary>", "",
            "```text", render_lite(data, pack_id).strip(), "```", "", "</details>", "",
            "<details>", "<summary>单段简版 · 先试构图</summary>", "",
            "```text", render_compact(data, pack_id).strip(), "```", "", "</details>", "",
        ])
        lines.append("## 提示词")
        lines.append("")
        lines.append("```text")

    lines.extend(
        [
            task_instruction(template) + "。",
            "",
            "主体锁定：",
            char["anchor"],
            "",
            "必须保留：",
        ]
    )
    lines.extend(f"- {item}" for item in char["must_keep"])
    lines.extend(["", "场景环境：", pack["scene"], "", "动作/表情：", pack["action"], ""])
    lines.extend(
        [
            "版式构图：",
            template["composition"],
            "",
            "光线色彩：",
            template["lighting"],
            "",
            "材质细节：",
            template["material"],
            "",
            "文字策略：",
            template["text_strategy"],
            "",
            "本镜头要求：",
            *[f"- {item}" for item in pack["extra_constraints"]],
            "",
            "安全约束：",
            template["safety"],
            "",
            "防串约束：",
        ]
    )
    lines.extend(f"- 不要混入{item}" for item in char["avoid"])
    lines.extend(["", "质量约束："])
    lines.extend(f"- {item}" for item in data.get("global_quality_constraints", []))

    if markdown:
        lines.append("```")
    return "\n".join(lines).rstrip() + "\n"


def render_lite(data: dict[str, Any], pack_id: str) -> str:
    pack = get_pack(data, pack_id)
    character = data["characters"][pack["character"]]
    template = data["templates"][pack["template"]]
    ratio = "4:3 横图" if "4:3" in template["tags"] else "9:16 竖构图"
    text = "无文字、无水印" if "无文字" in template["tags"] else "少量短中文，无商标和水印"
    return (
        f"{ratio}，写实摄影。成年 coser 演绎{character['lite_anchor']}。"
        f"{template['lite_scene']}{pack['lite_action']}"
        f"自然肤色，衣料真实，非低俗、不性感化，{text}。\n"
    )


def render_compact(data: dict[str, Any], pack_id: str) -> str:
    """One paragraph for quick composition trials, without API fields or the full exclusion list."""
    pack = get_pack(data, pack_id)
    char = data["characters"][pack["character"]]
    template = data["templates"][pack["template"]]
    parts = [
        task_instruction(template),
        char["anchor"], pack["scene"], pack["action"],
        template["composition"], template["lighting"], *pack["extra_constraints"],
        template["text_strategy"], template["safety"], "只保留这一套角色造型，写实呈现衣料纹理与自然肤色",
    ]
    return "。".join(part.strip().rstrip("。") for part in parts) + "。\n"


def render_pack_tags(data: dict[str, Any], pack: dict[str, Any]) -> list[str]:
    template = data["templates"][pack["template"]]
    raw_tags = [
        str(pack.get("character", "")),
        str(pack.get("template", "")),
        *[str(tag) for tag in template.get("tags", [])],
    ]
    tags: list[str] = []
    for tag in raw_tags:
        tag = tag.strip()
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def render_pack_record(data: dict[str, Any], pack_id: str) -> dict[str, Any]:
    pack = get_pack(data, pack_id)
    char = data["characters"][pack["character"]]
    template = data["templates"][pack["template"]]
    api_profile = dict(template["api_profile"])
    return {
        "id": pack["id"],
        "title": pack["title"],
        "character": {
            "id": pack["character"],
            "display_name": char["display_name"],
            "must_keep": char["must_keep"],
            "avoid": char["avoid"],
        },
        "template": {
            "id": pack["template"],
            "task_type": template["task_type"],
            "tags": template.get("tags", []),
            "api_profile": api_profile,
        },
        "api_profile": api_profile,
        "tags": render_pack_tags(data, pack),
        "scene": pack["scene"],
        "action": pack["action"],
        "extra_constraints": pack.get("extra_constraints", []),
        "prompt": render_pack(data, pack_id),
        "prompt_compact": render_compact(data, pack_id).strip(),
        "prompt_lite": render_lite(data, pack_id).strip(),
        "aspect_policy": template["aspect_policy"],
    }


def config_digest(data: dict[str, Any]) -> str:
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def render_json_bundle(data: dict[str, Any]) -> str:
    bundle = {
        "$schema": GENERATED_JSON_BUNDLE_SCHEMA,
        "source_config": "配置/prompt_packs.json",
        "source_config_sha256": config_digest(data),
        "generator": "工具/build_prompt_pack.py",
        "version": data.get("version", ""),
        "description": "Generated copy-ready Prompt Pack bundle. Do not edit by hand.",
        "pack_count": len(data.get("packs", [])),
        "characters": data.get("characters", {}),
        "templates": data.get("templates", {}),
        "packs": [render_pack_record(data, pack["id"]) for pack in data.get("packs", [])],
    }
    return json.dumps(bundle, ensure_ascii=False, indent=2) + "\n"


def render_json_bundle_schema() -> str:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/yujianwudi/ai-image-prompts/blob/main/生成提示词/prompt_packs.generated.schema.json",
        "title": "Generated AI Image Prompt Pack Bundle",
        "description": "Schema for generated copy-ready Prompt Pack bundle.",
        "type": "object",
        "required": [
            "$schema",
            "source_config",
            "source_config_sha256",
            "generator",
            "version",
            "description",
            "pack_count",
            "characters",
            "templates",
            "packs",
        ],
        "additionalProperties": False,
        "properties": {
            "$schema": {"type": "string", "const": GENERATED_JSON_BUNDLE_SCHEMA},
            "source_config": {"type": "string", "const": "配置/prompt_packs.json"},
            "source_config_sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
            "generator": {"type": "string", "const": "工具/build_prompt_pack.py"},
            "version": {"type": "string", "minLength": 1, "pattern": "\\S"},
            "description": {"type": "string", "minLength": 1, "pattern": "\\S"},
            "pack_count": {"type": "integer", "minimum": 1},
            "characters": {
                "type": "object",
                "minProperties": 1,
                "propertyNames": {"pattern": "^[a-z0-9_]+$"},
            },
            "templates": {
                "type": "object",
                "minProperties": 1,
                "propertyNames": {"pattern": "^[a-z0-9_]+$"},
            },
            "packs": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/generated_pack"}},
        },
        "$defs": {
            "string_list": {
                "type": "array",
                "minItems": 1,
                "uniqueItems": True,
                "items": {"type": "string", "minLength": 1, "pattern": "\\S"},
            },
            "generated_pack": {
                "type": "object",
                "required": [
                    "id",
                    "title",
                    "character",
                    "template",
                    "api_profile",
                    "tags",
                    "scene",
                    "action",
                    "extra_constraints",
                    "prompt_compact",
                    "prompt_lite",
                    "aspect_policy",
                    "prompt",
                ],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "pattern": "^[a-z0-9_]+$"},
                    "title": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "character": {"$ref": "#/$defs/generated_character_ref"},
                    "template": {"$ref": "#/$defs/generated_template_ref"},
                    "api_profile": {"$ref": "#/$defs/api_profile"},
                    "tags": {"$ref": "#/$defs/string_list"},
                    "scene": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "action": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "extra_constraints": {"$ref": "#/$defs/string_list"},
                    "prompt_compact": {"type": "string", "minLength": 1},
                    "prompt_lite": {"type": "string", "minLength": 1},
                    "aspect_policy": {"enum": ["exact", "near"]},
                    "prompt": {"type": "string", "minLength": 1, "pattern": "\\S"},
                },
            },
            "generated_character_ref": {
                "type": "object",
                "required": ["id", "display_name", "must_keep", "avoid"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "pattern": "^[a-z0-9_]+$"},
                    "display_name": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "must_keep": {"$ref": "#/$defs/string_list"},
                    "avoid": {"$ref": "#/$defs/string_list"},
                },
            },
            "generated_template_ref": {
                "type": "object",
                "required": ["id", "task_type", "tags", "api_profile"],
                "additionalProperties": False,
                "properties": {
                    "id": {"type": "string", "pattern": "^[a-z0-9_]+$"},
                    "task_type": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "tags": {"$ref": "#/$defs/string_list"},
                    "api_profile": {"$ref": "#/$defs/api_profile"},
                },
            },
            "api_profile": {
                "type": "object",
                "required": ["model", "size", "quality", "output_format", "background"],
                "additionalProperties": False,
                "properties": {
                    "model": {"type": "string", "const": "gpt-image-2"},
                    "size": {"type": "string", "pattern": "^[0-9]+x[0-9]+$"},
                    "quality": {"enum": ["low", "medium", "high", "auto"]},
                    "output_format": {"enum": ["png", "jpeg", "webp"]},
                    "output_compression": {"type": "integer", "minimum": 0, "maximum": 100},
                    "background": {"const": "opaque"},
                },
                "allOf": [
                    {
                        "if": {"properties": {"output_format": {"const": "png"}}, "required": ["output_format"]},
                        "then": {"not": {"required": ["output_compression"]}},
                    },
                    {
                        "if": {"properties": {"output_format": {"enum": ["jpeg", "webp"]}}, "required": ["output_format"]},
                        "then": {"required": ["output_compression"]},
                    },
                ],
            },
        },
    }
    return json.dumps(schema, ensure_ascii=False, indent=2) + "\n"


def render_api_request_payload(data: dict[str, Any], pack_id: str) -> dict[str, Any]:
    pack = get_pack(data, pack_id)
    template = data["templates"][pack["template"]]
    profile = dict(template["api_profile"])
    payload: dict[str, Any] = {
        "model": profile["model"],
        "prompt": render_pack(data, pack_id).strip(),
    }
    for key in API_PROFILE_ORDER:
        if key != "model" and key in profile:
            payload[key] = profile[key]
    return payload


def render_api_request_record(data: dict[str, Any], pack_id: str) -> dict[str, Any]:
    pack = get_pack(data, pack_id)
    return {
        "id": pack["id"],
        "title": pack["title"],
        "character": pack["character"],
        "template": pack["template"],
        "tags": render_pack_tags(data, pack),
        "source_config_sha256": config_digest(data),
        "request": render_api_request_payload(data, pack_id),
    }


def render_api_requests_jsonl(data: dict[str, Any]) -> str:
    lines = [
        json.dumps(render_api_request_record(data, pack["id"]), ensure_ascii=False, separators=(",", ":"))
        for pack in data.get("packs", [])
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def render_api_requests_schema() -> str:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/yujianwudi/ai-image-prompts/blob/main/生成提示词/prompt_packs.api_requests.schema.json",
        "title": "Generated Prompt Pack API Request JSONL Record",
        "description": "Schema for each JSON Lines record in prompt_packs.api_requests.jsonl.",
        "type": "object",
        "required": ["id", "title", "character", "template", "tags", "source_config_sha256", "request"],
        "additionalProperties": False,
        "properties": {
            "id": {"type": "string", "pattern": "^[a-z0-9_]+$"},
            "title": {"type": "string", "minLength": 1, "pattern": "\\S"},
            "character": {"type": "string", "pattern": "^[a-z0-9_]+$"},
            "template": {"type": "string", "pattern": "^[a-z0-9_]+$"},
            "tags": {"$ref": "#/$defs/string_list"},
            "source_config_sha256": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
            "request": {"$ref": "#/$defs/api_request"},
        },
        "$defs": {
            "string_list": {
                "type": "array",
                "minItems": 1,
                "uniqueItems": True,
                "items": {"type": "string", "minLength": 1, "pattern": "\\S"},
            },
            "api_request": {
                "type": "object",
                "required": ["model", "prompt", "size", "quality", "output_format", "background"],
                "additionalProperties": False,
                "properties": {
                    "model": {"type": "string", "const": "gpt-image-2"},
                    "prompt": {"type": "string", "minLength": 1, "pattern": "\\S"},
                    "size": {"type": "string", "pattern": "^[0-9]+x[0-9]+$"},
                    "quality": {"enum": ["low", "medium", "high", "auto"]},
                    "output_format": {"enum": ["png", "jpeg", "webp"]},
                    "output_compression": {"type": "integer", "minimum": 0, "maximum": 100},
                    "background": {"const": "opaque"},
                },
                "allOf": [
                    {
                        "if": {"properties": {"output_format": {"const": "png"}}, "required": ["output_format"]},
                        "then": {"not": {"required": ["output_compression"]}},
                    },
                    {
                        "if": {"properties": {"output_format": {"enum": ["jpeg", "webp"]}}, "required": ["output_format"]},
                        "then": {"required": ["output_compression"]},
                    },
                ],
            },
        },
    }
    return json.dumps(schema, ensure_ascii=False, indent=2) + "\n"


def render_prompt_feed(data: dict[str, Any]) -> str:
    """Flat, text-only feed. Never infer image provenance from a similar scene."""
    entries = []
    for pack in data["packs"]:
        template = data["templates"][pack["template"]]
        entries.append({
            "id": pack["id"],
            "title": pack["title"],
            "category": data["characters"][pack["character"]]["display_name"],
            "sub_category": template["task_type"],
            "mode": "generate",
            "needs_ref": False,
            "preview": "",
            "author": "yujianwudi/ai-image-prompts",
            "tags": render_pack_tags(data, pack),
            "size": template["api_profile"]["size"],
            "prompt": render_pack(data, pack["id"]).strip(),
            "prompt_compact": render_compact(data, pack["id"]).strip(),
            "prompt_lite": render_lite(data, pack["id"]).strip(),
            "aspect_policy": template["aspect_policy"],
        })
    return json.dumps(entries, ensure_ascii=False, indent=2) + "\n"


def render_csv_index(data: dict[str, Any]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        [
            "id",
            "title",
            "character_id",
            "character",
            "template_id",
            "template_type",
            "api_model",
            "api_size",
            "api_quality",
            "api_output_format",
            "api_output_compression",
            "api_background",
            "tags",
            "file",
        ]
    )
    characters = data.get("characters", {})
    templates = data.get("templates", {})
    for pack in data.get("packs", []):
        char = characters.get(pack.get("character"), {})
        template = templates.get(pack.get("template"), {})
        api_profile = template.get("api_profile", {})
        writer.writerow(
            [
                pack.get("id", ""),
                pack.get("title", ""),
                pack.get("character", ""),
                char.get("display_name", ""),
                pack.get("template", ""),
                template.get("task_type", ""),
                api_profile.get("model", ""),
                api_profile.get("size", ""),
                api_profile.get("quality", ""),
                api_profile.get("output_format", ""),
                api_profile.get("output_compression", ""),
                api_profile.get("background", ""),
                ";".join(render_pack_tags(data, pack)),
                generated_filename(str(pack.get("id", ""))),
            ]
        )
    return buffer.getvalue()


def generated_filename(pack_id: str) -> str:
    return f"{pack_id}.md"


def render_coverage_matrix(data: dict[str, Any]) -> str:
    templates = list(data.get("templates", {}).items())
    characters = list(data.get("characters", {}).items())
    pack_lookup: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for pack in data.get("packs", []):
        pack_lookup.setdefault((pack["character"], pack["template"]), []).append(pack)

    lines = [
        "# Prompt Pack 覆盖矩阵",
        "",
        "这个矩阵由 `工具/build_prompt_pack.py --all` 自动生成，用来观察每个角色已经覆盖了哪些输出类型。",
        "如果要补齐缺口，请优先修改 `配置/prompt_packs.json`，再重新导出。",
        "",
        "## 角色 × 输出类型",
        "",
    ]
    header = ["输出类型"] + [char["display_name"] for _, char in characters] + ["角色覆盖"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join(["---"] * len(header)) + " |")

    missing_lines: list[str] = []
    for template_id, template in templates:
        row = [template["task_type"]]
        count = 0
        for char_id, char in characters:
            packs = pack_lookup.get((char_id, template_id), [])
            if packs:
                count += 1
                links = [f"[{pack['title']}]({generated_filename(pack['id'])})" for pack in packs]
                row.append("<br>".join(links))
            else:
                row.append("—")
                missing_lines.append(f"- {char['display_name']}：{template['task_type']}")
        row.append(f"{count} / {len(characters)}")
        lines.append("| " + " | ".join(row) + " |")

    lines.extend(["", "## 当前缺口", ""])
    if missing_lines:
        lines.extend(missing_lines)
    else:
        lines.append("所有角色已覆盖全部输出类型。")
    lines.append("")
    return "\n".join(lines)


def render_tag_index(data: dict[str, Any]) -> str:
    tag_map: dict[str, list[dict[str, Any]]] = {}
    for pack in data.get("packs", []):
        for tag in render_pack_tags(data, pack):
            tag_map.setdefault(tag, []).append(pack)

    lines = [
        "# Prompt Pack 标签索引",
        "",
        "这个索引由 `工具/build_prompt_pack.py --all` 自动生成，用来按 tag 快速查找 Prompt Pack。",
        "如果要修改标签，请优先修改 `配置/prompt_packs.json` 中的 `templates.*.tags`，再重新导出。",
        "",
        "## 使用命令",
        "",
        "```powershell",
        "python 工具/build_prompt_pack.py --tag 公开安全",
        "python 工具/build_prompt_pack.py --tag 商业海报",
        "```",
        "",
        "## 标签 × Prompt Pack",
        "",
        "| Tag | 数量 | Prompt Packs |",
        "| --- | ---: | --- |",
    ]
    for tag in sorted(tag_map):
        packs = tag_map[tag]
        links = [f"[`{pack['id']}`]({generated_filename(pack['id'])})" for pack in packs]
        lines.append(f"| `{tag}` | {len(packs)} | " + "<br>".join(links) + " |")
    lines.append("")
    return "\n".join(lines)


def render_tag_coverage_matrix(data: dict[str, Any], tag_taxonomy: dict[str, Any] | None = None) -> str:
    if tag_taxonomy is None:
        tag_taxonomy = load_tag_taxonomy(DEFAULT_TAG_TAXONOMY) if DEFAULT_TAG_TAXONOMY.exists() else {"tags": []}

    characters = data.get("characters", {})
    templates = data.get("templates", {})
    packs = data.get("packs", [])

    category_names = {
        str(category.get("id", "")): str(category.get("name", category.get("id", "")))
        for category in tag_taxonomy.get("categories", [])
        if isinstance(category, dict)
    }
    official_tags = [tag for tag in tag_taxonomy.get("tags", []) if isinstance(tag, dict)]
    official_tag_ids = [str(tag.get("id", "")).strip() for tag in official_tags if str(tag.get("id", "")).strip()]
    used_tag_ids = sorted({str(tag) for template in templates.values() for tag in template.get("tags", [])})
    tag_order = official_tag_ids + [tag for tag in used_tag_ids if tag not in official_tag_ids]

    tag_meta = {str(tag.get("id", "")).strip(): tag for tag in official_tags}

    lines = [
        "# Prompt Pack 标签覆盖矩阵",
        "",
        "这个矩阵由 `工具/build_prompt_pack.py --all` 自动生成，用来检查 tags 在模板、角色和 Prompt Pack 中的覆盖情况。",
        "新增标签前请先登记到 `配置/tag_taxonomy.json`，再写入 `配置/prompt_packs.json`。",
        "",
        "## Tag × 角色覆盖",
        "",
    ]
    header = ["Tag", "分类", "模板数量", "Prompt Pack 数量"] + [char["display_name"] for char in characters.values()] + ["模板"]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join(["---"] * len(header)) + " |")

    unused_tags: list[str] = []
    for tag_id in tag_order:
        tagged_templates = [
            (template_id, template)
            for template_id, template in templates.items()
            if tag_id in template.get("tags", [])
        ]
        tagged_template_ids = {template_id for template_id, _template in tagged_templates}
        tagged_packs = [pack for pack in packs if str(pack.get("template", "")) in tagged_template_ids]
        char_counts = {
            char_id: sum(1 for pack in tagged_packs if pack.get("character") == char_id)
            for char_id in characters
        }
        if not tagged_templates:
            unused_tags.append(tag_id)
        meta = tag_meta.get(tag_id, {})
        category_id = str(meta.get("category", "未登记"))
        category = category_names.get(category_id, category_id)
        template_links = [
            f"`{template_id}`"
            for template_id, _template in tagged_templates
        ]
        row = [
            f"`{tag_id}`",
            category,
            str(len(tagged_templates)),
            str(len(tagged_packs)),
            *[str(char_counts[char_id]) for char_id in characters],
            "<br>".join(template_links) if template_links else "—",
        ]
        lines.append("| " + " | ".join(row) + " |")

    lines.extend(["", "## 未使用的正式标签", ""])
    if unused_tags:
        lines.extend(f"- `{tag}`" for tag in unused_tags)
    else:
        lines.append("无。")
    lines.append("")
    return "\n".join(lines)


def render_generated_index(data: dict[str, Any]) -> str:
    templates = list(data.get("templates", {}).items())
    characters = list(data.get("characters", {}).items())
    lookup: dict[tuple[str, str], list[str]] = {}
    for pack in data["packs"]:
        lookup.setdefault((pack["character"], pack["template"]), []).append(pack["id"])
    lines = [
        "# 自动生成提示词",
        "",
        "## 快速复制入口",
        "",
        "点角色名打开提示词。极简版用于试拍，单段简版用于日常出图，完整版用于控制细节。参数单独填写。",
        "",
        f"[纯文本源 {GENERATED_FEED}]({GENERATED_FEED}) · [按标签查找]({GENERATED_TAG_INDEX}) · [画幅与拍法](../模板/19-六种实拍场景.md)",
        "",
        "### 按角色 × 用途",
        "",
    ]
    # Keep the width proportional to characters, not the growing number of scenes.
    header = ["用途", "画幅 / 尺寸"] + [char["display_name"].split()[0] for _, char in characters]
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join(["---"] * len(header)) + " |")
    for template_id, template in templates:
        size = template["api_profile"]["size"]
        row = [template["task_type"], f"{validate_size_spec(size).ratio_label} · `{size}`"]
        for char_id, char in characters:
            ids = lookup.get((char_id, template_id), [])
            label = char["display_name"].split()[0]
            row.append("<br>".join(
                f"[{label}]({generated_filename(pid)})" for pid in ids
            ) or "—")
        lines.append("| " + " | ".join(row) + " |")

    lines.extend(
        [
            "",
            "### 命令行复制",
            "",
            "```powershell",
            'python 工具/build_prompt_pack.py --search "流萤 海鸥"',
            "python 工具/build_prompt_pack.py furina_convention_phone",
            "python 工具/build_prompt_pack.py firefly_sea_gulls --format compact",
            "python 工具/build_prompt_pack.py citlali_readme_preview",
            "python 工具/build_prompt_pack.py dori_character_card",
            "```",
            "",
            "输出 Markdown 文件：",
            "",
            "```powershell",
            "python 工具/build_prompt_pack.py dori_commercial_poster --format markdown --out 示例/自动生成-多莉商业海报.md",
            "```",
            "",
            "输出 JSON 给脚本或前端使用：",
            "",
            "```powershell",
            "python 工具/build_prompt_pack.py furina_convention_phone --format json",
            "```",
            "",
            "输出可直接接 API 的单条请求 JSON：",
            "",
            "```powershell",
            "python 工具/build_prompt_pack.py furina_convention_phone --format api-json",
            "```",
            "",
            "每个 Markdown 文件顶部都会给出 `gpt-image-2` 推荐 API 参数；纯文本输出仍只保留可复制提示词，JSON 输出会包含 `api_profile`，`api-json` 输出只保留请求 payload，方便脚本直接取 `model` / `prompt` / `size` / `quality` / `output_format`。",
        ]
    )

    lines.extend(
        [
            "",
            "此目录由 `配置/prompt_packs.json` 生成，不要手改。维护时运行 `python 工具/run_quality_gate.py --refresh-generated`。",
            "",
            "## 覆盖矩阵",
            "",
            "- [`覆盖矩阵.md`](覆盖矩阵.md)：查看每个角色已覆盖/未覆盖的输出类型。",
            f"- [`{GENERATED_TAG_INDEX}`]({GENERATED_TAG_INDEX})：按 tags 查找 Prompt Pack。",
            f"- [`{GENERATED_TAG_COVERAGE_MATRIX}`]({GENERATED_TAG_COVERAGE_MATRIX})：查看每个正式 tag 覆盖了哪些模板、角色和 Prompt Pack。",
            f"- [`{GENERATED_JSON_BUNDLE}`]({GENERATED_JSON_BUNDLE})：全部 Prompt Pack 的机器可读 JSON bundle，包含 `source_config_sha256`、tags 和 `api_profile` 方便核对来源配置并直接接 API。",
            f"- [`{GENERATED_JSON_BUNDLE_SCHEMA}`]({GENERATED_JSON_BUNDLE_SCHEMA})：JSON bundle 的结构说明。",
            f"- [`{GENERATED_API_REQUESTS_JSONL}`]({GENERATED_API_REQUESTS_JSONL})：全部 Prompt Pack 的逐行 API 请求草稿，适合批量脚本逐行读取。",
            f"- [`{GENERATED_API_REQUESTS_SCHEMA}`]({GENERATED_API_REQUESTS_SCHEMA})：API 请求 JSONL 每一行的结构说明。",
            f"- [`{GENERATED_CSV_INDEX}`]({GENERATED_CSV_INDEX})：可用表格软件打开的 Prompt Pack 索引，含 tags 列方便筛选。",
            "",
            "## 文件列表",
            "",
            "| Prompt Pack | 文件 | 说明 |",
            "| --- | --- | --- |",
        ]
    )
    for pack in data.get("packs", []):
        pack_id = pack["id"]
        filename = generated_filename(pack_id)
        lines.append(f"| `{pack_id}` | [`{filename}`]({filename}) | {pack['title']} |")
    lines.append("")
    return "\n".join(lines)


def render_exports(data: dict[str, Any]) -> dict[str, str]:
    files = {
        "README.md": render_generated_index(data),
        "覆盖矩阵.md": render_coverage_matrix(data),
        GENERATED_TAG_INDEX: render_tag_index(data),
        GENERATED_TAG_COVERAGE_MATRIX: render_tag_coverage_matrix(data),
        GENERATED_FEED: render_prompt_feed(data),
        GENERATED_JSON_BUNDLE: render_json_bundle(data),
        GENERATED_JSON_BUNDLE_SCHEMA: render_json_bundle_schema(),
        GENERATED_API_REQUESTS_JSONL: render_api_requests_jsonl(data),
        GENERATED_API_REQUESTS_SCHEMA: render_api_requests_schema(),
        GENERATED_CSV_INDEX: render_csv_index(data),
    }
    existing = {f.casefold() for f in files}
    for pack in data["packs"]:
        name = generated_filename(pack["id"])
        if name.casefold() in existing:
            raise ValueError(f"导出文件重名：{name}")
        existing.add(name.casefold())
        files[name] = render_pack(data, pack["id"], markdown=True)
    return files


def check_publishable(data: dict[str, Any]) -> None:
    errors = validate_config(data)
    if errors:
        raise ValueError("配置未通过校验：" + "；".join(errors))
    # Do not replace a good set if a newly edited prompt fails role or style checks.
    from audit_character_prompts import audit
    from lint_prompt_quality import lint, load_rules

    errors = audit(data).errors + lint(data, load_rules()).errors
    if errors:
        raise ValueError("提示词预检失败：" + "；".join(errors))


def export_all(data: dict[str, Any], out_dir: Path = DEFAULT_OUTPUT_DIR) -> list[Path]:
    check_publishable(data)
    return publish(out_dir, render_exports(data))


def list_packs(data: dict[str, Any]) -> str:
    rows = ["可用 Prompt Pack："]
    for pack in data.get("packs", []):
        char = data["characters"].get(pack.get("character"), {})
        template = data["templates"].get(pack.get("template"), {})
        rows.append(
            f"- {pack.get('id')}：{pack.get('title')} / {char.get('display_name', pack.get('character'))} / {template.get('task_type', pack.get('template'))}"
        )
    return "\n".join(rows) + "\n"


def normalize_search(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def search_aliases() -> dict[str, str]:
    aliases = taxonomy_aliases(load_tag_taxonomy(DEFAULT_TAG_TAXONOMY))
    return {normalize_search(k): normalize_search(v) for k, v in aliases.items()}


def positive_terms(data: dict[str, Any], pack: dict[str, Any]) -> str:
    template = data["templates"][pack["template"]]
    char = data["characters"][pack["character"]]
    return normalize_search(" ".join([
        pack["id"], pack["title"], char["display_name"], char["anchor"], char["hair"], *char["must_keep"],
        template["task_type"], template["api_profile"]["size"], *render_pack_tags(data, pack),
        template["aspect_policy"], pack["scene"], pack["action"], pack["lite_action"],
        template["lite_scene"], template["composition"], template["lighting"], template["material"],
    ]))


def search_packs(data: dict[str, Any], query: str, tag: str = "") -> list[dict[str, Any]]:
    aliases = search_aliases()
    tag = normalize_search(tag)
    tag = aliases.get(tag, tag)
    terms = [aliases.get(word, word) for word in normalize_search(query).split()]
    matches = []
    for pack in data["packs"]:
        if tag and tag not in {normalize_search(v) for v in render_pack_tags(data, pack)}:
            continue
        text = positive_terms(data, pack)
        if all(word in text for word in terms):
            matches.append(pack)
    return matches


def list_packs_by_tag(data: dict[str, Any], tag: str, query: str = "") -> str:
    matches = search_packs(data, query, tag)
    rows = [f"搜索 `{query or '全部'}`（标签：{tag or '全部'}，{len(matches)} 条）："]
    if not matches:
        rows.append("- 未找到。请减少关键词，或用 --list 查看全部；可试「角色卡」「横屏」「夜景」。")
    for p in matches:
        template = data["templates"][p["template"]]
        rows.append(f"- {p['id']}：{p['title']} / {template['task_type']} / {template['api_profile']['size']}")
    return "\n".join(rows) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a copy-ready prompt from 配置/prompt_packs.json")
    parser.add_argument("pack_id", nargs="?", help="Prompt Pack id, for example: furina_convention_phone")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to prompt_packs.json")
    parser.add_argument("--list", action="store_true", help="List available Prompt Packs")
    parser.add_argument("--search", help="Match all space-separated keywords, optionally within --tag")
    parser.add_argument("--tag", help="Match a registered tag, alias, role or template ID")
    parser.add_argument("--validate", action="store_true", help="Validate config and exit")
    parser.add_argument("--all", action="store_true", help="Export every Prompt Pack as Markdown")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Directory for --all exports")
    parser.add_argument("--format", choices=["text", "lite", "compact", "markdown", "json", "api-json"], default="text", help="Output format")
    parser.add_argument("--out", type=Path, help="Write output to a file")
    args = parser.parse_args()
    listing = args.list or args.search is not None or args.tag is not None
    if sum((listing, bool(args.pack_id), args.validate, args.all)) != 1:
        parser.error("选择一个操作：提示词 ID、列表/搜索、--validate 或 --all")
    if listing and args.format not in ("text", "json"):
        parser.error("搜索和列表仅支持 --format text 或 json")
    if (args.validate or args.all) and (args.out or args.format != "text"):
        parser.error("--all 和 --validate 不能与 --out / --format 组合，批量导出请用 --out-dir")
    if not args.all and args.out_dir != DEFAULT_OUTPUT_DIR:
        parser.error("--out-dir 只适用于 --all")
    return args


def run(args: argparse.Namespace) -> int:
    data = load_config(args.config)
    errors = validate_config(data)
    if errors:
        print("配置校验失败：")
        for item in errors:
            print(f"- {item}")
        return 1

    if args.validate:
        print("OK：Prompt Pack 配置通过校验。")
        return 0

    if args.all:
        out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
        written = export_all(data, out_dir)
        print(f"已导出 {len(written)} 个文件到：{out_dir}")
        for path in written:
            print(f"- {path}")
        return 0

    if args.pack_id is None:
        if args.format == "json":
            matches = search_packs(data, args.search or "", args.tag or "")
            output = json.dumps([render_pack_record(data, p["id"]) for p in matches], ensure_ascii=False, indent=2) + "\n"
        elif args.tag is not None or args.search is not None:
            output = list_packs_by_tag(data, args.tag or "", args.search or "")
        else:
            output = list_packs(data)
    elif args.format == "lite":
        output = render_lite(data, args.pack_id)
    elif args.format == "compact":
        output = render_compact(data, args.pack_id)
    elif args.format == "json":
        output = json.dumps(render_pack_record(data, args.pack_id), ensure_ascii=False, indent=2) + "\n"
    elif args.format == "api-json":
        output = json.dumps(render_api_request_payload(data, args.pack_id), ensure_ascii=False, indent=2) + "\n"
    else:
        output = render_pack(data, args.pack_id, markdown=args.format == "markdown")
    if args.out:
        out_path = args.out if args.out.is_absolute() else ROOT / args.out
        atomic_text(out_path, output, backup=True)
        print(f"已写入：{out_path}")
    else:
        print(output, end="")
    return 0


def main() -> int:
    configure_stdout()
    try:
        return run(parse_args())
    except (OSError, ValueError, KeyError) as exc:
        print(f"未完成：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
