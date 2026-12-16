"""memops の Codex 用スキルを入れる。

  python codex/install.py            # ユーザー全体: ~/.agents/skills/
  python codex/install.py <repo>     # そのリポジトリだけ: <repo>/.agents/skills/

memops-* のフォルダだけを上書きする（ほかのスキルには触れない）。
SKILL.md の {{MEMOPS_HOME}} を、この memops の絶対パスに置き換える。
memops を別の場所へ動かしたら、もう一度実行する。
"""
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
SRC = HOME / "codex" / "skills"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.home()
    dst_root = base / ".agents" / "skills"
    for d in sorted(SRC.iterdir()):
        if not d.is_dir():
            continue
        dst = dst_root / d.name
        dst.mkdir(parents=True, exist_ok=True)
        text = (d / "SKILL.md").read_text(encoding="utf-8").replace("{{MEMOPS_HOME}}", HOME.as_posix())
        (dst / "SKILL.md").write_text(text, encoding="utf-8")
        print(f"入れた: {dst}")
    print("プロジェクトには AGENTS.md が要る（Claude Code の /memops-init、または"
          f" `python {HOME.as_posix()}/core/init_project.py <プロジェクト>`。"
          "先に --dry-run を付けると、何も変えずに結果だけを見られる）。")


if __name__ == "__main__":
    main()
