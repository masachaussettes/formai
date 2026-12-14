"""memops の雛形をプロジェクトへ配る。既存のファイルは上書きしない。

  run init_project.py [プロジェクトのフォルダ]   # 省略時は CLAUDE_PROJECT_DIR → git のルート → 今のフォルダ

- 無いファイルは作る。中身が同じなら何もしない。
- 既にあって中身が違うファイル:
  - 末尾に足しても壊れないもの（MARKED）は、元の内容を先頭に残し、末尾に
    memops の部分を区切り付きで足す。変える前に .arcv/<日時>/ へ退避する（git 管理外）。
    2 回目以降は区切りの中だけを入れ替える。雛形の中身が既に含まれていれば何もしない。
  - それ以外（JSON・HTML・記憶の事項・例・タスクの雛形）は、横に `<名前>.memops-new` を置く。
"""
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import ROOT  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
ARCHIVE = ".arcv"
MD = ("<!-- memops:start -->", "<!-- memops:end -->")
HASH = ("# memops:start", "# memops:end")
# 末尾に区切り付きで足すファイル（雛形からの相対パス）。ほかは .memops-new を横に置く
MARKED = {
    "AGENTS.md": MD,
    "CLAUDE.md": MD,
    "CONSTRAINTS.md": MD,
    "tasks/README.md": MD,
    ".claude/memories/.gitignore": HASH,
}


def merged(text, tmpl, marks):
    """既存の text に memops の部分を足した結果。足す必要がなければ None。"""
    nl = "\r\n" if "\r\n" in text else "\n"
    body = tmpl.replace("\r\n", "\n").strip("\n")
    start, end = marks
    block = nl.join([start, *body.split("\n"), end])
    i = text.find(start)
    j = text.find(end, i + len(start)) if i >= 0 else -1
    if i >= 0 and j >= 0:  # 区切りがあれば、中だけを入れ替える
        out = text[:i] + block + text[j + len(end):]
    elif body in text.replace("\r\n", "\n"):  # 区切りは無いが、雛形の中身は既にある
        return None
    else:
        out = text.rstrip("\r\n") + nl + nl + block + nl
    return None if out == text else out


def archive(target, rel, stamp):
    base = target / ARCHIVE
    base.mkdir(exist_ok=True)
    ign = base / ".gitignore"
    if not ign.exists():
        ign.write_text("*\n", encoding="utf-8")
    dst = base / stamp / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target / rel, dst)


def deploy(target, stamp=None):
    stamp = stamp or f"{datetime.now():%Y%m%d-%H%M%S}"
    created, appended, staged, same = [], [], [], []
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        dst = target / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            created.append(rel)
            continue
        if dst.read_bytes() == src.read_bytes():
            same.append(rel)
            continue
        marks = MARKED.get(rel.as_posix())
        if marks:
            try:
                text = dst.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                marks = None  # 読めない文字コードは触らずに横に置く
        if marks:
            out = merged(text, src.read_text(encoding="utf-8"), marks)
            if out is None:
                same.append(rel)
            else:
                archive(target, rel, stamp)
                dst.write_bytes(out.encode("utf-8"))
                appended.append(rel)
            continue
        new = dst.with_name(dst.name + ".memops-new")
        shutil.copy2(src, new)
        staged.append(rel)
    return created, appended, staged, same, stamp


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    target = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT
    if not target.is_dir():
        print(f"フォルダがない: {target}")
        sys.exit(1)
    created, appended, staged, same, stamp = deploy(target)
    print(f"memops の雛形を配った: {target}")
    print(f"- 作った {len(created)} 件")
    for r in created:
        print(f"    {r.as_posix()}")
    where = f"（元は {ARCHIVE}/{stamp}/ に退避）" if appended else ""
    print(f"- 既にあり、末尾に memops の部分を足した {len(appended)} 件{where}")
    for r in appended:
        print(f"    {r.as_posix()}")
    print(f"- 既にあり中身が違う {len(staged)} 件（.memops-new を横に置いた。見比べて取り込む）")
    for r in staged:
        print(f"    {r.as_posix()}")
    print(f"- 同じ {len(same)} 件")


if __name__ == "__main__":
    main()
