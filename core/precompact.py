"""PreCompact フック: 圧縮の直前に、直近の会話と作業状態を session-log に保存する。

標準入力: Claude Code のフック入力 JSON（transcript_path, trigger など）。
手動実行（/handoff）: `run precompact.py --handoff`
  標準入力を読まず、~/.claude/projects/<リポジトリパス>/ の最新の *.jsonl を使う。
出力先: .claude/agent-memory/_memops/session-log/YYYYMMDD-HHMMSS.md（git 管理外）
標準ライブラリのみ使用。失敗しても圧縮は止めない（常に exit 0）。
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import LOG_DIR, MEM, ROOT, hooks_on  # noqa: E402

N_USER = 15        # 保存するユーザー発言の数（直近）
N_ASSIST = 15      # 保存するアシスタント発言の数（直近）
MAX_CHARS = 1500   # 1 発言あたりの上限


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8", timeout=20).stdout.strip()
    except Exception as e:  # noqa: BLE001
        return f"(git 失敗: {e})"


def text_of(content):
    if isinstance(content, str):
        return content
    out = []
    for c in content or []:
        if isinstance(c, dict) and c.get("type") == "text":
            out.append(c.get("text", ""))
    return "\n".join(out)


def read_transcript(path):
    users, assists = [], []
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = e.get("message") or {}
                t = text_of(msg.get("content")).strip()
                if not t or t.startswith("<"):  # system-reminder 等は除く
                    continue
                # isMeta: スキル本文・フックの差し戻し等の注入。ほかのセッションからの連絡だけは残す
                if e.get("isMeta") and not t.startswith("Another Claude session sent a message"):
                    continue
                if e.get("type") == "user":
                    users.append(t)
                elif e.get("type") == "assistant":
                    assists.append(t)
    except OSError:
        pass
    return users[-N_USER:], assists[-N_ASSIST:]


def current_transcript():
    """このリポジトリの Claude Code プロジェクトフォルダーで、最も新しい transcript。"""
    base = Path.home() / ".claude" / "projects"
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(ROOT)).lower()
    dirs = [d for d in base.glob("*") if d.is_dir() and d.name.lower() == slug]
    files = [f for d in dirs for f in d.glob("*.jsonl")]
    return str(max(files, key=lambda f: f.stat().st_mtime)) if files else ""


def clip(s):
    return s if len(s) <= MAX_CHARS else s[:MAX_CHARS] + " …（略）"


def main():
    manual = "--handoff" in sys.argv
    if not (MEM.exists() if manual else hooks_on()):
        return  # memops を使っていない・フックを止めたプロジェクトでは何もしない（/handoff は動く）
    if manual:
        data = {"trigger": "handoff"}
    else:
        try:
            data = json.loads(sys.stdin.read() or "{}")
        except json.JSONDecodeError:
            data = {}
    tp = data.get("transcript_path") or current_transcript()
    users, assists = read_transcript(tp)
    now = datetime.now()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    out = LOG_DIR / f"{now:%Y%m%d-%H%M%S}.md"
    lines = [
        f"# セッションログ {now:%Y-%m-%d %H:%M:%S}（圧縮直前または /handoff での保存, trigger={data.get('trigger')}）",
        "",
        "## 作業状態",
        f"- ブランチ: {git('branch', '--show-current')}",
        "- 未コミット:", "```", git("status", "--short") or "(なし)", "```",
        "- 直近のコミット:", "```", git("log", "--oneline", "-8"), "```",
        "",
        "## 直近のユーザー発言",
    ]
    lines += [f"{i}. {clip(u)}" for i, u in enumerate(users, 1)]
    lines += ["", "## 直近のアシスタント発言"]
    lines += [f"### ({i})\n{clip(a)}\n" for i, a in enumerate(assists, 1)]
    out.write_text("\n".join(lines), encoding="utf-8")
    (LOG_DIR / "LATEST").write_text(out.name, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"saved: {out.relative_to(ROOT).as_posix()} (transcript: {tp or 'なし'})")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"precompact hook error: {e}", file=sys.stderr)
    sys.exit(0)
