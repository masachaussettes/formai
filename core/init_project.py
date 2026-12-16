"""memops の雛形をプロジェクトへ配る。既存のファイルは上書きしない。

  run init_project.py [プロジェクトのフォルダ]   # 省略時は CLAUDE_PROJECT_DIR → git のルート → 今のフォルダ
  run init_project.py --dry-run [フォルダ]      # 何も変えずに、実行したら何が起きるかだけを出す

- --dry-run: 関係するファイルだけを一時フォルダに写し、そこで同じ処理を走らせて結果を出す（本物は触らない）。

- 無いファイルは作る。中身が同じなら何もしない。
- 末尾に足しても壊れないもの（MARKED）:
  - 無ければ、区切りで囲んで作る。
  - 区切りが無く、memops の雛形もまだ入っていなければ、.arcv/<日時>/ へ退避して
    （git 管理外）、元の内容を先頭に残したまま末尾に区切り付きで足す。
  - 区切りがあって中が雛形と同じ、または雛形がそのまま含まれていれば、何もしない。
  - 区切りが片方だけ・2 組以上・順序が逆なら、壊れているとみなし、触らずに .memops-new を置く。
  - 区切りの中が書き換えられている（欄を埋めた・雛形が新しくなった）か、区切りは無いが
    memops の雛形が入っている（以前の版で導入した）なら、触らずに .memops-new を横に置く。
    区切りの中も自動では入れ替えない（利用者が埋めた値を消さないため）。
- UTF-8 で読めないものも、触らずに .memops-new を置く。
- .memops-new が既にあって中身が違えば .memops-new-2, -3 … の別名で置く。退避先の日時フォルダも重なれば -2, -3 … を付ける。
- それ以外（JSON・HTML・記憶の事項・例・タスクの雛形）は、既にあって中身が違えば .memops-new を横に置く。
"""
import shutil
import subprocess
import sys
import tempfile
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
    ".claude/agent-memory/_memops/.gitignore": HASH,
}
# 使い始めれば雛形と違って当然の記憶。既にあれば触らない（.memops-new も置かない）
KEEP = {
    ".claude/agent-memory/_memops/facts.md",
    ".claude/agent-memory/_memops/now.md",
    ".claude/agent-memory/_memops/MEMORY.md",
}
# 書き方の例。記憶を使い始めた後（facts.md がある）は、消されていても作り直さない
EXAMPLES = {
    ".claude/agent-memory/_memops/feedback-example.md",
    ".claude/agent-memory/_memops-entities/example.md",
}


def body_of(tmpl):
    return tmpl.replace("\r\n", "\n").strip("\n")


def block(body, marks, nl="\n"):
    return nl.join([marks[0], *body.split("\n"), marks[1]])


def classify(text, tmpl, marks):
    """既存の text への扱い: ("same", None) / ("stage", None) / ("append", 新しい中身)。"""
    body = body_of(tmpl)
    flat = text.replace("\r\n", "\n")
    start, end = marks
    ns, ne = flat.count(start), flat.count(end)
    i, j = flat.find(start), flat.find(end)
    if (ns, ne) == (1, 1) and i < j:  # 区切りがある: 中が雛形と同じなら何もしない。違えば触らない
        return ("same", None) if flat[i + len(start):j].strip("\n") == body else ("stage", None)
    if ns or ne:  # 片方だけ・2 組以上・順序が逆: 区切りが壊れている。触らない
        return "broken", None
    if body in flat:
        return "same", None
    head = next((l for l in body.split("\n") if l.strip()), "")
    if head and head in flat:  # 区切りは無いが memops の雛形が入っている（以前の版で導入）
        return "stage", None
    nl = "\r\n" if "\r\n" in text else "\n"
    return "append", text.rstrip("\r\n") + nl + nl + block(body, marks, nl) + nl


def free_stamp(target, stamp):
    """退避先の日時フォルダが既にあれば -2, -3 … を付ける（前の退避を上書きしない）。"""
    base, name, n = target / ARCHIVE, stamp, 1
    while (base / name).exists():
        n += 1
        name = f"{stamp}-{n}"
    return name


def stage(src, dst):
    """.memops-new を横に置く。既にあって中身が違えば -2, -3 … の別名にする。置いた名前を返す。"""
    n, new = 1, dst.with_name(dst.name + ".memops-new")
    while new.exists():
        if new.read_bytes() == src.read_bytes():
            return new
        n += 1
        new = dst.with_name(f"{dst.name}.memops-new-{n}")
    shutil.copy2(src, new)
    return new


def archive(target, rel, stamp):
    base = target / ARCHIVE
    base.mkdir(exist_ok=True)
    ign = base / ".gitignore"
    if not ign.exists():
        ign.write_text("*\n", encoding="utf-8")
    dst = base / stamp / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target / rel, dst)


OLD_MEM = ".claude/memories"          # 0.3 以前の記憶の場所（.claude/ の保護で AI が書けない）
NEW_MEM = ".claude/agent-memory/_memops"


def migrate(target):
    """古い .claude/memories/ を新しい場所へ移す。git 管理下なら git mv。結果の文を返す。"""
    old, new = target / OLD_MEM, target / NEW_MEM
    if not old.is_dir():
        return ""
    if not (target / ".claude" / "memops.json").exists():  # memops 以外の仕組みの記憶かもしれない
        return (f"{OLD_MEM}/ があるが、memops で入れたものか分からない（.claude/memops.json が無い）ので移していない。"
                f"memops の記憶なら {NEW_MEM}/ へ手で移す。別の仕組みの記憶なら、そのまま残す")
    if new.exists():
        return (f"古い {OLD_MEM}/ と新しい {NEW_MEM}/ の両方がある。触っていない。"
                f"中身を見比べて {NEW_MEM}/ にまとめ、{OLD_MEM}/ を消す")
    new.parent.mkdir(parents=True, exist_ok=True)
    tracked = subprocess.run(["git", "ls-files", "--", OLD_MEM], cwd=target, capture_output=True, text=True)
    if tracked.returncode == 0 and tracked.stdout.strip():
        r = subprocess.run(["git", "mv", OLD_MEM, NEW_MEM], cwd=target, capture_output=True, text=True)
        if r.returncode == 0:
            if old.is_dir():  # git 管理外のもの（session-log など）が残っていれば一緒に移す
                for p in list(old.rglob("*")):
                    if p.is_file():
                        dst = new / p.relative_to(old)
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(p), str(dst))
                shutil.rmtree(old, ignore_errors=True)
            return f"記憶を {OLD_MEM}/ から {NEW_MEM}/ へ移した（git mv。コミットはしていない）"
    shutil.move(str(old), str(new))
    return f"記憶を {OLD_MEM}/ から {NEW_MEM}/ へ移した"


OLD_ENT = NEW_MEM + "/entities"        # 0.4 の実体の場所（サブフォルダは .claude/ の保護から外れない）
NEW_ENT = ".claude/agent-memory/_memops-entities"
OLD_NOTE = "正本は `.claude/memories/`"


def migrate_entities(target):
    """_memops/entities/ を _memops-entities/ へ移し、MEMORY.md の古い場所の説明を直す。結果の文のリストを返す。"""
    out = []
    old, new = target / OLD_ENT, target / NEW_ENT
    if old.is_dir():
        if new.exists():
            out.append(f"古い {OLD_ENT}/ と新しい {NEW_ENT}/ の両方がある。触っていない。"
                       f"中身を見比べて {NEW_ENT}/ にまとめ、{OLD_ENT}/ を消す")
        else:
            tracked = subprocess.run(["git", "ls-files", "--", OLD_ENT], cwd=target, capture_output=True, text=True)
            how = ""
            if tracked.returncode == 0 and tracked.stdout.strip() and subprocess.run(
                    ["git", "mv", OLD_ENT, NEW_ENT], cwd=target, capture_output=True).returncode == 0:
                how = "（git mv。コミットはしていない）"
                if old.is_dir():  # git 管理外のものが残っていれば一緒に移す
                    for p in list(old.rglob("*")):
                        if p.is_file():
                            dst = new / p.relative_to(old)
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(str(p), str(dst))
                    shutil.rmtree(old, ignore_errors=True)
            else:
                shutil.move(str(old), str(new))
            out.append(f"実体を {OLD_ENT}/ から {NEW_ENT}/ へ移した{how}")
    idx = target / NEW_MEM / "MEMORY.md"
    if idx.exists():
        try:
            text = idx.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            text = ""
        if OLD_NOTE in text:
            idx.write_bytes(text.replace(OLD_NOTE, f"正本は `{NEW_MEM}/`（実体は `{NEW_ENT}/`）").encode("utf-8"))
            out.append(f"{NEW_MEM}/MEMORY.md の古い場所の説明を書き換えた")
    return out


def deploy(target, stamp=None):
    stamp = free_stamp(target, stamp or f"{datetime.now():%Y%m%d-%H%M%S}")
    created, appended, staged, same, broken, kept = [], [], [], [], [], []
    started = (target / ".claude/agent-memory/_memops/facts.md").exists()
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        dst = target / rel
        marks = MARKED.get(rel.as_posix())
        if started and (rel.as_posix() in EXAMPLES or (rel.as_posix() in KEEP and dst.exists())):
            if dst.exists() and dst.read_bytes() == src.read_bytes():
                same.append(rel)
            else:
                kept.append(rel)
            continue
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            if marks:  # 区切りで囲んで作る（次回、書き換えられたかを見分けるため）
                dst.write_bytes((block(body_of(src.read_text(encoding="utf-8")), marks) + "\n").encode("utf-8"))
            else:
                shutil.copy2(src, dst)
            created.append(rel)
            continue
        if dst.read_bytes() == src.read_bytes():
            same.append(rel)
            continue
        if marks:
            try:
                text = dst.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                marks = None  # 読めない文字コードは触らずに横に置く
        if marks:
            kind, out = classify(text, src.read_text(encoding="utf-8"), marks)
            if kind == "same":
                same.append(rel)
                continue
            if kind == "broken":
                broken.append(rel)
            if kind == "append":
                archive(target, rel, stamp)
                dst.write_bytes(out.encode("utf-8"))
                appended.append(rel)
                continue
        staged.append(stage(src, dst).relative_to(target))
    return created, appended, staged, same, broken, kept, stamp


def sandbox(target, box):
    """target のうち init が見るものだけを box に写す。git 管理の記憶は box でも git 管理にする（git mv を再現）。"""
    rels = set()
    for src in TEMPLATES.rglob("*"):
        if src.is_file():
            rel = src.relative_to(TEMPLATES)
            rels.add(rel)
            rels |= {p.relative_to(target) for p in (target / rel).parent.glob(rel.name + ".memops-new*")}
    for rel in rels:
        if (target / rel).is_file():
            (box / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target / rel, box / rel)
    for d in (OLD_MEM, NEW_MEM, NEW_ENT):
        if (target / d).is_dir():
            shutil.copytree(target / d, box / d, dirs_exist_ok=True)
    if (target / ARCHIVE).is_dir():  # 退避先の名前が重ならないかを見るため、フォルダ名だけ写す
        for p in (target / ARCHIVE).iterdir():
            if p.is_dir():
                (box / ARCHIVE / p.name).mkdir(parents=True, exist_ok=True)
    tracked = []
    for d in (OLD_MEM, OLD_ENT):
        r = subprocess.run(["git", "ls-files", "--", d], cwd=target, capture_output=True, text=True)
        if r.returncode == 0:
            tracked += [l for l in r.stdout.splitlines() if l and (box / l).exists()]
    if tracked:
        git = lambda *a: subprocess.run(["git", *a], cwd=box, capture_output=True)  # noqa: E731
        git("init", "-q")
        git("add", "--", *tracked)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry = len(args) != len(sys.argv) - 1
    target = Path(args[0]).resolve() if args else ROOT
    if not target.is_dir():
        print(f"フォルダがない: {target}")
        sys.exit(1)
    work = Path(tempfile.mkdtemp(prefix="memops-dry-")) if dry else target
    try:
        if dry:
            sandbox(target, work)
        report(target, work, dry)
    finally:
        if dry:
            shutil.rmtree(work, ignore_errors=True)


def report(target, work, dry):
    moved = [m for m in [migrate(work)] if m] + migrate_entities(work)
    created, appended, staged, same, broken, kept, stamp = deploy(work)
    if dry:
        print(f"【ドライラン】何も変えていない。実行すると次のようになる: {target}")
    else:
        print(f"memops の雛形を配った: {target}")
    for m in moved:
        print(f"- {m}")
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
    if broken:
        print(f"  うち、memops の区切りが壊れている（片方だけ・2 組以上）{len(broken)} 件。区切りを直してから見比べる")
        for r in broken:
            print(f"    {r.as_posix()}")
    print(f"- 同じ {len(same)} 件")
    if kept:
        print(f"- 使い始めた記憶なので触っていない {len(kept)} 件（消した書き方の例も作り直していない）")
    if dry:
        print("（ドライランなので、上の「作った」「足した」「置いた」「移した」はまだ起きていない。実行するには --dry-run を外す）")


if __name__ == "__main__":
    main()
