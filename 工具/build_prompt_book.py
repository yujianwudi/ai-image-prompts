"""Create a self-contained reader with no remote assets or image-generation calls."""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

from build_prompt_pack import (
    DEFAULT_CONFIG, ROOT, check_publishable, load_config, positive_terms, render_prompt_feed, search_aliases,
)
from safe_publish import atomic_text, exclusive_write

DEFAULT_BOOK = ROOT / '本地输出' / '提示词手册.html'
TEMPLATE = Path(__file__).with_name('prompt_book.html')


def render_book() -> str:
    config = load_config(DEFAULT_CONFIG)
    check_publishable(config)
    rows = json.loads(render_prompt_feed(config))
    packs = {p['id']: p for p in config['packs']}
    for row in rows:
        pack = packs[row['id']]
        row['index'] = positive_terms(config, pack)
        row['profile'] = config['templates'][pack['template']]['api_profile']
    # Only the four original public study photographs, never an inferred result for a new prompt.
    gallery = ROOT / '预览图'
    images = json.loads((gallery / 'manifest.json').read_text(encoding='utf-8'))['images']
    approved = {item['file']: item for item in images if item['public_safe'] is True}
    photos = []
    for name in ('furina-night-01.jpg', 'furina-night-02.jpg', 'furina-dessert-01.jpg', 'furina-dessert-02.jpg'):
        if name in approved and (gallery / name).is_file():
            encoded = base64.b64encode((gallery / name).read_bytes()).decode('ascii')
            photos.append({'title': approved[name]['caption'], 'src': 'data:image/jpeg;base64,' + encoded})
    data = json.dumps({'rows': rows, 'aliases': search_aliases(), 'photos': photos},
                      ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    return TEMPLATE.read_text(encoding='utf-8').replace('__PROMPT_DATA__', data)


def main() -> int:
    parser = argparse.ArgumentParser(description='生成可离线搜索、收藏、复制的单文件手册。')
    parser.add_argument('--out', type=Path, default=DEFAULT_BOOK)
    args = parser.parse_args()
    if args.out.suffix.lower() != '.html' or args.out.resolve() == TEMPLATE.resolve():
        parser.error('请选择单独的 .html 输出文件。')
    try:
        with exclusive_write(args.out):
            atomic_text(args.out, render_book(), backup=True)
    except (OSError, ValueError, KeyError) as exc:
        print(f'手册未写入：{exc}', file=sys.stderr)
        return 1
    print(f'已生成：{args.out.resolve()}')
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
