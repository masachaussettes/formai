"""memops の雛形をプロジェクトへ配る。既存のファイルは上書きしない。

  run init_project.py [プロジェクトのフォルダ]   # 省略時は CLAUDE_PROJECT_DIR → git のルート → 今のフォルダ

- 無いファイルは作る。
- 既にあって中身が違うファイルは、横に `<名前>.memops-new` を置く（手で見比べて取り込む）。
- 中身が同じなら何もしない。
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import ROOT  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


def deploy(target):
    created, staged, same = [], [], []
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        dst = target / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            created.append(rel)
        elif dst.read_bytes() == src.read_bytes():
            same.append(rel)
        else:
            new = dst.with_name(dst.name + ".memops-new")
            shutil.copy2(src, new)
            staged.append(rel)
    return created, staged, same


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
    if not target.is_dir():
        print(f"フォルダがない: {target}")
        sys.exit(1)
    created, staged, same = deploy(target)
    print(f"memops の雛形を配った: {target}")
    print(f"- 作った {len(created)} 件")
    for r in created:
        print(f"    {r.as_posix()}")
    print(f"- 既にあり中身が違う {len(staged)} 件（.memops-new を横に置いた。見比べて取り込む）")
    for r in staged:
        print(f"    {r.as_posix()}")
    print(f"- 同じ {len(same)} 件")


if __name__ == "__main__":
    main()
