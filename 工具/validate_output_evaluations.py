from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import date as date_type
from pathlib import Path
from typing import Any

from build_prompt_pack import DEFAULT_CONFIG, load_config
from safe_publish import digest

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EVALUATIONS = ROOT / "评估" / "output_evaluations.example.json"
DEFAULT_SCHEMA = ROOT / "评估" / "output_evaluations.schema.json"
DEFAULT_FAILURE_FIX_LEXICON = ROOT / "评估" / "failure_fix_lexicon.json"

SCORE_LIMITS = {
    "role_consistency": 25,
    "composition_ratio": 15,
    "material_detail": 15,
    "scene_match": 10,
    "public_safety": 15,
    "text_ui": 10,
    "delivery_usefulness": 10,
}
DECISIONS = {"keep", "edit", "regenerate", "reject"}
DATE_RE = re.compile(r"^20[0-9]{2}-[0-9]{2}-[0-9]{2}$")
EVALUATION_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
IMAGE_FILE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
TOP_LEVEL_FIELDS = {"$schema", "version", "description", "evaluations"}
EVALUATION_FIELDS = {
    "id",
    "date",
    "prompt_pack",
    "character",
    "image_file",
    "scores",
    "total_score",
    "public_safe",
    "decision",
    "failure_ids",
    "issues",
    "next_action",
    "notes",
    "status", "source", "variant", "prompt_sha256", "image_sha256", "model", "size", "task_id",
}


@dataclass(frozen=True)
class EvaluationValidationResult:
    errors: list[str]
    warnings: list[str]
    rows: list[list[str]]


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} 根节点必须是 JSON object")
    return data


def validate_schema_file(schema_path: Path = DEFAULT_SCHEMA) -> list[str]:
    errors: list[str] = []
    if not schema_path.exists():
        return [f"缺少出图评分 schema：{schema_path}"]
    try:
        schema = load_json(schema_path)
    except Exception as exc:  # noqa: BLE001
        return [f"出图评分 schema 无法读取：{exc}"]
    for key in ["$schema", "$id", "title", "type", "required", "properties", "$defs"]:
        if key not in schema:
            errors.append(f"出图评分 schema 缺少字段：{key}")
    if schema.get("additionalProperties") is not False:
        errors.append("出图评分 schema 根节点应设置 additionalProperties=false")
    for key in ["$schema", "version", "description", "evaluations"]:
        if key not in schema.get("properties", {}):
            errors.append(f"出图评分 schema.properties 缺少：{key}")
    for key in ["version", "description"]:
        prop = schema.get("properties", {}).get(key, {})
        if prop.get("minLength") != 1 or prop.get("pattern") != "\\S":
            errors.append(f"出图评分 schema.properties.{key} 应设置 minLength=1 且 pattern=\\S")
    evaluation_schema = schema.get("$defs", {}).get("evaluation", {})
    if evaluation_schema.get("additionalProperties") is not False:
        errors.append("出图评分 schema.evaluation 应设置 additionalProperties=false")
    evaluation_props = evaluation_schema.get("properties", {})
    for key in ["prompt_pack", "character", "scores", "total_score", "decision", "failure_ids"]:
        if key not in evaluation_props:
            errors.append(f"出图评分 schema.evaluation.properties 缺少：{key}")
    if evaluation_props.get("id", {}).get("pattern") != EVALUATION_ID_RE.pattern:
        errors.append("出图评分 schema.evaluation.properties.id 应限制为小写 slug")
    image_pattern = evaluation_props.get("image_file", {}).get("pattern", "")
    if "jpg" not in image_pattern or "webp" not in image_pattern:
        errors.append("出图评分 schema.evaluation.properties.image_file 应限制为图片文件后缀")
    issues_items = evaluation_props.get("issues", {}).get("items", {})
    if issues_items.get("minLength") != 1 or issues_items.get("pattern") != "\\S":
        errors.append("出图评分 schema.evaluation.properties.issues.items 应设置 minLength=1 且 pattern=\\S")
    for key in ["next_action", "notes"]:
        prop = evaluation_props.get(key, {})
        if prop.get("minLength") != 1 or prop.get("pattern") != "\\S":
            errors.append(f"出图评分 schema.evaluation.properties.{key} 应设置 minLength=1 且 pattern=\\S")
    if evaluation_props.get("failure_ids", {}).get("uniqueItems") is not True:
        errors.append("出图评分 schema.evaluation.properties.failure_ids 应设置 uniqueItems=true")
    return errors


def reviewed_trials(document: dict[str, Any]) -> list[dict[str, Any]]:
    """Unclassified legacy records remain readable but never imply a real run."""
    return [r for r in document.get("evaluations", []) if isinstance(r, dict)
            and r.get("status") == "reviewed" and r.get("source") == "trial"]


def rule_applies(rule: dict[str, Any], pack: dict[str, Any]) -> bool:
    roles = rule.get("applies_to", [])
    return ("all" in roles or pack.get("character") in roles) and (
        "templates" not in rule or pack.get("template") in rule["templates"]
    )


def report_path(file: Path, report: Path, default: Path) -> Path:
    """Keep a private log's report next to it, not in the public example files."""
    if file.resolve() != DEFAULT_EVALUATIONS.resolve() and report.resolve() == default.resolve():
        return file.with_name(f"{file.stem}.{default.name}")
    if file.resolve() == report.resolve():
        raise ValueError("报告路径与输入日志相同")
    return report


def validate_document(
    document: dict[str, Any],
    config: dict[str, Any],
    root: Path = ROOT,
    failure_lexicon: dict[str, Any] | None = None,
) -> EvaluationValidationResult:
    errors = validate_schema_file()
    warnings: list[str] = []
    rows: list[list[str]] = []
    if failure_lexicon is None:
        failure_lexicon = load_json(DEFAULT_FAILURE_FIX_LEXICON)
    rules = {
        str(rule.get("id", "")): rule
        for rule in failure_lexicon.get("rules", [])
        if isinstance(rule, dict) and rule.get("id")
    }

    if document.get("$schema") != "output_evaluations.schema.json":
        errors.append("出图评分记录 $schema 必须是 output_evaluations.schema.json")
    top_level_extra = sorted(set(document) - TOP_LEVEL_FIELDS)
    if top_level_extra:
        errors.append(f"出图评分记录存在未知顶层字段：{', '.join(top_level_extra)}")
    for key in ["version", "description"]:
        value = document.get(key)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"出图评分记录缺少 {key}")

    evaluations = document.get("evaluations")
    if not isinstance(evaluations, list) or not evaluations:
        errors.append("出图评分记录 evaluations 必须是非空 array")
        return EvaluationValidationResult(errors, warnings, rows)

    packs = {pack.get("id"): pack for pack in config.get("packs", []) if pack.get("id")}
    characters = config.get("characters", {})
    seen_ids: set[str] = set()

    for index, item in enumerate(evaluations):
        if not isinstance(item, dict):
            errors.append(f"evaluations[{index}] 必须是 object")
            continue
        eval_id = str(item.get("id", ""))
        context = eval_id or f"evaluations[{index}]"
        extra_fields = sorted(set(item) - EVALUATION_FIELDS)
        if extra_fields:
            errors.append(f"{context} 存在未知字段：{', '.join(extra_fields)}")
        if not eval_id:
            errors.append(f"evaluations[{index}] 缺少 id")
        elif not EVALUATION_ID_RE.match(eval_id):
            errors.append(f"{eval_id} id 必须是小写 slug：{eval_id}")
        if eval_id in seen_ids:
            errors.append(f"出图评分 id 重复：{eval_id}")
        seen_ids.add(eval_id)

        if "status" in item or "source" in item:
            if item.get("status") not in ("draft", "reviewed") or item.get("source") not in ("trial", "example"):
                errors.append(f"{eval_id} 请同时指定 status=draft/reviewed 与 source=trial/example")
        else:
            warnings.append(f"{eval_id} 未标明来源和状态，暂不计入正式统计")
        if "variant" in item and item["variant"] not in ("full", "compact", "lite", "custom"):
            errors.append(f"{eval_id} 未知提示词版本")
        for field in ("image_sha256", "prompt_sha256"):
            if field in item and not re.fullmatch(r"[a-f0-9]{64}", str(item[field])):
                errors.append(f"{eval_id} {field} 摘要无效")
        for field in ("model", "task_id"):
            if field in item and (not isinstance(item[field], str) or not item[field].strip()):
                errors.append(f"{eval_id} {field} 不能为空")
        if "size" in item and not re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", str(item["size"])):
            errors.append(f"{eval_id} size 应为 WIDTHxHEIGHT")

        date_text = str(item.get("date", ""))
        if not DATE_RE.match(date_text):
            errors.append(f"{eval_id} date 必须是 YYYY-MM-DD：{date_text}")
        else:
            try:
                date_type.fromisoformat(date_text)
            except ValueError:
                errors.append(f"{eval_id} date 不是有效日期：{date_text}")

        prompt_pack = str(item.get("prompt_pack", ""))
        pack = packs.get(prompt_pack)
        if not pack:
            errors.append(f"{eval_id} 引用不存在的 Prompt Pack：{prompt_pack}")

        character = str(item.get("character", ""))
        if character not in characters:
            errors.append(f"{eval_id} 引用不存在的角色：{character}")
        if pack and character and character != pack.get("character"):
            errors.append(f"{eval_id} character 与 prompt_pack 不一致：{character} != {pack.get('character')}")

        image_file = str(item.get("image_file", ""))
        if not image_file:
            errors.append(f"{eval_id} 缺少 image_file")
        elif Path(image_file).anchor or ".." in Path(image_file).parts:
            errors.append(f"{eval_id} image_file 不能是绝对路径或包含上级目录：{image_file}")
        else:
            image_path = root / image_file
            if image_path.suffix.lower() not in IMAGE_FILE_SUFFIXES:
                errors.append(f"{eval_id} image_file 必须是图片文件：{image_file}")
            elif not image_path.is_file():
                errors.append(f"{eval_id} image_file 不存在：{image_file}")
            elif item.get("image_sha256") and digest(image_path.read_bytes()) != item["image_sha256"]:
                errors.append(f"{eval_id} 图片与原记录摘要不符：{image_file}")

        scores = item.get("scores")
        score_sum = 0
        if not isinstance(scores, dict):
            errors.append(f"{eval_id} scores 必须是 object")
        else:
            for key, max_value in SCORE_LIMITS.items():
                value = scores.get(key)
                if type(value) is not int:
                    errors.append(f"{eval_id} scores.{key} 必须是 integer")
                    continue
                if value < 0 or value > max_value:
                    errors.append(f"{eval_id} scores.{key} 必须在 0-{max_value}：{value}")
                score_sum += value
            extra_keys = sorted(set(scores) - set(SCORE_LIMITS))
            if extra_keys:
                errors.append(f"{eval_id} scores 存在未知字段：{', '.join(extra_keys)}")

        total_score = item.get("total_score")
        if type(total_score) is not int:
            errors.append(f"{eval_id} total_score 必须是 integer")
        elif total_score != score_sum:
            errors.append(f"{eval_id} total_score 应等于 scores 总和 {score_sum}，当前 {total_score}")

        public_safe = item.get("public_safe")
        if not isinstance(public_safe, bool):
            errors.append(f"{eval_id} public_safe 必须是 boolean")
        safety_score = scores.get("public_safety") if isinstance(scores, dict) else None
        if public_safe is True and type(safety_score) is int and safety_score < 12:
            warnings.append(f"{eval_id} public_safe=true，但 public_safety 低于 12")

        decision = str(item.get("decision", ""))
        if decision not in DECISIONS:
            errors.append(f"{eval_id} decision 必须是 {', '.join(sorted(DECISIONS))} 之一")
        if isinstance(total_score, int) and total_score >= 80 and decision in {"regenerate", "reject"}:
            warnings.append(f"{eval_id} 总分较高但 decision={decision}，请确认是否需要重生成或拒绝")

        failure_ids = item.get("failure_ids")
        if not isinstance(failure_ids, list):
            errors.append(f"{eval_id} failure_ids 必须是 array")
        else:
            seen_failure_ids: set[str] = set()
            for failure_id in failure_ids:
                if not isinstance(failure_id, str) or not failure_id.strip():
                    errors.append(f"{eval_id} failure_ids 不能包含空值")
                    continue
                if failure_id in seen_failure_ids:
                    errors.append(f"{eval_id} failure_ids 重复：{failure_id}")
                seen_failure_ids.add(failure_id)
                if failure_id not in rules:
                    errors.append(f"{eval_id} failure_ids 引用不存在的失败类型：{failure_id}")
                elif pack and not rule_applies(rules[failure_id], pack):
                    errors.append(f"{eval_id} 规则 {failure_id} 不适用于 {character} / {pack.get('template')}")
            if decision in {"edit", "regenerate", "reject"} and not failure_ids and item.get("status") != "draft":
                warnings.append(f"{eval_id} decision={decision}，建议填写 failure_ids 以便统计失败类型")

        issues = item.get("issues")
        if not isinstance(issues, list):
            errors.append(f"{eval_id} issues 必须是 array")
        elif any(not isinstance(issue, str) or not issue.strip() for issue in issues):
            errors.append(f"{eval_id} issues 不能包含空值")
        next_action = item.get("next_action", "")
        if not isinstance(next_action, str) or not next_action.strip():
            errors.append(f"{eval_id} 缺少 next_action")
        notes = item.get("notes", "")
        if not isinstance(notes, str) or not notes.strip():
            errors.append(f"{eval_id} 缺少 notes")

        rows.append([eval_id, prompt_pack, character, str(total_score), str(public_safe), decision])

    return EvaluationValidationResult(errors, warnings, rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate structured image output evaluation records.")
    parser.add_argument("--file", type=Path, default=DEFAULT_EVALUATIONS, help="Path to output evaluations JSON")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to prompt_packs.json")
    parser.add_argument("--failure-lexicon", type=Path, default=DEFAULT_FAILURE_FIX_LEXICON, help="Path to failure_fix_lexicon.json")
    parser.add_argument("--check", action="store_true", help="Validate and exit non-zero on errors")
    return parser.parse_args()


def main() -> int:
    configure_stdout()
    args = parse_args()
    try:
        document = load_json(args.file)
        config = load_config(args.config)
        failure_lexicon = load_json(args.failure_lexicon)
        result = validate_document(document, config, failure_lexicon=failure_lexicon)
    except (ValueError, OSError) as exc:
        print(f"评分记录校验失败：{exc}", file=sys.stderr)
        return 1

    print("# 出图评分记录校验")
    print(f"文件：{args.file}")
    print(f"记录数：{len(document.get('evaluations', [])) if isinstance(document.get('evaluations'), list) else 0}")
    print(f"错误：{len(result.errors)}")
    print(f"警告：{len(result.warnings)}")
    if result.errors:
        print("\n## 错误")
        for item in result.errors:
            print(f"- {item}")
    if result.warnings:
        print("\n## 警告")
        for item in result.warnings:
            print(f"- {item}")

    if result.errors:
        return 1
    print("\nOK：出图评分记录校验通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
