"""Regression tests for the actual export, copy, log and correction workflows."""
from __future__ import annotations

import base64
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "工具"
sys.path.insert(0, str(TOOLS))

import safe_publish
from audit_character_prompts import audit
from build_project_dashboard import render_dashboard
from build_prompt_book import render_book
from build_prompt_pack import (
    DEFAULT_CONFIG, export_all, load_config, render_api_request_payload, render_compact,
    render_lite, render_pack, render_prompt_feed, search_packs, validate_config,
)
from new_output_evaluation import build_record, default_record_id
from suggest_failure_fixes import render_fix_suggestions
from summarize_output_evaluations import render_summary
from validate_output_evaluations import (
    DEFAULT_EVALUATIONS, DEFAULT_FAILURE_FIX_LEXICON, SCORE_LIMITS, load_json, validate_document,
)


def cli(tool, *argv, ok=True):
    result = subprocess.run([sys.executable, str(TOOLS / (tool + '.py')), *map(str, argv)],
                            cwd=ROOT, capture_output=True, encoding='utf-8')
    if (result.returncode == 0) != ok or 'Traceback' in result.stderr:
        raise AssertionError((result.returncode, result.stdout[:250], result.stderr[:400]))
    return result


class Workflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_config(DEFAULT_CONFIG)
        cls.lex = load_json(DEFAULT_FAILURE_FIX_LEXICON)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.doc = load_json(DEFAULT_EVALUATIONS)
        self.log = self.tmp / '评分.json'

    def new(self, *options, ok=True):
        return cli('new_output_evaluation', '--out', self.log, '--prompt-pack', 'furina_readme_preview',
                   '--image-file', '预览图/furina-dessert-01.jpg', *options, ok=ok)

    def test_export_only_retires_owned_unmodified_documents(self):
        note = self.tmp / '笔记.md'
        note.write_text('私人笔记', encoding='utf-8')
        generated = {p.name: p.read_bytes() for p in export_all(self.data, self.tmp)}
        self.assertEqual(generated, {p.name: p.read_bytes() for p in export_all(self.data, self.tmp)})
        reduced = copy.deepcopy(self.data)
        first, second = reduced['packs'][-2:]
        del reduced['packs'][-2:]
        edited = self.tmp / (first['id'] + '.md')
        edited.write_text('我的修改', encoding='utf-8')
        export_all(reduced, self.tmp)
        self.assertEqual(note.read_text(encoding='utf-8'), '私人笔记')
        self.assertEqual(edited.read_text(encoding='utf-8'), '我的修改')
        self.assertFalse((self.tmp / (second['id'] + '.md')).exists())

    def test_no_inventory_never_overwrites_a_different_file(self):
        (self.tmp / 'README.md').write_bytes(b'manual')
        with self.assertRaisesRegex(ValueError, '人工修改'):
            export_all(self.data, self.tmp)
        self.assertEqual([f.name for f in self.tmp.iterdir()], ['README.md'])
        self.assertEqual((self.tmp / 'README.md').read_bytes(), b'manual')

    def test_conflicting_active_file_aborts_before_publishing(self):
        export_all(self.data, self.tmp)
        (self.tmp / 'firefly_mirror_hall.md').write_bytes(b'manual')
        before = {p.name: p.read_bytes() for p in self.tmp.iterdir()}
        with self.assertRaisesRegex(ValueError, '人工修改'):
            export_all(self.data, self.tmp)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.tmp.iterdir()})

    def test_publish_rolls_back_when_replacement_fails(self):
        safe_publish.publish(self.tmp, {'one.md': 'A', 'two.md': 'B', 'gone.md': 'C'})
        before = {p.name: p.read_bytes() for p in self.tmp.iterdir()}
        real_replace = os.replace

        def fail_one(src, dst):
            if dst == self.tmp / 'two.md':
                raise OSError('simulated write failure')
            real_replace(src, dst)

        with patch.object(safe_publish.os, 'replace', side_effect=fail_one):
            with self.assertRaisesRegex(OSError, 'simulated'):
                safe_publish.publish(self.tmp, {'one.md': 'updated', 'added.md': 'new', 'two.md': 'changed'})
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.tmp.iterdir()})

    def test_append_preserves_old_and_default_rejects_clobber(self):
        self.new('--id', 'a')
        old = self.log.read_bytes()
        self.new('--id', 'b', ok=False)
        self.assertEqual(self.log.read_bytes(), old)
        self.new('--id', 'b', '--append')
        self.assertEqual([x['id'] for x in load_json(self.log)['evaluations']], ['a', 'b'])
        self.assertEqual(self.log.with_name('评分.json.bak').read_bytes(), old)
        good = self.log.read_bytes()
        self.new('--id', 'a', '--append', ok=False)
        self.new('--record-only', '--append', ok=False)
        self.assertEqual(self.log.read_bytes(), good)
        self.new('--overwrite', '--id', 'c')
        self.assertEqual([x['id'] for x in load_json(self.log)['evaluations']], ['c'])
        self.assertEqual(self.log.with_name('评分.json.bak').read_bytes(), good)

    def test_invalid_append_or_busy_writer_leaves_log_alone(self):
        self.log.write_bytes(b'{}')
        self.new('--append', ok=False)
        with safe_publish.exclusive_write(self.log):
            self.new('--overwrite', ok=False)
        self.assertEqual(self.log.read_bytes(), b'{}')

    def test_chinese_names_and_repeated_shots_create_unique_ids(self):
        samples = ['飞鸟甲.png', '海边乙.png', '飞鸟甲.png', '街景01.png', '图片01.png']
        self.assertEqual(len({default_record_id('firefly_sea_gulls', f) for f in samples}), len(samples))

    def test_drafts_examples_and_legacy_are_not_real_scores(self):
        record = build_record(self.data, 'furina_readme_preview', '预览图/furina-dessert-02.jpg')
        self.doc['evaluations'].append(record)
        legacy = dict(self.doc['evaluations'][0], id='old-score')
        del legacy['status'], legacy['source']
        self.doc['evaluations'].append(legacy)
        report = render_summary(self.doc, self.data, self.lex)
        self.assertIn('平均总分：未测', report)
        self.assertNotIn('44.5', report)
        self.assertIn('实测均分：未测', render_dashboard(evaluations=self.doc))
        trial = dict(self.doc['evaluations'][0], source='trial', id='real-record')
        self.doc['evaluations'].append(trial)
        self.assertIn('平均总分：89 / 100', render_summary(self.doc, self.data, self.lex))
        self.assertIn('实测均分：89.0 / 100', render_dashboard(evaluations=self.doc))

    def test_review_requires_explicit_score_and_attaches_digests(self):
        self.new('--status', 'reviewed', ok=False)
        self.assertFalse(self.log.exists())
        scores = [token for k, v in SCORE_LIMITS.items() for token in ('--score', f'{k}={v}')]
        self.new('--status', 'reviewed', '--variant', 'lite', '--decision', 'keep', '--public-safe',
                 '--size', '720x540', '--task-id', 'run-01', *scores)
        row = load_json(self.log)['evaluations'][0]
        self.assertEqual(row['status'], 'reviewed')
        self.assertEqual(row['total_score'], 100)
        self.assertEqual(row['prompt_sha256'], safe_publish.digest(render_lite(self.data, row['prompt_pack']).strip().encode()))
        self.assertEqual(row['image_sha256'], safe_publish.digest((ROOT / row['image_file']).read_bytes()))
        self.assertIn('平均总分：100 / 100', render_summary(load_json(self.log), self.data, self.lex))

    def test_private_reports_remain_next_to_log(self):
        self.new('--id', 'my-draft')
        for name, title in [('summarize_output_evaluations','出图评分汇总'), ('suggest_failure_fixes','失败修正建议'),
                            ('build_project_dashboard','项目仪表盘')]:
            public = ROOT / '评估' / (title + '.md')
            before = public.read_bytes()
            cli(name, '--file', self.log)
            self.assertTrue((self.tmp / ('评分.' + title + '.md')).exists())
            self.assertEqual(public.read_bytes(), before)

    def test_private_dashboard_counts_only_completed_trials_by_variant(self):
        demo = self.doc['evaluations'][0]
        self.doc['evaluations'].extend([
            dict(demo, source='trial', id='trial-1', variant='lite'),
            dict(demo, source='trial', id='trial-2', variant='lite', decision='edit'),
            dict(demo, source='trial', id='draft', variant='compact', status='draft'),
        ])
        text = render_dashboard(evaluations=self.doc, private=True)
        self.assertIn('| 极简 | 2 | 1 | 89.0 |', text)
        self.assertNotIn('| 单段 |', text)
        self.assertNotIn('../生成提示词', text)

    def test_custom_prompt_digest_and_invalid_log_do_not_overwrite(self):
        prompt = self.tmp / '改词.txt'
        prompt.write_text('  实际发送的文字。\n', encoding='utf-8-sig')
        self.new('--prompt-file', prompt)
        row = load_json(self.log)['evaluations'][0]
        self.assertEqual(row['variant'], 'custom')
        self.assertEqual(row['prompt_sha256'], safe_publish.digest('实际发送的文字。'.encode()))
        self.assertNotIn('实际发送的文字', self.log.read_text(encoding='utf-8'))
        self.doc['evaluations'][0]['scores']['public_safety'] = '待定'
        self.log.write_text(json.dumps(self.doc), encoding='utf-8')
        before = self.log.read_bytes()
        self.new('--append', ok=False)
        self.assertEqual(self.log.read_bytes(), before)
        self.assertIn('public_safety', cli('validate_output_evaluations', '--file', self.log, '--check', ok=False).stdout)

    def test_fix_respects_exact_and_near_and_skips_missing_placeholders(self):
        record = self.doc['evaluations'][0]
        record.update(decision='edit', failure_ids=['composition_ratio_mismatch'])
        for template, phrase in [('mirror_hall', '严格 9:16'), ('sea_gulls', '4:3 横图'), ('readme_preview', '近似比例')]:
            record['prompt_pack'] = 'furina_' + template
            self.assertIn(phrase, render_fix_suggestions(self.doc, self.data, self.lex))
        lexicon = copy.deepcopy(self.lex)
        rule = next(r for r in lexicon['rules'] if r['id'] == 'composition_ratio_mismatch')
        rule['fix_prompt'] += '待补 {未知描述}'
        text = render_fix_suggestions(self.doc, self.data, lexicon)
        self.assertIn('修正信息不完整', text)
        self.assertNotIn('```text', text)

    def test_offline_book_has_exact_catalog_and_only_approved_photos(self):
        html = render_book()
        match = re.search(r'<script type="application/json" id="catalog">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match)
        db = json.loads(match[1])
        feed = json.loads(render_prompt_feed(self.data))
        self.assertEqual(len({row['id'] for row in db['rows']}), 44)
        self.assertEqual([{k: r[k] for k in feed[0]} for r in db['rows']], feed)
        self.assertEqual(db['aliases']['横屏'], '4:3')
        for r in db['rows']:
            self.assertEqual(dict(r['profile'], prompt=r['prompt']), render_api_request_payload(self.data, r['id']))
        self.assertNotRegex(html, r'(?i)(?:src|href)=["\'](?:https?:|file:|//)|\bfetch\(')
        self.assertNotIn('评估/本地', html)
        approved = [ROOT / '预览图' / ('furina-' + name + '.jpg')
                    for name in ('night-01', 'night-02', 'dessert-01', 'dessert-02')]
        self.assertEqual(len(db['photos']), 4)
        self.assertEqual({p['src'] for p in db['photos']},
                         {'data:image/jpeg;base64,' + base64.b64encode(p.read_bytes()).decode() for p in approved})

    def test_book_rebuild_and_reject_invalid_output(self):
        out = self.tmp / '镜头笔记.html'
        cli('build_prompt_book', '--out', out)
        self.assertEqual(out.read_text(encoding='utf-8'), render_book())
        cli('build_prompt_book', '--out', self.log, ok=False)
        self.assertFalse(self.log.exists())
        cli('build_prompt_book', '--out', TOOLS / 'prompt_book.html', ok=False)

    def test_role_and_scene_limits_apply_in_both_paths(self):
        for fid in ['furina_contamination', 'wind_drift', 'mirror_phone_duplicate']:
            self.doc['evaluations'][0].update(decision='edit', failure_ids=[fid])
            result = validate_document(self.doc, self.data, failure_lexicon=self.lex)
            self.assertTrue(any('不适用于' in error for error in result.errors))
            self.assertNotIn('```text', render_fix_suggestions(self.doc, self.data, self.lex))
        self.new('--failure-id', 'furina_contamination', ok=False)
        self.assertFalse(self.log.exists())

    def test_correct_hair_and_no_unfilled_fields_for_any_role(self):
        for cid, char in self.data['characters'].items():
            row = self.doc['evaluations'][0]
            row.update(character=cid, prompt_pack=cid + '_readme_preview', decision='edit', failure_ids=['wrong_hair_color'])
            report = render_fix_suggestions(self.doc, self.data, self.lex)
            self.assertIn(char['hair'], report)
            self.assertNotIn('{正确发型描述}', report)
            if cid != 'furina':
                row['failure_ids'] = ['furina_contamination']
                self.assertIn('当前角色不是芙宁娜', render_fix_suggestions(self.doc, self.data, self.lex))

    def test_dessert_never_describes_cupcake_icing_on_cookie(self):
        for fn in [render_pack, render_compact, render_lite]:
            text = fn(self.data, 'dori_dessert_counter')
            self.assertIn('饼干', text)
            self.assertNotIn('奶油', text)
            self.assertNotIn('纸托', text)

    def test_quick_variants_and_extra_constraints_are_audited(self):
        for key in ['lite_action', 'extra_constraints']:
            item = copy.deepcopy(self.data)
            pack = next(p for p in item['packs'] if p['id'] == 'firefly_sea_gulls')
            addition = '必须戴芙宁娜的蓝黑小礼帽。'
            if key == 'lite_action':
                pack[key] += addition
            else:
                pack[key].append(addition)
            self.assertTrue(any('正向段混入' in err for err in audit(item).errors))
            with self.assertRaisesRegex(ValueError, '预检'):
                export_all(item, self.tmp)
            self.assertFalse(list(self.tmp.iterdir()))

    def test_tag_aliases_width_and_positive_character_features(self):
        for a, b in [('芙宁娜 夜景', '芙宁娜 夜街'), ('角色卡','角色参考卡'), ('9：16','9:16'),
                     ('横屏','4:3'), ('竖图','9:16'), ('镜面自拍','对镜自拍')]:
            self.assertEqual(search_packs(self.data, a), search_packs(self.data, b))
            self.assertTrue(search_packs(self.data, a))
        self.assertEqual({p['character'] for p in search_packs(self.data, '蓝黑小礼帽')}, {'furina'})
        self.assertEqual({p['character'] for p in search_packs(self.data, '银灰长发')}, {'firefly'})
        self.assertEqual(search_packs(self.data, '朵莉亚'), [])

    def test_list_filters_json_and_friendly_error(self):
        def listing(*opts):
            return json.loads(cli('build_prompt_pack', *opts, '--format', 'json').stdout)
        self.assertEqual(len(listing('--list', '--tag', '横屏')), 16)
        self.assertEqual(listing('--tag', '4:3'), listing('--list', '--tag', '4:3'))
        self.assertEqual(listing('--search', '流萤 海鸥')[0]['id'], 'firefly_sea_gulls')
        self.assertEqual(listing('--search', '无匹配意图xyz'), [])
        self.assertIn('firefly_sea_gulls', cli('build_prompt_pack', 'firefly_sea_gull', ok=False).stderr)
        cli('build_prompt_pack', '--search', '夜街', '--format', 'api-json', ok=False)

    def test_exact_policy_does_not_accept_close_sizes(self):
        data = copy.deepcopy(self.data)
        data['templates']['mirror_hall']['api_profile']['size'] = '1024x1824'
        self.assertTrue(any('严格 9:16' in e for e in validate_config(data)))
        self.assertEqual(validate_config(self.data), [])

    def test_all_three_texts_are_distinct_and_match_exports(self):
        rows = json.loads(render_prompt_feed(self.data))
        for field in ('prompt', 'prompt_compact', 'prompt_lite'):
            self.assertEqual(len({r[field] for r in rows}), len(rows))
        for row in rows:
            k = row['id']
            self.assertTrue(100 <= len(row['prompt_lite']) <= 180)
            self.assertEqual(row['prompt_lite'], render_lite(self.data, k).strip())
            self.assertEqual(row['prompt_compact'], render_compact(self.data, k).strip())
            md = render_pack(self.data, k, markdown=True)
            for field in ('prompt', 'prompt_lite', 'prompt_compact'):
                self.assertIn(row[field], md)
            self.assertEqual(row['prompt'], render_api_request_payload(self.data, k)['prompt'])


if __name__ == '__main__':
    unittest.main()
