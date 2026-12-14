from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "工具"
sys.path.insert(0, str(TOOLS_DIR))

from build_prompt_pack import (  # noqa: E402
    DEFAULT_CONFIG,
    DEFAULT_TAG_TAXONOMY,
    GENERATED_API_REQUESTS_JSONL,
    GENERATED_API_REQUESTS_SCHEMA,
    GENERATED_CSV_INDEX,
    GENERATED_JSON_BUNDLE,
    GENERATED_JSON_BUNDLE_SCHEMA,
    GENERATED_TAG_COVERAGE_MATRIX,
    GENERATED_TAG_INDEX,
    config_digest,
    export_all,
    generated_filename,
    load_config,
    load_tag_taxonomy,
    render_api_request_payload,
    render_api_request_record,
    render_api_requests_jsonl,
    render_api_requests_schema,
    render_coverage_matrix,
    render_csv_index,
    render_generated_index,
    render_json_bundle,
    render_json_bundle_schema,
    render_pack,
    render_pack_record,
    render_tag_coverage_matrix,
    render_tag_index,
    validate_config,
    validate_tag_taxonomy,
)
from build_project_dashboard import (  # noqa: E402
    render_dashboard as render_project_dashboard,
)
from audit_character_prompts import audit, render_report  # noqa: E402
from check_prompt_repo import (  # noqa: E402
    HTML_IMG_RE,
    SECRET_PATTERNS,
    check_github_workflow,
    check_markdown_health,
    check_preview_images,
    check_text_file_hygiene,
    check_unified_quality_gate,
    classify_orientation,
    clean_target,
    find_unclosed_markdown_fence,
    html_tag_attrs,
    image_dimensions,
    reduced_aspect_ratio,
)
from lint_prompt_quality import (  # noqa: E402
    lint as lint_prompt_quality,
    load_rules,
    render_report as render_prompt_quality_report,
    validate_rules as validate_prompt_quality_rules,
)
from new_output_evaluation import (  # noqa: E402
    build_document as build_output_evaluation_document,
    build_record as build_output_evaluation_record,
    parse_scores as parse_output_evaluation_scores,
    validate_failure_ids as validate_new_output_failure_ids,
)
from sync_preview_manifest import (  # noqa: E402
    render_manifest as render_preview_manifest,
    sync_manifest,
    validate_manifest as validate_preview_manifest,
)
from summarize_output_evaluations import (  # noqa: E402
    render_summary as render_output_evaluation_summary,
)
from suggest_failure_fixes import render_fix_suggestions  # noqa: E402
from validate_failure_fix_lexicon import (  # noqa: E402
    load_json as load_failure_fix_json,
    render_markdown as render_failure_fix_markdown,
    validate_document as validate_failure_fix_document,
)
from validate_output_evaluations import (  # noqa: E402
    load_json as load_evaluation_json,
    validate_document as validate_evaluation_document,
)
from validate_gpt_image2_parameters import (  # noqa: E402
    RECOMMENDED_PROFILES,
    is_near_9_16,
    parse_size_spec,
    render_markdown as render_gpt_image2_size_markdown,
    validate_size_spec,
)
from validate_api_requests import (  # noqa: E402
    DEFAULT_API_REQUESTS,
    DEFAULT_API_REQUESTS_SCHEMA,
    load_jsonl_records as load_api_request_jsonl_records,
    validate_api_request_records,
    validate_files as validate_api_request_files,
)


class PromptPackToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_config(DEFAULT_CONFIG)

    def test_schema_reference_exists(self) -> None:
        schema_ref = self.data.get("$schema")
        self.assertEqual(schema_ref, "prompt_packs.schema.json")
        schema_path = ROOT / "配置" / schema_ref
        self.assertTrue(schema_path.exists())
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertIn("characters", schema["properties"])
        self.assertIn("templates", schema["properties"])
        self.assertIn("packs", schema["properties"])
        self.assertIn("global_quality_constraints", schema["properties"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"]["$schema"]["const"], "prompt_packs.schema.json")
        self.assertEqual(
            schema["properties"]["version"]["pattern"],
            "^20[0-9]{2}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9-]*$",
        )
        self.assertEqual(schema["properties"]["description"]["pattern"], "\\S")
        self.assertEqual(schema["properties"]["characters"]["propertyNames"]["pattern"], "^[a-z0-9_]+$")
        self.assertEqual(schema["properties"]["templates"]["propertyNames"]["pattern"], "^[a-z0-9_]+$")
        self.assertTrue(schema["$defs"]["string_list"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["string_list"]["items"]["pattern"], "\\S")
        self.assertIn("tags", schema["$defs"]["template"]["properties"])
        self.assertEqual(schema["$defs"]["template"]["properties"]["task_type"]["pattern"], "\\S")
        self.assertIn("api_profile", schema["$defs"])
        self.assertIn("api_profile", schema["$defs"]["template"]["required"])
        self.assertIn("api_profile", schema["$defs"]["template"]["properties"])
        self.assertFalse(schema["$defs"]["api_profile"]["additionalProperties"])
        self.assertEqual(schema["$defs"]["pack"]["properties"]["character"]["pattern"], "^[a-z0-9_]+$")
        self.assertEqual(schema["$defs"]["pack"]["properties"]["scene"]["pattern"], "\\S")

        taxonomy = load_tag_taxonomy(DEFAULT_TAG_TAXONOMY)
        self.assertEqual(taxonomy.get("$schema"), "tag_taxonomy.schema.json")
        taxonomy_schema_path = ROOT / "配置" / taxonomy["$schema"]
        self.assertTrue(taxonomy_schema_path.exists())
        taxonomy_schema = json.loads(taxonomy_schema_path.read_text(encoding="utf-8"))
        self.assertIn("tags", taxonomy_schema["properties"])
        self.assertEqual(taxonomy_schema["properties"]["$schema"]["const"], "tag_taxonomy.schema.json")
        self.assertEqual(taxonomy_schema["properties"]["version"]["pattern"], "^20[0-9]{2}-[0-9]{2}-[0-9]{2}$")
        self.assertEqual(taxonomy_schema["$defs"]["category"]["properties"]["id"]["pattern"], "^[a-z0-9_]+$")
        self.assertEqual(taxonomy_schema["$defs"]["tag"]["properties"]["category"]["pattern"], "^[a-z0-9_]+$")
        self.assertEqual(taxonomy_schema["$defs"]["tag"]["properties"]["aliases"]["items"]["pattern"], "\\S")

    def test_config_is_valid(self) -> None:
        self.assertEqual(validate_config(self.data), [])

    def test_config_rejects_unknown_blank_and_duplicate_values(self) -> None:
        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["draft_note"] = "临时字段"
        mutated["version"] = "2026/06/10"
        mutated["description"] = "   "

        character = mutated["characters"]["furina"]
        character["draft_note"] = "临时字段"
        character["display_name"] = "   "
        character["must_keep"].append(character["must_keep"][0])
        character["avoid"].append("   ")

        template = mutated["templates"]["readme_preview"]
        template["draft_note"] = "临时字段"
        template["task_type"] = "   "
        template["tags"].append(template["tags"][0])
        template["api_profile"]["draft_note"] = "临时字段"

        pack = mutated["packs"][0]
        pack["draft_note"] = "临时字段"
        pack["title"] = "   "
        pack["extra_constraints"].append(pack["extra_constraints"][0])
        mutated["global_quality_constraints"].append(mutated["global_quality_constraints"][0])

        errors = validate_config(mutated)
        self.assertTrue(any("prompt_packs.json 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("prompt_packs.json version 必须是日期前缀小写 slug：2026/06/10" in error for error in errors))
        self.assertTrue(any("prompt_packs.json 缺少 description" in error for error in errors))
        self.assertTrue(any("characters.furina 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("characters.furina.display_name 不能为空" in error for error in errors))
        self.assertTrue(any("characters.furina.must_keep 存在重复值：白蓝短发" in error for error in errors))
        self.assertTrue(any("characters.furina.avoid[4] 不能是空白字符串" in error for error in errors))
        self.assertTrue(any("templates.readme_preview 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("templates.readme_preview.task_type 不能为空" in error for error in errors))
        self.assertTrue(any("templates.readme_preview.tags 存在重复值：README预览" in error for error in errors))
        self.assertTrue(any("templates.readme_preview.api_profile 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("packs[0] 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("packs.furina_convention_phone.title 不能为空" in error for error in errors))
        self.assertTrue(
            any("packs.furina_convention_phone.extra_constraints 存在重复值：不要把短发变成长发" in error for error in errors)
        )
        self.assertTrue(any("global_quality_constraints 存在重复值：" in error for error in errors))

    def test_tag_taxonomy_covers_template_tags(self) -> None:
        taxonomy = load_tag_taxonomy(DEFAULT_TAG_TAXONOMY)
        self.assertEqual(validate_tag_taxonomy(taxonomy), [])
        known_tags = {tag["id"] for tag in taxonomy["tags"]}
        used_tags = {tag for template in self.data["templates"].values() for tag in template["tags"]}
        self.assertTrue(used_tags <= known_tags)
        self.assertIn("公开安全", known_tags)

    def test_tag_taxonomy_rejects_unknown_fields_and_duplicate_aliases(self) -> None:
        taxonomy = load_tag_taxonomy(DEFAULT_TAG_TAXONOMY)
        mutated = json.loads(json.dumps(taxonomy, ensure_ascii=False))
        mutated["draft_note"] = "临时字段"
        mutated["version"] = "2026/06/10"
        mutated["description"] = "   "
        mutated["categories"][0]["draft_note"] = "临时字段"
        mutated["categories"][0]["id"] = "Bad-Category"
        mutated["tags"][0]["draft_note"] = "临时字段"
        mutated["tags"][0]["aliases"] = ["别名", "别名"]
        errors = validate_tag_taxonomy(mutated)
        self.assertTrue(any("tag_taxonomy.json 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.json version 必须是 YYYY-MM-DD：2026/06/10" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.json 缺少 description" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.categories[0] 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.categories.Bad-Category.id 必须只包含小写字母、数字和下划线" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.tags[0] 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("tag_taxonomy.tags.写实cos.aliases 重复：别名" in error for error in errors))

    def test_config_rejects_unknown_or_alias_tags(self) -> None:
        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["templates"]["commercial_poster"]["tags"].append("商业海报图")
        errors = validate_config(mutated)
        self.assertTrue(any("请改为正式标签 商业海报" in error for error in errors))

        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["templates"]["commercial_poster"]["tags"].append("未登记标签")
        errors = validate_config(mutated)
        self.assertTrue(any("未登记到 配置/tag_taxonomy.json：未登记标签" in error for error in errors))

    def test_config_rejects_non_slug_ids(self) -> None:
        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["characters"]["bad-id"] = dict(mutated["characters"]["furina"])
        mutated["templates"]["bad-template"] = dict(mutated["templates"]["readme_preview"])
        mutated["packs"][0]["id"] = "Bad-Pack"
        errors = validate_config(mutated)
        self.assertTrue(any("characters id 必须只包含小写字母、数字和下划线：bad-id" in error for error in errors))
        self.assertTrue(any("templates id 必须只包含小写字母、数字和下划线：bad-template" in error for error in errors))
        self.assertTrue(any("packs.Bad-Pack.id 必须只包含小写字母、数字和下划线" in error for error in errors))

    def test_every_pack_renders_required_sections(self) -> None:
        required_terms = ["主体锁定", "必须保留", "安全约束", "防串约束", "质量约束", "非低俗", "不性感化", "不要混入"]
        for pack in self.data["packs"]:
            with self.subTest(pack=pack["id"]):
                rendered = render_pack(self.data, pack["id"])
                for term in required_terms:
                    self.assertIn(term, rendered)

    def test_markdown_render_has_title_and_code_block(self) -> None:
        pack = self.data["packs"][0]
        rendered = render_pack(self.data, pack["id"], markdown=True)
        self.assertTrue(rendered.startswith(f"# {pack['title']}\n"))
        self.assertIn("## 推荐 API 参数", rendered)
        self.assertIn("model: gpt-image-2", rendered)
        self.assertIn("size: 1024x1824", rendered)
        self.assertIn("## 提示词", rendered)
        self.assertIn("```text", rendered)
        self.assertTrue(rendered.rstrip().endswith("```"))

    def test_json_render_has_prompt_metadata(self) -> None:
        record = render_pack_record(self.data, "furina_convention_phone")
        self.assertEqual(record["id"], "furina_convention_phone")
        self.assertEqual(record["character"]["id"], "furina")
        self.assertEqual(record["template"]["id"], "realistic_convention_phone")
        self.assertIn("tags", record)
        self.assertIn("写实cos", record["tags"])
        self.assertIn("tags", record["template"])
        self.assertEqual(record["api_profile"]["model"], "gpt-image-2")
        self.assertEqual(record["api_profile"]["size"], "1024x1824")
        self.assertEqual(record["template"]["api_profile"], record["api_profile"])
        self.assertIn("主体锁定", record["prompt"])
        self.assertIn("非低俗", record["prompt"])
        api_payload = render_api_request_payload(self.data, "furina_convention_phone")
        self.assertEqual(api_payload["model"], "gpt-image-2")
        self.assertEqual(api_payload["size"], "1024x1824")
        self.assertIn("主体锁定", api_payload["prompt"])
        self.assertNotIn("id", api_payload)
        api_record = render_api_request_record(self.data, "furina_convention_phone")
        self.assertEqual(api_record["id"], "furina_convention_phone")
        self.assertEqual(api_record["request"], api_payload)
        jsonl_records = [json.loads(line) for line in render_api_requests_jsonl(self.data).splitlines()]
        self.assertEqual(len(jsonl_records), len(self.data["packs"]))
        self.assertEqual(jsonl_records[0]["request"], api_payload)
        bundle = json.loads(render_json_bundle(self.data))
        self.assertEqual(bundle["$schema"], GENERATED_JSON_BUNDLE_SCHEMA)
        self.assertEqual(bundle["source_config"], "配置/prompt_packs.json")
        self.assertEqual(bundle["source_config_sha256"], config_digest(self.data))
        self.assertEqual(bundle["generator"], "工具/build_prompt_pack.py")
        self.assertEqual(bundle["pack_count"], len(self.data["packs"]))
        self.assertEqual(len(bundle["packs"]), len(self.data["packs"]))
        self.assertIn("characters", bundle)
        schema = json.loads((ROOT / "生成提示词" / GENERATED_JSON_BUNDLE_SCHEMA).read_text(encoding="utf-8"))
        self.assertIn("source_config_sha256", schema["properties"])
        self.assertIn("generator", schema["properties"])
        self.assertIn("api_profile", schema["$defs"])
        self.assertIn("generated_pack", schema["$defs"])
        self.assertIn("api_profile", schema["$defs"]["generated_pack"]["required"])
        self.assertIn("api_profile", schema["$defs"]["generated_template_ref"]["required"])
        self.assertEqual(schema, json.loads(render_json_bundle_schema()))
        self.assertEqual(schema["properties"]["$schema"]["const"], GENERATED_JSON_BUNDLE_SCHEMA)
        self.assertEqual(schema["properties"]["version"]["pattern"], "\\S")
        self.assertTrue(schema["$defs"]["string_list"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["generated_pack"]["properties"]["prompt"]["pattern"], "\\S")
        self.assertEqual(schema["$defs"]["generated_character_ref"]["properties"]["id"]["pattern"], "^[a-z0-9_]+$")
        api_schema = json.loads(render_api_requests_schema())
        self.assertEqual(api_schema["title"], "Generated Prompt Pack API Request JSONL Record")
        self.assertIn("api_request", api_schema["$defs"])

    def test_export_all_writes_expected_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            written = export_all(self.data, out_dir)
            expected_names = {
                "README.md",
                "覆盖矩阵.md",
                GENERATED_TAG_INDEX,
                GENERATED_TAG_COVERAGE_MATRIX,
                GENERATED_JSON_BUNDLE,
                GENERATED_JSON_BUNDLE_SCHEMA,
                GENERATED_API_REQUESTS_JSONL,
                GENERATED_API_REQUESTS_SCHEMA,
                GENERATED_CSV_INDEX,
                "prompts.json",
                "exports.manifest.json",
            } | {
                generated_filename(pack["id"]) for pack in self.data["packs"]
            }
            self.assertEqual({path.name for path in written}, expected_names)
            self.assertEqual((out_dir / "README.md").read_text(encoding="utf-8"), render_generated_index(self.data))
            self.assertEqual((out_dir / "覆盖矩阵.md").read_text(encoding="utf-8"), render_coverage_matrix(self.data))
            self.assertEqual((out_dir / GENERATED_TAG_INDEX).read_text(encoding="utf-8"), render_tag_index(self.data))
            self.assertEqual((out_dir / GENERATED_TAG_COVERAGE_MATRIX).read_text(encoding="utf-8"), render_tag_coverage_matrix(self.data))
            self.assertEqual((out_dir / GENERATED_JSON_BUNDLE).read_text(encoding="utf-8"), render_json_bundle(self.data))
            self.assertEqual((out_dir / GENERATED_JSON_BUNDLE_SCHEMA).read_text(encoding="utf-8"), render_json_bundle_schema())
            self.assertEqual((out_dir / GENERATED_API_REQUESTS_JSONL).read_text(encoding="utf-8"), render_api_requests_jsonl(self.data))
            self.assertEqual((out_dir / GENERATED_API_REQUESTS_SCHEMA).read_text(encoding="utf-8"), render_api_requests_schema())
            self.assertEqual((out_dir / GENERATED_CSV_INDEX).read_text(encoding="utf-8"), render_csv_index(self.data))
            for pack in self.data["packs"]:
                path = out_dir / generated_filename(pack["id"])
                self.assertEqual(path.read_text(encoding="utf-8"), render_pack(self.data, pack["id"], markdown=True))

    def test_generated_index_has_copy_entrypoints(self) -> None:
        index = render_generated_index(self.data)
        self.assertIn("快速复制入口", index)
        self.assertIn("按角色 × 用途", index)
        self.assertIn(GENERATED_JSON_BUNDLE_SCHEMA, index)
        self.assertIn(GENERATED_API_REQUESTS_JSONL, index)
        self.assertIn(GENERATED_API_REQUESTS_SCHEMA, index)
        self.assertIn("furina_convention_phone.md", index)
        self.assertIn("citlali_readme_preview.md", index)
        self.assertIn("dori_character_card.md", index)
        self.assertIn(GENERATED_TAG_INDEX, index)
        self.assertIn(GENERATED_TAG_COVERAGE_MATRIX, index)
        self.assertIn(GENERATED_CSV_INDEX, index)

    def test_tag_index_groups_prompt_packs(self) -> None:
        tag_index = render_tag_index(self.data)
        self.assertIn("Prompt Pack 标签索引", tag_index)
        self.assertIn("`公开安全`", tag_index)
        self.assertIn("`商业海报`", tag_index)
        self.assertIn("furina_commercial_poster.md", tag_index)

    def test_tag_coverage_matrix_counts_characters_and_templates(self) -> None:
        matrix = render_tag_coverage_matrix(self.data)
        self.assertIn("Prompt Pack 标签覆盖矩阵", matrix)
        self.assertIn("`公开安全`", matrix)
        self.assertIn("公开安全", matrix)
        self.assertIn("芙宁娜 Furina", matrix)
        self.assertIn("茜特菈莉 Citlali", matrix)
        self.assertIn("多莉 Dori", matrix)
        self.assertIn("commercial_poster", matrix)
        self.assertIn("未使用的正式标签", matrix)

    def test_csv_index_lists_prompt_pack_files(self) -> None:
        csv_text = render_csv_index(self.data)
        self.assertIn(
            "id,title,character_id,character,template_id,template_type,api_model,api_size,api_quality,api_output_format,api_output_compression,api_background,tags,file",
            csv_text,
        )
        self.assertIn("furina_convention_phone", csv_text)
        self.assertIn("furina_convention_phone.md", csv_text)
        self.assertIn("gpt-image-2,1024x1824,medium,jpeg,85,opaque", csv_text)
        self.assertIn("写实cos;手机随手拍", csv_text)
        self.assertIn("茜特菈莉 Citlali", csv_text)

    def test_api_request_jsonl_exports_are_valid(self) -> None:
        records = [json.loads(line) for line in render_api_requests_jsonl(self.data).splitlines()]
        schema = json.loads(render_api_requests_schema())
        self.assertFalse(schema["additionalProperties"])
        self.assertFalse(schema["$defs"]["api_request"]["additionalProperties"])
        self.assertTrue(schema["$defs"]["string_list"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["string_list"]["items"]["pattern"], "\\S")
        self.assertEqual(schema["properties"]["title"]["pattern"], "\\S")
        self.assertEqual(schema["properties"]["character"]["pattern"], "^[a-z0-9_]+$")
        self.assertEqual(schema["$defs"]["api_request"]["properties"]["prompt"]["pattern"], "\\S")
        self.assertEqual(validate_api_request_records(self.data, records), [])
        self.assertEqual(validate_api_request_files(DEFAULT_CONFIG, DEFAULT_API_REQUESTS, DEFAULT_API_REQUESTS_SCHEMA), [])
        disk_records = load_api_request_jsonl_records(DEFAULT_API_REQUESTS)
        self.assertEqual(len(disk_records), len(self.data["packs"]))
        self.assertEqual(disk_records[0]["request"], render_api_request_payload(self.data, "furina_convention_phone"))

    def test_api_request_validator_rejects_dirty_records(self) -> None:
        records = [json.loads(line) for line in render_api_requests_jsonl(self.data).splitlines()]
        mutated = json.loads(json.dumps(records, ensure_ascii=False))
        first = mutated[0]
        first["draft_note"] = "临时字段"
        first["title"] = "错误标题"
        first["tags"].append(first["tags"][0])
        first["request"]["draft_param"] = True
        first["request"]["prompt"] = "   "
        errors = validate_api_request_records(self.data, mutated)
        self.assertTrue(any("API 请求 JSONL 记录存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("furina_convention_phone.title 与配置不一致" in error for error in errors))
        self.assertTrue(any("furina_convention_phone.tags 存在重复值" in error for error in errors))
        self.assertTrue(any("furina_convention_phone.tags 与当前 Prompt Pack 渲染结果不一致" in error for error in errors))
        self.assertTrue(any("furina_convention_phone.request 存在未知字段：draft_param" in error for error in errors))
        self.assertTrue(any("furina_convention_phone.request.prompt 不能为空" in error for error in errors))

    def test_coverage_matrix_lists_characters_and_templates(self) -> None:
        matrix = render_coverage_matrix(self.data)
        self.assertIn("Prompt Pack 覆盖矩阵", matrix)
        for character in self.data["characters"].values():
            self.assertIn(character["display_name"], matrix)
        for template in self.data["templates"].values():
            self.assertIn(template["task_type"], matrix)
        self.assertIn("当前缺口", matrix)

    def test_cli_list_and_validate(self) -> None:
        validate = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_prompt_pack.py"), "--validate"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK", validate.stdout)

        listing = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_prompt_pack.py"), "--list"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("furina_convention_phone", listing.stdout)
        self.assertIn("dori_commercial_poster", listing.stdout)

        json_output = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_prompt_pack.py"), "furina_convention_phone", "--format", "json"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        payload = json.loads(json_output.stdout)
        self.assertEqual(payload["id"], "furina_convention_phone")
        self.assertIn("prompt", payload)

        api_json_output = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_prompt_pack.py"), "furina_convention_phone", "--format", "api-json"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        api_payload = json.loads(api_json_output.stdout)
        self.assertEqual(api_payload["model"], "gpt-image-2")
        self.assertEqual(api_payload["size"], "1024x1824")
        self.assertIn("主体锁定", api_payload["prompt"])
        self.assertNotIn("api_profile", api_payload)

        tag_output = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_prompt_pack.py"), "--tag", "商业海报"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("furina_commercial_poster", tag_output.stdout)
        self.assertIn("dori_commercial_poster", tag_output.stdout)

    def test_quality_gate_cli_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "check_prompt_repo.py")],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("错误：0", result.stdout)

    def test_github_workflow_uses_node24_actions(self) -> None:
        errors: list[str] = []
        check_github_workflow(errors)
        self.assertEqual(errors, [])

    def test_unified_quality_gate_compiles_python_sources(self) -> None:
        errors: list[str] = []
        check_unified_quality_gate(errors)
        self.assertEqual(errors, [])

    def test_unified_quality_gate_help(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "run_quality_gate.py"), "--help"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("--refresh-generated", result.stdout)

    def test_gpt_image2_size_profiles_are_valid(self) -> None:
        self.assertEqual(parse_size_spec("1024x1824"), (1024, 1824))
        self.assertTrue(is_near_9_16(1024, 1824))

        for profile in RECOMMENDED_PROFILES:
            with self.subTest(profile=profile.name):
                result = validate_size_spec(profile.size, require_9_16=profile.ratio == "9:16", require_4_3=profile.ratio == "4:3")
                self.assertEqual(result.errors, ())
                self.assertEqual(result.warnings, ())
                self.assertTrue(result.is_exact_4_3 if profile.ratio == "4:3" else result.is_near_9_16)

        fallback = validate_size_spec("1024x1536", require_9_16=True)
        self.assertEqual(fallback.errors, ())
        self.assertIn("2:3", fallback.warnings[0])

        invalid = validate_size_spec("1080x1920", require_9_16=True)
        self.assertIn("width 不是 16 的倍数", invalid.errors)

    def test_prompt_pack_api_profiles_are_gpt_image2_ready(self) -> None:
        for template_id, template in self.data["templates"].items():
            profile = template["api_profile"]
            with self.subTest(template=template_id):
                self.assertEqual(profile["model"], "gpt-image-2")
                horizontal = "4:3" in template["tags"]
                result = validate_size_spec(profile["size"], require_9_16=not horizontal, require_4_3=horizontal)
                self.assertEqual(result.errors, ())
                self.assertEqual(result.warnings, ())
                self.assertTrue(result.is_exact_4_3 if horizontal else result.is_near_9_16)
                self.assertIn(profile["quality"], {"low", "medium", "high", "auto"})
                self.assertIn(profile["output_format"], {"png", "jpeg", "webp"})
                self.assertEqual(profile["background"], "opaque")
                if profile["output_format"] in {"jpeg", "webp"}:
                    self.assertIsInstance(profile.get("output_compression"), int)
                else:
                    self.assertNotIn("output_compression", profile)

    def test_gpt_image2_parameter_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "validate_gpt_image2_parameters.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("1024x1824", result.stdout)

        markdown = render_gpt_image2_size_markdown()
        self.assertIn("gpt-image-2 推荐尺寸档位自检", markdown)
        self.assertIn("1024x1536", markdown)

    def test_api_request_validator_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "validate_api_requests.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：API 请求 JSONL 已同步", result.stdout)

    def test_character_audit_report_is_current(self) -> None:
        audit_result = audit(self.data)
        self.assertEqual(audit_result.errors, [])
        report_path = ROOT / "评估" / "角色防串审计报告.md"
        self.assertEqual(report_path.read_text(encoding="utf-8"), render_report(self.data))

    def test_character_audit_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "audit_character_prompts.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：角色防串审计通过", result.stdout)

    def test_prompt_quality_report_is_current(self) -> None:
        rules = load_rules()
        rules_schema = json.loads((ROOT / "评估" / "prompt_quality_rules.schema.json").read_text(encoding="utf-8"))
        self.assertFalse(rules_schema["additionalProperties"])
        self.assertFalse(rules_schema["properties"]["length"]["additionalProperties"])
        self.assertEqual(rules_schema["properties"]["$schema"]["const"], "prompt_quality_rules.schema.json")
        self.assertEqual(
            rules_schema["properties"]["version"]["pattern"],
            "^20[0-9]{2}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9-]*$",
        )
        self.assertEqual(rules_schema["properties"]["description"]["pattern"], "\\S")
        self.assertEqual(rules_schema["properties"]["template_terms"]["propertyNames"]["pattern"], "^[a-z0-9_]+$")
        self.assertTrue(rules_schema["$defs"]["string_list"]["uniqueItems"])
        self.assertEqual(rules_schema["$defs"]["string_list"]["items"]["pattern"], "\\S")
        self.assertIn("forbidden_terms", rules)
        self.assertIn("--ar", rules["forbidden_terms"])
        result = lint_prompt_quality(self.data, rules)
        self.assertEqual(result.errors, [])
        report_path = ROOT / "评估" / "Prompt文本质量审计报告.md"
        self.assertEqual(report_path.read_text(encoding="utf-8"), render_prompt_quality_report(self.data, rules))
        self.assertIn("禁用词", report_path.read_text(encoding="utf-8"))

    def test_prompt_quality_rules_reject_unknown_blank_and_duplicate_values(self) -> None:
        rules = load_rules()
        mutated = json.loads(json.dumps(rules, ensure_ascii=False))
        mutated["draft_note"] = "临时字段"
        mutated["$schema"] = "other.schema.json"
        mutated["version"] = "2026/06/10"
        mutated["description"] = "   "
        mutated["length"]["draft_note"] = "临时字段"
        mutated["required_sections"].append("   ")
        mutated["required_safety_terms"].append(mutated["required_safety_terms"][0])
        mutated["template_terms"]["unknown_template"] = ["测试"]
        mutated["template_terms"]["realistic_convention_phone"].append("9:16")
        errors = validate_prompt_quality_rules(mutated, self.data)
        self.assertTrue(any("Prompt 质量规则存在未知顶层字段：draft_note" in error for error in errors))
        self.assertTrue(any("$schema 必须是 prompt_quality_rules.schema.json" in error for error in errors))
        self.assertTrue(any("version 必须是日期前缀小写 slug：2026/06/10" in error for error in errors))
        self.assertTrue(any("Prompt 质量规则缺少 description" in error for error in errors))
        self.assertTrue(any("Prompt 质量规则 length 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("Prompt 质量规则 required_sections[11] 不能是空白字符串" in error for error in errors))
        self.assertTrue(any("Prompt 质量规则 required_safety_terms 存在重复值：非低俗" in error for error in errors))
        self.assertTrue(any("Prompt 质量规则包含不存在的模板：unknown_template" in error for error in errors))
        self.assertTrue(
            any(
                "Prompt 质量规则 template_terms.realistic_convention_phone 存在重复值：9:16" in error
                for error in errors
            )
        )

    def test_prompt_quality_rejects_platform_parameter_leakage(self) -> None:
        rules = load_rules()
        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["packs"][0]["extra_constraints"].append("不要使用 --ar 9:16 这类外部平台参数")
        result = lint_prompt_quality(mutated, rules)
        self.assertTrue(any("含禁用词/平台参数" in error for error in result.errors))

    def test_prompt_quality_rejects_case_insensitive_platform_terms(self) -> None:
        rules = load_rules()
        mutated = json.loads(json.dumps(self.data, ensure_ascii=False))
        mutated["packs"][0]["extra_constraints"].append("不要使用 midjourney 或 lora 这类外部平台写法")
        result = lint_prompt_quality(mutated, rules)
        self.assertTrue(any("Midjourney" in error and "LoRA" in error for error in result.errors))

    def test_prompt_quality_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "lint_prompt_quality.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：Prompt 文本质量审计通过", result.stdout)

    def test_failure_fix_lexicon_is_valid_and_markdown_current(self) -> None:
        document = load_failure_fix_json(ROOT / "评估" / "failure_fix_lexicon.json")
        schema = load_failure_fix_json(ROOT / "评估" / "failure_fix_lexicon.schema.json")
        self.assertFalse(schema["additionalProperties"])
        self.assertFalse(schema["$defs"]["rule"]["additionalProperties"])
        self.assertEqual(schema["properties"]["version"]["pattern"], "\\S")
        self.assertEqual(schema["properties"]["description"]["pattern"], "\\S")
        self.assertEqual(schema["$defs"]["rule"]["properties"]["id"]["pattern"], "^[a-z0-9][a-z0-9_]*$")
        self.assertTrue(schema["$defs"]["rule"]["properties"]["applies_to"]["uniqueItems"])
        self.assertTrue(schema["$defs"]["rule"]["properties"]["detect_terms"]["uniqueItems"])
        self.assertTrue(schema["$defs"]["rule"]["properties"]["must_include"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["rule"]["properties"]["fix_prompt"]["pattern"], "\\S")
        result = validate_failure_fix_document(document, self.data)
        self.assertEqual(result.errors, [])
        self.assertEqual(len(document["rules"]), 16)
        self.assertTrue({"grip_overlap", "cabin_reflection", "mirror_phone_duplicate", "night_color_cast", "wind_drift"}
                        <= {rule["id"] for rule in document["rules"]})
        self.assertIn("furina_contamination", {rule["id"] for rule in document["rules"]})
        self.assertIn("composition_ratio_mismatch", {rule["id"] for rule in document["rules"]})
        report_path = ROOT / "评估" / "失败修正词库.md"
        self.assertEqual(report_path.read_text(encoding="utf-8"), render_failure_fix_markdown(document))

    def test_failure_fix_lexicon_rejects_unknown_blank_and_duplicate_values(self) -> None:
        document = load_failure_fix_json(ROOT / "评估" / "failure_fix_lexicon.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["draft_note"] = "临时字段不应进入结构化词库"
        mutated["version"] = "   "
        rule = mutated["rules"][0]
        rule["draft_note"] = "临时字段"
        rule["title"] = "   "
        rule["fix_prompt"] = "   "
        rule["applies_to"].append(rule["applies_to"][0])
        rule["applies_to"].append("Bad Role")
        rule["detect_terms"].append(rule["detect_terms"][0])
        rule["must_include"].append(rule["must_include"][0])
        result = validate_failure_fix_document(mutated, self.data)
        self.assertTrue(any("未知顶层字段：draft_note" in error for error in result.errors))
        self.assertTrue(any("失败修正词库缺少 version" in error for error in result.errors))
        self.assertTrue(any("furina_contamination 存在未知字段：draft_note" in error for error in result.errors))
        self.assertTrue(any("furina_contamination 缺少 title" in error for error in result.errors))
        self.assertTrue(any("furina_contamination fix_prompt 过短" in error for error in result.errors))
        self.assertTrue(any("furina_contamination applies_to 存在重复值：citlali" in error for error in result.errors))
        self.assertTrue(any("furina_contamination applies_to 必须是 all 或角色 slug：Bad Role" in error for error in result.errors))
        self.assertTrue(any("furina_contamination detect_terms 存在重复值" in error for error in result.errors))
        self.assertTrue(any("furina_contamination must_include 存在重复值" in error for error in result.errors))

    def test_failure_fix_lexicon_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "validate_failure_fix_lexicon.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：失败修正词库校验通过", result.stdout)

    def test_output_evaluation_example_is_valid(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        schema = load_evaluation_json(ROOT / "评估" / "output_evaluations.schema.json")
        self.assertFalse(schema["additionalProperties"])
        self.assertFalse(schema["$defs"]["evaluation"]["additionalProperties"])
        self.assertEqual(schema["properties"]["version"]["pattern"], "\\S")
        self.assertEqual(schema["properties"]["description"]["pattern"], "\\S")
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["id"]["pattern"], "^[a-z0-9][a-z0-9_-]*$")
        self.assertIn("jpg", schema["$defs"]["evaluation"]["properties"]["image_file"]["pattern"])
        self.assertIn("webp", schema["$defs"]["evaluation"]["properties"]["image_file"]["pattern"])
        self.assertTrue(schema["$defs"]["evaluation"]["properties"]["failure_ids"]["uniqueItems"])
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["issues"]["items"]["minLength"], 1)
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["issues"]["items"]["pattern"], "\\S")
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["next_action"]["pattern"], "\\S")
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["notes"]["minLength"], 1)
        self.assertEqual(schema["$defs"]["evaluation"]["properties"]["notes"]["pattern"], "\\S")
        result = validate_evaluation_document(document, self.data)
        self.assertEqual(result.errors, [])
        self.assertEqual(len(document["evaluations"]), 1)
        self.assertEqual(document["evaluations"][0]["failure_ids"], ["composition_ratio_mismatch"])

    def test_output_evaluation_rejects_duplicate_failure_ids(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["evaluations"][0]["failure_ids"] = ["composition_ratio_mismatch", "composition_ratio_mismatch"]
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("failure_ids 重复：composition_ratio_mismatch" in error for error in result.errors))

        failure_lexicon = load_failure_fix_json(ROOT / "评估" / "failure_fix_lexicon.json")
        with self.assertRaisesRegex(ValueError, "failure_ids 重复"):
            validate_new_output_failure_ids(
                ["composition_ratio_mismatch", "composition_ratio_mismatch"],
                failure_lexicon,
            )

    def test_output_evaluation_rejects_non_image_file_paths(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["evaluations"][0]["image_file"] = "README.md"
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("image_file 必须是图片文件：README.md" in error for error in result.errors))

    def test_output_evaluation_rejects_invalid_calendar_dates(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["evaluations"][0]["date"] = "2026-99-99"
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("date 不是有效日期：2026-99-99" in error for error in result.errors))

    def test_output_evaluation_rejects_empty_issue_and_notes_text(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["evaluations"][0]["issues"] = ["   "]
        mutated["evaluations"][0]["next_action"] = "   "
        mutated["evaluations"][0]["notes"] = "   "
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("issues 不能包含空值" in error for error in result.errors))
        self.assertTrue(any("缺少 next_action" in error for error in result.errors))
        self.assertTrue(any("缺少 notes" in error for error in result.errors))

    def test_output_evaluation_rejects_blank_metadata_text(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["version"] = "   "
        mutated["description"] = ""
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("出图评分记录缺少 version" in error for error in result.errors))
        self.assertTrue(any("出图评分记录缺少 description" in error for error in result.errors))

    def test_output_evaluation_rejects_unknown_fields_and_invalid_ids(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        mutated = json.loads(json.dumps(document, ensure_ascii=False))
        mutated["draft_note"] = "临时字段不应进入结构化评分记录"
        mutated["evaluations"][0]["id"] = "Preview Furina"
        mutated["evaluations"][0]["draft_note"] = "临时字段"
        result = validate_evaluation_document(mutated, self.data)
        self.assertTrue(any("未知顶层字段：draft_note" in error for error in result.errors))
        self.assertTrue(any("Preview Furina id 必须是小写 slug" in error for error in result.errors))
        self.assertTrue(any("Preview Furina 存在未知字段：draft_note" in error for error in result.errors))

    def test_new_output_evaluation_builder_creates_valid_document(self) -> None:
        scores = parse_output_evaluation_scores(
            [
                "role_consistency=23",
                "composition_ratio=11",
                "material_detail=13",
                "scene_match=9",
                "public_safety=15",
                "text_ui=10",
                "delivery_usefulness=8",
            ]
        )
        record = build_output_evaluation_record(
            self.data,
            "furina_readme_preview",
            "预览图/furina-dessert-01.jpg",
            record_id="preview-furina-dessert-builder",
            record_date="2026-06-10",
            scores=scores,
            public_safe=True,
            decision="keep",
            failure_ids=["composition_ratio_mismatch"],
            issues=["README 样张为横向展示图。"],
            next_action="作为 README 公开预览样张保留。",
            notes="单元测试生成的评分记录。",
        )
        self.assertEqual(record["character"], "furina")
        self.assertEqual(record["total_score"], 89)
        document = build_output_evaluation_document([record], version="test-output-evaluations")
        result = validate_evaluation_document(document, self.data)
        self.assertEqual(result.errors, [])

    def test_new_output_evaluation_cli_outputs_document(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(TOOLS_DIR / "new_output_evaluation.py"),
                "--prompt-pack",
                "furina_readme_preview",
                "--image-file",
                "预览图/furina-dessert-01.jpg",
                "--id",
                "preview-furina-dessert-cli",
                "--date",
                "2026-06-10",
                "--failure-id",
                "composition_ratio_mismatch",
                "--issue",
                "README 样张为横向展示图。",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["$schema"], "output_evaluations.schema.json")
        self.assertEqual(payload["evaluations"][0]["character"], "furina")
        self.assertEqual(payload["evaluations"][0]["failure_ids"], ["composition_ratio_mismatch"])

        failures = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "new_output_evaluation.py"), "--list-failures"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("composition_ratio_mismatch", failures.stdout)

    def test_new_output_evaluation_cli_rejects_non_image_file(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(TOOLS_DIR / "new_output_evaluation.py"),
                "--prompt-pack",
                "furina_readme_preview",
                "--image-file",
                "README.md",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("image_file 必须是图片文件：README.md", result.stderr)

    def test_new_output_evaluation_cli_rejects_invalid_date(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(TOOLS_DIR / "new_output_evaluation.py"),
                "--prompt-pack",
                "furina_readme_preview",
                "--image-file",
                "预览图/furina-dessert-01.jpg",
                "--date",
                "2026-99-99",
            ],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("date 不是有效日期：2026-99-99", result.stderr)

    def test_output_evaluation_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "validate_output_evaluations.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：出图评分记录校验通过", result.stdout)

    def test_output_evaluation_summary_is_current(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        report_path = ROOT / "评估" / "出图评分汇总.md"
        self.assertEqual(report_path.read_text(encoding="utf-8"), render_output_evaluation_summary(document, self.data))
        self.assertIn("composition_ratio_mismatch", report_path.read_text(encoding="utf-8"))

    def test_output_evaluation_summary_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "summarize_output_evaluations.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：出图评分汇总已同步", result.stdout)

    def test_failure_fix_suggestions_are_current(self) -> None:
        document = load_evaluation_json(ROOT / "评估" / "output_evaluations.example.json")
        failure_lexicon = load_failure_fix_json(ROOT / "评估" / "failure_fix_lexicon.json")
        report_path = ROOT / "评估" / "失败修正建议.md"
        report = report_path.read_text(encoding="utf-8")
        self.assertEqual(report, render_fix_suggestions(document, self.data, failure_lexicon))
        self.assertIn("当前没有需要编辑、重生成或拒绝的 failure_ids", report)
        self.assertNotIn("请生成 9:16 竖图", report)

        actionable = json.loads(json.dumps(document, ensure_ascii=False))
        actionable["evaluations"][0]["decision"] = "regenerate"
        actionable_report = render_fix_suggestions(actionable, self.data, failure_lexicon)
        self.assertIn("composition_ratio_mismatch", actionable_report)
        self.assertIn("请生成 9:16 竖图", actionable_report)

    def test_failure_fix_suggestions_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "suggest_failure_fixes.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：失败修正建议已同步", result.stdout)

    def test_project_dashboard_is_current(self) -> None:
        report_path = ROOT / "评估" / "项目仪表盘.md"
        report = report_path.read_text(encoding="utf-8")
        self.assertEqual(report, render_project_dashboard())
        self.assertIn("项目仪表盘", report)
        self.assertIn("Prompt Packs", report)
        self.assertIn("标签覆盖矩阵", report)

    def test_project_dashboard_cli_check_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_project_dashboard.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：项目仪表盘已同步", result.stdout)

    def test_preview_manifest_matches_images(self) -> None:
        preview_dir = ROOT / "预览图"
        manifest_path = preview_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["$schema"], "manifest.schema.json")
        schema_path = preview_dir / manifest["$schema"]
        self.assertTrue(schema_path.exists())
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertIn("images", schema["properties"])
        self.assertIn("preview_image", schema["$defs"])
        self.assertFalse(schema["additionalProperties"])
        self.assertFalse(schema["$defs"]["preview_image"]["additionalProperties"])
        self.assertEqual(schema["properties"]["$schema"]["const"], "manifest.schema.json")
        self.assertEqual(
            schema["properties"]["version"]["pattern"],
            "^20[0-9]{2}-[0-9]{2}-[0-9]{2}-[a-z0-9][a-z0-9-]*$",
        )
        self.assertEqual(schema["properties"]["description"]["pattern"], "\\S")
        self.assertTrue(schema["properties"]["images"]["uniqueItems"])
        for key in ["character", "scene", "caption", "notes"]:
            self.assertEqual(schema["$defs"]["preview_image"]["properties"][key]["pattern"], "\\S")
        manifest_files = {item["file"] for item in manifest["images"]}
        actual_files = {path.name for path in preview_dir.iterdir() if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}}
        self.assertEqual(manifest_files, actual_files)
        self.assertEqual(validate_preview_manifest(manifest, preview_dir, self.data), [])
        for item in manifest["images"]:
            self.assertTrue(item["public_safe"])
            self.assertIn(item["prompt_pack"], {pack["id"] for pack in self.data["packs"]})
            width, height = image_dimensions(preview_dir / item["file"])
            self.assertEqual(item["width"], width)
            self.assertEqual(item["height"], height)
            self.assertEqual(item["aspect_ratio"], reduced_aspect_ratio(width, height))
            self.assertEqual(item["orientation"], classify_orientation(width, height))

    def test_readme_preview_images_match_manifest_captions(self) -> None:
        manifest = json.loads((ROOT / "预览图" / "manifest.json").read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_images: dict[str, dict[str, str]] = {}
        for match in HTML_IMG_RE.finditer(readme):
            attrs = html_tag_attrs(match.group(0))
            src = attrs.get("src", "")
            if src.startswith("预览图/"):
                readme_images[Path(src).name] = attrs

        for item in manifest["images"]:
            with self.subTest(file=item["file"]):
                self.assertIn(item["file"], readme_images)
                self.assertEqual(readme_images[item["file"]].get("alt"), item["caption"])
                self.assertIn(f"<sub>{item['caption']}</sub>", readme)

        errors: list[str] = []
        warnings: list[str] = []
        check_preview_images(errors, warnings)
        self.assertFalse([error for error in errors if "README 预览图" in error or "README 缺少预览图" in error])

    def test_readme_preview_order_matches_manifest_order(self) -> None:
        manifest = json.loads((ROOT / "预览图" / "manifest.json").read_text(encoding="utf-8"))
        manifest_order = [item["file"] for item in manifest["images"]]
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        readme_order: list[str] = []
        for match in HTML_IMG_RE.finditer(readme):
            attrs = html_tag_attrs(match.group(0))
            target = clean_target(attrs.get("src", ""))
            if target.startswith("预览图/"):
                readme_order.append(Path(target).name)

        self.assertEqual(len(manifest_order), len(set(manifest_order)))
        self.assertEqual(len(readme_order), len(set(readme_order)))
        self.assertEqual(readme_order, manifest_order)

    def test_preview_manifest_sync_tool_is_current(self) -> None:
        preview_dir = ROOT / "预览图"
        manifest_path = preview_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        synced = sync_manifest(manifest, preview_dir)
        self.assertEqual(render_preview_manifest(synced), manifest_path.read_text(encoding="utf-8"))

        result = subprocess.run(
            [sys.executable, str(TOOLS_DIR / "sync_preview_manifest.py"), "--check"],
            cwd=ROOT,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        self.assertIn("OK：预览图 manifest 尺寸元数据已同步", result.stdout)

    def test_preview_manifest_rejects_unknown_blank_duplicate_and_unsafe_entries(self) -> None:
        preview_dir = ROOT / "预览图"
        manifest = json.loads((preview_dir / "manifest.json").read_text(encoding="utf-8"))
        mutated = json.loads(json.dumps(manifest, ensure_ascii=False))
        mutated["draft_note"] = "临时字段"
        mutated["$schema"] = "other.schema.json"
        mutated["version"] = "2026/06/10"
        mutated["description"] = "   "
        mutated["images"][0]["draft_note"] = "临时字段"
        mutated["images"][0]["file"] = mutated["images"][1]["file"]
        mutated["images"][0]["character"] = "   "
        mutated["images"][0]["caption"] = "   "
        mutated["images"][0]["prompt_pack"] = "missing_pack"
        mutated["images"][0]["public_safe"] = False
        errors = validate_preview_manifest(mutated, preview_dir, self.data)
        self.assertTrue(any("预览图 manifest 存在未知顶层字段：draft_note" in error for error in errors))
        self.assertTrue(any("$schema 必须是 manifest.schema.json" in error for error in errors))
        self.assertTrue(any("version 必须是日期前缀小写 slug：2026/06/10" in error for error in errors))
        self.assertTrue(any("预览图 manifest 缺少 description" in error for error in errors))
        self.assertTrue(any("预览图 manifest.furina-dessert-02.jpg 存在未知字段：draft_note" in error for error in errors))
        self.assertTrue(any("预览图 manifest file 重复：furina-dessert-02.jpg" in error for error in errors))
        self.assertTrue(any("预览图 manifest.furina-dessert-02.jpg.character 不能为空白" in error for error in errors))
        self.assertTrue(any("预览图 manifest.furina-dessert-02.jpg.caption 不能为空白" in error for error in errors))
        self.assertTrue(any("prompt_pack 不存在：missing_pack" in error for error in errors))
        self.assertTrue(any("public_safe 必须是 true" in error for error in errors))

    def test_gitignore_keeps_local_noise_out(self) -> None:
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        for required in ["__pycache__/", "*.py[cod]", ".venv/", ".env", "原图/", "*.psd", ".DS_Store", "Thumbs.db"]:
            self.assertIn(required, gitignore)

    def test_text_files_use_lf_without_bom(self) -> None:
        errors: list[str] = []
        check_text_file_hygiene(errors)
        self.assertEqual(errors, [])

    def test_markdown_fence_health(self) -> None:
        self.assertIsNone(find_unclosed_markdown_fence("```text\nok\n```\n"))
        self.assertEqual(find_unclosed_markdown_fence("```text\nmissing close\n"), (1, "```"))
        errors: list[str] = []
        warnings: list[str] = []
        check_markdown_health(errors, warnings)
        self.assertFalse([error for error in errors if "代码块未闭合" in error])

    def test_secret_patterns_catch_realistic_tokens_not_placeholders(self) -> None:
        suspicious_samples = [
            "sk-" + "a" * 30,
            "github_pat_" + "A" * 30,
            "ghp_" + "B" * 30,
            "AKIA" + "C" * 16,
            "password=" + "d" * 30,
        ]
        for sample in suspicious_samples:
            with self.subTest(sample=sample[:8]):
                self.assertTrue(any(pattern.search(sample) for _label, pattern in SECRET_PATTERNS))

        placeholders = ["OPENAI_API_KEY", "api_key: <your-key>", "token: ${TOKEN}"]
        for sample in placeholders:
            with self.subTest(sample=sample):
                self.assertFalse(any(pattern.search(sample) for _label, pattern in SECRET_PATTERNS))


if __name__ == "__main__":
    unittest.main()
