from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

from build_prompt_pack import DEFAULT_CONFIG, get_pack, load_config, render_pack, render_compact, render_lite
from safe_publish import atomic_text, digest, exclusive_write
from validate_output_evaluations import DEFAULT_FAILURE_FIX_LEXICON, SCORE_LIMITS, load_json, validate_document

ROOT = Path(__file__).resolve().parents[1]

ID_RE = re.compile(r"[^a-z0-9_-]+")


def configure_stdout() -> None:
    for stream in [sys.stdout, sys.stderr]:
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def slugify(value: str, fallback: str = "evaluation") -> str:
    slug = ID_RE.sub("-", value.lower()).strip("-_")
    if not slug or not re.match(r"^[a-z0-9]", slug):
        return fallback
    return slug


def default_record_id(prompt_pack: str, image_file: str) -> str:
    stem = Path(image_file).stem
    return f"{slugify(prompt_pack + '-' + stem)}-{uuid4().hex[:12]}"


def parse_score_assignment(raw: str) -> tuple[str, int]:
    if "=" not in raw:
        raise ValueError(f"--score 必须写成 key=value：{raw}")
    key, value_text = raw.split("=", 1)
    key = key.strip()
    if key not in SCORE_LIMITS:
        raise ValueError(f"未知评分项：{key}。可用：{', '.join(SCORE_LIMITS)}")
    try:
        value = int(value_text)
    except ValueError as exc:
        raise ValueError(f"评分必须是整数：{raw}") from exc
    max_value = SCORE_LIMITS[key]
    if value < 0 or value > max_value:
        raise ValueError(f"{key} 必须在 0-{max_value}：{value}")
    return key, value


def parse_scores(assignments: list[str] | None) -> dict[str, int]:
    scores = {key: 0 for key in SCORE_LIMITS}
    for raw in assignments or []:
        key, value = parse_score_assignment(raw)
        scores[key] = value
    return scores


def failure_rule_lookup(failure_lexicon: dict[str, Any]) -> dict[str, str]:
    return {
        str(rule.get("id", "")): str(rule.get("title", ""))
        for rule in failure_lexicon.get("rules", [])
        if isinstance(rule, dict) and rule.get("id")
    }


def validate_failure_ids(failure_ids: list[str], failure_lexicon: dict[str, Any]) -> None:
    known = failure_rule_lookup(failure_lexicon)
    duplicates = sorted({failure_id for failure_id in failure_ids if failure_ids.count(failure_id) > 1})
    if duplicates:
        raise ValueError(f"failure_ids 重复：{', '.join(duplicates)}")
    unknown = [failure_id for failure_id in failure_ids if failure_id not in known]
    if unknown:
        raise ValueError(f"failure_ids 未登记：{', '.join(unknown)}。可用：{', '.join(sorted(known))}")


def build_record(
    config: dict[str, Any],
    prompt_pack: str,
    image_file: str,
    *,
    record_id: str | None = None,
    record_date: str | None = None,
    scores: dict[str, int] | None = None,
    status: str = "draft",
    source: str = "trial",
    variant: str = "full",
    prompt: str | None = None,
    model: str | None = None,
    size: str | None = None,
    task_id: str | None = None,
    public_safe: bool = False,
    decision: str = "regenerate",
    failure_ids: list[str] | None = None,
    issues: list[str] | None = None,
    next_action: str = "待评估：填写具体问题、失败类型和下一步操作。",
    notes: str | None = None,
) -> dict[str, Any]:
    pack = get_pack(config, prompt_pack)
    score_values = {key: 0 for key in SCORE_LIMITS}
    if scores:
        score_values.update(scores)
    total_score = sum(score_values.values())
    if prompt is None:
        render = {"full": render_pack, "compact": render_compact, "lite": render_lite}[variant]
        prompt = render(config, prompt_pack)
    else:
        variant = "custom"
    if not prompt.strip():
        raise ValueError("提示词文件不能为空")
    metadata = {"variant": variant, "prompt_sha256": digest(prompt.strip().encode("utf-8"))}
    file = ROOT / image_file
    if (not Path(image_file).anchor and ".." not in Path(image_file).parts
            and file.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and file.is_file()):
        metadata["image_sha256"] = digest(file.read_bytes())
    for key, value in (("model", model), ("size", size), ("task_id", task_id)):
        if value is not None:
            metadata[key] = value
    return {
        "source": source,
        "status": status,
        **metadata,
        "id": record_id or default_record_id(prompt_pack, image_file),
        "date": record_date or date.today().isoformat(),
        "prompt_pack": prompt_pack,
        "character": pack["character"],
        "image_file": image_file,
        "scores": score_values,
        "total_score": total_score,
        "public_safe": public_safe,
        "decision": decision,
        "failure_ids": failure_ids or [],
        "issues": issues or [],
        "next_action": next_action,
        "notes": notes if notes is not None else ("已完成出图评审。" if status == "reviewed" else "待评审的出图草稿。"),
    }


def build_document(records: list[dict[str, Any]], *, version: str | None = None, description: str | None = None) -> dict[str, Any]:
    today = date.today().isoformat()
    return {
        "$schema": "output_evaluations.schema.json",
        "version": version or f"{today}-output-evaluations",
        "description": description or "结构化出图日志。只有标为 trial 且 reviewed 的记录计入实测统计。",
        "evaluations": records,
    }


def to_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def list_failures(failure_lexicon: dict[str, Any]) -> str:
    rows = ["可用 failure_ids："]
    for failure_id, title in sorted(failure_rule_lookup(failure_lexicon).items()):
        rows.append(f"- {failure_id}：{title}")
    return "\n".join(rows) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a skeleton output evaluation JSON record from a Prompt Pack and image path.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to prompt_packs.json")
    parser.add_argument("--failure-lexicon", type=Path, default=DEFAULT_FAILURE_FIX_LEXICON, help="Path to failure_fix_lexicon.json")
    parser.add_argument("--list-failures", action="store_true", help="List available failure_ids and exit")
    parser.add_argument("--prompt-pack", help="Prompt Pack id, for example furina_readme_preview")
    parser.add_argument("--image-file", help="Image path relative to repository root, for example 预览图/furina-dessert-01.jpg")
    parser.add_argument("--id", help="Evaluation ID; defaults to a pack/image slug with a random suffix.")
    parser.add_argument("--date", help="Evaluation date in YYYY-MM-DD. Defaults to today.")
    parser.add_argument("--score", action="append", help="Score override such as role_consistency=23. Can be used multiple times.")
    parser.add_argument("--public-safe", action=argparse.BooleanOptionalAction, default=False, help="Set public_safe. Defaults to false.")
    parser.add_argument("--decision", choices=["keep", "edit", "regenerate", "reject"], default=None)
    parser.add_argument("--failure-id", action="append", default=[], help="Failure id from failure_fix_lexicon.json. Can be used multiple times.")
    parser.add_argument("--issue", action="append", default=[], help="Issue text. Can be used multiple times.")
    parser.add_argument("--next-action", default="待评估：填写具体问题、失败类型和下一步操作。")
    parser.add_argument("--notes")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--append", action="store_true", help="Append to a validated evaluation document")
    mode.add_argument("--overwrite", action="store_true", help="Explicitly replace the entire output file")
    parser.add_argument("--status", choices=["draft", "reviewed"], default="draft")
    parser.add_argument("--source", choices=["example", "trial"], default="trial")
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--variant", choices=["full", "compact", "lite"], default="full")
    variant.add_argument("--prompt-file", type=Path, help="Actual custom prompt, UTF-8; only the digest is recorded")
    parser.add_argument("--model", help="Actual generation model, not an inferred default")
    parser.add_argument("--size", help="Actual image size, WIDTHxHEIGHT")
    parser.add_argument("--task-id", help="Optional local job reference")
    parser.add_argument("--record-only", action="store_true", help="Output only the evaluation record instead of a full document.")
    parser.add_argument("--out", type=Path, help="Write JSON to this path instead of stdout.")
    return parser.parse_args()


def main() -> int:
    configure_stdout()
    args = parse_args()
    try:
        failure_lexicon = load_json(args.failure_lexicon)
    except (OSError, ValueError) as exc:
        print(f"无法读取失败修正词库：{exc}", file=sys.stderr)
        return 1

    if args.list_failures:
        print(list_failures(failure_lexicon), end="")
        return 0

    if not args.prompt_pack or not args.image_file:
        print("必须提供 --prompt-pack 和 --image-file，或使用 --list-failures。", file=sys.stderr)
        return 2

    try:
        if (args.append or args.overwrite) and not args.out:
            raise ValueError("--append / --overwrite 必须搭配 --out")
        if args.append and args.record_only:
            raise ValueError("--append 只支持整份评分日志，不支持 --record-only")
        config = load_config(args.config)
        scores = parse_scores(args.score)
        if args.status == "reviewed":
            given = [parse_score_assignment(raw)[0] for raw in args.score or []]
            if sorted(given) != sorted(SCORE_LIMITS) or not args.decision:
                raise ValueError("正式评审必须逐项填写全部七项 --score 并显式指定 --decision")
        validate_failure_ids(args.failure_id, failure_lexicon)
        record = build_record(
            config,
            args.prompt_pack,
            args.image_file,
            record_id=args.id,
            record_date=args.date,
            scores=scores,
            public_safe=args.public_safe,
            status=args.status,
            source=args.source,
            variant=args.variant,
            prompt=args.prompt_file.read_text(encoding="utf-8-sig") if args.prompt_file else None,
            model=args.model, size=args.size, task_id=args.task_id,
            decision=args.decision or "regenerate",
            failure_ids=args.failure_id,
            issues=args.issue,
            next_action=("已评审，按记录中的决策处理。" if args.status == "reviewed" and args.next_action.startswith("待评估：") else args.next_action),
            notes=args.notes,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"生成出图评分骨架失败：{exc}", file=sys.stderr)
        return 1

    validation_document = build_document([record])
    validation = validate_document(validation_document, config, failure_lexicon=failure_lexicon)
    if validation.errors:
        print("生成出图评分骨架失败：生成结果未通过结构校验。", file=sys.stderr)
        for item in validation.errors:
            print(f"- {item}", file=sys.stderr)
        return 1

    payload = record if args.record_only else build_document([record])
    output = to_json(payload)

    if args.out:
        out_path = args.out if args.out.is_absolute() else ROOT / args.out
        try:
            with exclusive_write(out_path):
                if out_path.exists():
                    if not (args.append or args.overwrite):
                        raise ValueError("文件已存在。追加评分用 --append，明确替换整份文件用 --overwrite")
                    if args.append:
                        current = load_json(out_path)
                        old = validate_document(current, config, failure_lexicon=failure_lexicon)
                        if old.errors:
                            raise ValueError("原日志未通过校验：" + "；".join(old.errors))
                        current["evaluations"].append(record)
                        combined = validate_document(current, config, failure_lexicon=failure_lexicon)
                        if combined.errors:
                            raise ValueError("；".join(combined.errors))
                        output = to_json(current)
                atomic_text(out_path, output, backup=True)
        except (ValueError, OSError, TypeError, KeyError) as exc:
            print(f"评分未写入：{exc}", file=sys.stderr)
            return 1
        print(f"已写入评分：{out_path}（{record['id']}）")
        return 0

    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
