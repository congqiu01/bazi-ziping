#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cross-platform (Linux / macOS / Windows) pure Python 3 stdlib builder & verifier
for the `bazi-ziping` single-core dual-edition plugin suite (`pro` & `life`).

Assembles each edition into a temporary staging directory mirroring
`tools/sync_plugin.ps1`, runs `tools/verify_plugin.py` ([1/7]..[7/7]), and
optionally exports release ZIP archives (`bazi-ziping-{pro,life}-v{version}.zip`).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parent.parent
CORE_ROOT = SOURCE_ROOT / "core"
EDITIONS_ROOT = SOURCE_ROOT / "editions"
ASSETS_ROOT = SOURCE_ROOT / "assets"
VERIFY_SCRIPT = Path(__file__).resolve().parent / "verify_plugin.py"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

SKILL_SPECS = (
    ("natal", "bazi_chart.py"),
    ("luck", "bazi_luck.py"),
    ("synastry", "bazi_synastry.py"),
)
SHARED_SCRIPTS = ("bazi_core.py", "export_docx.py", "export_html.py")


def _copy_file(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise FileNotFoundError(f"Required source file missing: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _copy_clean_tree(src_dir: Path, dst_dir: Path) -> None:
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        if item.is_dir():
            if item.name == "__pycache__":
                continue
            _copy_clean_tree(item, dst_dir / item.name)
        elif item.suffix.lower() not in (".pyc", ".pyo"):
            shutil.copy2(item, dst_dir / item.name)


def build_edition_stage(edition: str, stage_dir: Path) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    ed_dir = EDITIONS_ROOT / edition
    _copy_file(ed_dir / "plugin.json", stage_dir / "plugin.json")
    _copy_file(ed_dir / "README.md", stage_dir / "README.md")
    _copy_file(SOURCE_ROOT / "CHANGELOG.md", stage_dir / "CHANGELOG.md")
    license_file = SOURCE_ROOT / "LICENSE"
    if license_file.is_file():
        _copy_file(license_file, stage_dir / "LICENSE")
    _copy_clean_tree(ASSETS_ROOT, stage_dir / "assets")

    for ref_subdir, engine_script in SKILL_SPECS:
        skill_name = f"bazi-{ref_subdir}-{edition}"
        dst = stage_dir / "skills" / skill_name
        _copy_file(ed_dir / "skills" / skill_name / "SKILL.md", dst / "SKILL.md")
        for sname in SHARED_SCRIPTS:
            _copy_file(CORE_ROOT / "scripts" / sname, dst / "scripts" / sname)
        _copy_file(CORE_ROOT / "scripts" / engine_script, dst / "scripts" / engine_script)
        for md in sorted((CORE_ROOT / "references" / ref_subdir).glob("*.md")):
            _copy_file(md, dst / "references" / md.name)


def export_zip(stage_dir: Path, pkg_name: str, out_dir: Path) -> Path:
    manifest = json.loads((stage_dir / "plugin.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{pkg_name}-v{version}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(stage_dir.rglob("*")):
            if file_path.is_file():
                arcname = f"{pkg_name}/{file_path.relative_to(stage_dir).as_posix()}"
                zf.write(file_path, arcname)
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Cross-platform builder and regression verifier for bazi-ziping (Pro & Life)."
    )
    parser.add_argument("--edition", choices=("all", "pro", "life"), default="all")
    parser.add_argument("--export-zip", action="store_true", help="Export release ZIP archives.")
    parser.add_argument(
        "--out-dir",
        default=str(SOURCE_ROOT.parent),
        help="Destination directory for exported ZIP archives (default: repository parent dir).",
    )
    parser.add_argument("--skip-verify", action="store_true", help="Skip verify_plugin.py.")
    args = parser.parse_args()

    targets = ("pro", "life") if args.edition == "all" else (args.edition,)
    out_dir = Path(args.out_dir).resolve()

    with tempfile.TemporaryDirectory(prefix="bazi-ziping-build-") as tmp:
        stage_base = Path(tmp)
        for ed in targets:
            pkg_name = f"bazi-ziping-{ed}"
            stage_dir = stage_base / pkg_name
            print(f"\n============================================================")
            print(f" Building edition: {pkg_name}")
            print(f"============================================================")
            build_edition_stage(ed, stage_dir)

            if not args.skip_verify:
                proc = subprocess.run(
                    [sys.executable, "-B", str(VERIFY_SCRIPT), "--plugin-root", str(stage_dir)],
                    check=False,
                )
                if proc.returncode != 0:
                    print(f"ERROR: verify_plugin.py failed for {pkg_name} (exit {proc.returncode})", file=sys.stderr)
                    return proc.returncode
            else:
                print(f"[SKIP] Verification skipped for {pkg_name}")

            if args.export_zip:
                zp = export_zip(stage_dir, pkg_name, out_dir)
                print(f"\n>>> Exported release archive: {zp} ({zp.stat().st_size} bytes)")

    print("\n[DONE] bazi-ziping cross-platform build & verification completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
