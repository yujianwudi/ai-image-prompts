from __future__ import annotations

import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "工具"
sys.path.insert(0, str(TOOLS))

from build_prompt_pack import (  # noqa: E402
    DEFAULT_CONFIG,
    GENERATED_FEED,
    load_config,
    render_api_request_payload,
    render_compact,
    render_pack,
    render_prompt_feed,
    search_packs,
    validate_config,
)
from build_project_dashboard import render_dashboard  # noqa: E402
from audit_character_prompts import audit  # noqa: E402
from suggest_failure_fixes import render_fix_suggestions  # noqa: E402
from validate_gpt_image2_parameters import validate_size_spec  # noqa: E402


class PhotoSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_config(DEFAULT_CONFIG)

    def test_positive_role_leak_is_not_hidden_by_negative_guards(self) -> None:
        config = copy.deepcopy(self.data)
        pack = next(p for p in config["packs"] if p["id"] == "firefly_sea_gulls")
        pack["action"] += "她扶住蓝黑小礼帽。"
        self.assertTrue(any("firefly_sea_gulls 正向段混入" in message for message in audit(config).errors))
        config["characters"]["firefly"]["anchor"] = "一位成年 coser。"
        self.assertTrue(any("firefly 的主体锚点" in message for message in audit(config).errors))

    def test_each_combination_has_a_distinct_action(self) -> None:
        for tid in self.data["templates"]:
            group = [p for p in self.data["packs"] if p["template"] == tid]
            with self.subTest(template=tid):
                self.assertEqual({p["character"] for p in group}, set(self.data["characters"]))
                self.assertEqual(len({p["action"] for p in group}), len(group))

    def test_mixed_or_missing_ratio_is_rejected(self) -> None:
        for ratios in ([], ["9:16", "4:3"]):
            item = copy.deepcopy(self.data)
            tags = item["templates"]["night_walk"]["tags"]
            tags.remove("4:3")
            tags.extend(ratios)
            self.assertTrue(any("一个画幅标签" in x for x in validate_config(item)))

    def test_landscape_is_not_a_loophole_for_arbitrary_sizes(self) -> None:
        for name, size in [("night_walk", "1024x1824"), ("sea_gulls", "1536x1024"),
                           ("snow_lamp", "1536x1152"), ("mirror_hall", "1024x0")]:
            item = copy.deepcopy(self.data)
            item["templates"][name]["api_profile"]["size"] = size
            self.assertTrue(any(f"templates.{name}.api_profile.size" in x for x in validate_config(item)))
        item = copy.deepcopy(self.data)
        item["templates"]["night_walk"]["composition"] = "9:16 竖图，夜街"
        self.assertTrue(any("composition 与画幅标签" in x for x in validate_config(item)))

    def test_exact_and_near_are_different(self) -> None:
        self.assertTrue(validate_size_spec("1008x1792").is_exact_9_16)
        self.assertTrue(validate_size_spec("1536x1152").is_exact_4_3)
        for size in ("1024x1824", "1088x1936"):
            spec = validate_size_spec(size)
            self.assertTrue(spec.is_near_9_16)
            self.assertFalse(spec.is_exact_9_16)
        self.assertFalse(validate_size_spec("0x0").is_valid)

    def test_ratio_cli_exit_codes(self) -> None:
        for flag, size, expected in [("--exact-9-16", "1008x1792", 0), ("--exact-9-16", "1024x1824", 1),
                                     ("--require-4-3", "1536x1152", 0), ("--require-4-3", "1152x1536", 1),
                                     ("--require-4-3", "bad", 1), ("--check", "1024x1536", 1)]:
            result = subprocess.run([sys.executable, str(TOOLS / "validate_gpt_image2_parameters.py"),
                                     flag, "--size", size], capture_output=True)
            self.assertEqual(result.returncode, expected, result.stdout)
            self.assertNotIn(b"Traceback", result.stderr)

    def test_search_uses_positive_fields_and_intersection(self) -> None:
        for q in ("流萤 海鸥", "FIREFLY  海鸥", "1536x1152 流萤 飞鸟"):
            self.assertEqual([p["id"] for p in search_packs(self.data, q)], ["firefly_sea_gulls"])
        self.assertEqual(search_packs(self.data, "流萤 海鸥", "9:16"), [])
        self.assertTrue(all(p["character"] == "furina" for p in search_packs(self.data, "芙宁娜")))
        self.assertEqual(len(search_packs(self.data, "夜街", "4:3")), len(self.data["characters"]))

    def test_source_and_api_share_full_text(self) -> None:
        text = render_prompt_feed(self.data)
        self.assertEqual(text, (ROOT / "生成提示词" / GENERATED_FEED).read_text(encoding="utf-8"))
        entries = json.loads(text)
        self.assertEqual([r["id"] for r in entries], [p["id"] for p in self.data["packs"]])
        for row in entries:
            payload = render_api_request_payload(self.data, row["id"])
            self.assertEqual(row["prompt"], payload["prompt"])
            self.assertEqual(row["size"], payload["size"])
            self.assertEqual(row["mode"], "generate")
            self.assertFalse(row["needs_ref"])
            self.assertEqual(row["preview"], "")

    def test_short_variant_retains_pose_frame_and_safety(self) -> None:
        for p in self.data["packs"]:
            short = render_compact(self.data, p["id"]).strip()
            self.assertNotIn("\n", short)
            self.assertIn(short, render_pack(self.data, p["id"], markdown=True))
            self.assertLess(len(short), len(render_pack(self.data, p["id"])))
            for key in ("非低俗", "不性感化", p["action"], self.data["templates"][p["template"]]["composition"]):
                self.assertIn(key, short)

    def test_framing_fix_uses_the_selected_pack(self) -> None:
        doc = json.loads((ROOT / "评估/output_evaluations.example.json").read_text(encoding="utf-8"))
        lexicon = json.loads((ROOT / "评估/failure_fix_lexicon.json").read_text(encoding="utf-8"))
        doc["evaluations"][0].update(prompt_pack="furina_dessert_counter", decision="regenerate")
        report = render_fix_suggestions(doc, self.data, lexicon)
        self.assertIn("请生成 4:3 横图（1536x1152）", report)
        self.assertNotIn("请生成 9:16", report)
        self.assertNotIn("{目标画幅}", report)

    def test_dashboard_does_not_hide_a_gap_behind_duplicate_packs(self) -> None:
        config = copy.deepcopy(self.data)
        config["packs"][-1].update(template=config["packs"][-2]["template"], character=config["packs"][-2]["character"])
        self.assertIn("覆盖：存在缺口", render_dashboard(config=config))


if __name__ == "__main__":
    unittest.main()
