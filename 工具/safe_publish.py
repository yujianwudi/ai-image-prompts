"""Small, local, rollback-capable writes for generated bundles and scoring logs."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

MANIFEST = "exports.manifest.json"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def manifest_text(outputs: dict[str, bytes]) -> str:
    hashes = {name: digest(value) for name, value in sorted(outputs.items())}
    return json.dumps({"version": 1, "files": hashes}, indent=2, ensure_ascii=False) + "\n"


def previous_hashes(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
        files = obj["files"]
        if obj["version"] != 1 or not isinstance(files, dict) or not files:
            raise ValueError
        for name, value in files.items():
            if (not name or name != Path(name).name or "/" in name or "\\" in name
                    or name in (".", "..", MANIFEST) or not re.fullmatch(r"[a-f0-9]{64}", value)):
                raise ValueError
        return files
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError(f"导出清单损坏，请恢复原清单或改用新目录：{path}") from exc


@contextmanager
def exclusive_write(path: Path):
    """Serialize writers during read/modify/write, including append operations."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name('.' + path.name + '.writing')
    try:
        handle = lock.open('x', encoding='ascii')
    except FileExistsError as exc:
        raise ValueError(f"另一个写入任务正在运行。若确认上次异常退出，请检查锁文件：{lock}") from exc
    try:
        with handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        lock.unlink(missing_ok=True)


def atomic_text(path: Path, text: str, *, backup: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix='.write-') as stage:
        temp = Path(stage) / 'new'
        temp.write_text(text, encoding='utf-8', newline='\n')
        if backup and path.exists():
            old = Path(stage) / 'before'
            shutil.copy2(path, old)
            os.replace(old, path.with_name(path.name + '.bak'))
        os.replace(temp, path)


def publish(out_dir: Path, rendered: dict[str, str]) -> list[Path]:
    """Only touch owned files. Preflight *all* targets before the first replacement."""
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {name: text.encode('utf-8') for name, text in rendered.items()}
    control = out_dir / MANIFEST
    with exclusive_write(control):
        known = previous_hashes(control)
        changed = {}
        for name, new in outputs.items():
            target = out_dir / name
            if target.is_symlink():
                raise ValueError(f"不替换链接：{name}")
            if target.exists():
                old = target.read_bytes()
                if old == new:
                    continue
                if known.get(name) != digest(old):
                    raise ValueError(f"保留未登记或已人工修改的文件：{name}；请先移走副本或改用空目录。")
            changed[name] = new
        retired = []
        for name in sorted(known.keys() - outputs.keys()):
            target = out_dir / name
            # Only pack Markdown may retire, never arbitrary files from the directory.
            if not re.fullmatch(r'[a-z0-9_]+\.md', name) or not target.is_file():
                continue
            if target.is_symlink() or digest(target.read_bytes()) != known[name]:
                print(f"保留已人工修改的旧文件：{name}")
                continue
            retired.append(name)
        new_control = manifest_text(outputs).encode('utf-8')
        if not control.exists() or control.read_bytes() != new_control:
            changed[MANIFEST] = new_control
        if changed or retired:
            _commit(out_dir, changed, retired)
    return [out_dir / name for name in [*outputs, MANIFEST]]


def _commit(directory: Path, changed: dict[str, bytes], retired: list[str]) -> None:
    # Same filesystem; publish the manifest last. A raised write error restores the old set.
    with TemporaryDirectory(dir=directory, prefix='.export-') as tmp:
        stage = Path(tmp)
        before = stage / 'before'
        before.mkdir()
        order = [*retired, *changed]
        for name, data in changed.items():
            (stage / name).write_bytes(data)
        for name in order:
            if (directory / name).exists():
                shutil.copy2(directory / name, before / name)
        committed = []
        try:
            for name in order:
                if name in changed:
                    os.replace(stage / name, directory / name)
                else:
                    (directory / name).unlink()
                committed.append(name)
        except BaseException:
            for name in reversed(committed):
                if (before / name).exists():
                    os.replace(before / name, directory / name)
                else:
                    (directory / name).unlink(missing_ok=True)
            raise
