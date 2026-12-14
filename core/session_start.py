"""SessionStart フック（startup / compact / resume / clear）: 文脈の復元に必要な情報を標準出力へ出す。

startup: facts.md・now.md・索引だけ（軽量）。
clear: 見出しと facts.md だけ（/clear の意図どおり、会話の文脈は戻さない）。
       clear のときは既定で JSON（hookSpecificOutput.additionalContext）で返す
       （素の標準出力が /clear の後に文脈へ入らなかったため）。
       memops.json の clear_output を "text" にすると素の標準出力になる（検証用）。
compact / resume / --takeover: 加えて最新の handover と session-log。
未整理の session-log が設定値（既定 3）件以上なら /sleep を促す。

手動実行（/takeover、または Codex のセッション開始時）: `run session_start.py --takeover`
標準出力の内容は Claude の文脈に追加される。標準ライブラリのみ使用。
"""
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import LOG_DIR, MEM, config  # noqa: E402


def read(p, limit=6000):
    try:
        t = p.read_text(encoding="utf-8")
    except OSError:
        return None
    return t if len(t) <= limit else t[:limit] + "\n…（略。全文はファイル参照）"


def unslept():
    """最後の /sleep より後の session-log の数。"""
    try:
        last = (LOG_DIR / ".last_sleep").read_text(encoding="utf-8").strip()
    except OSError:
        last = ""
    return sum(1 for p in LOG_DIR.glob("2*.md") if p.stem > last) if LOG_DIR.exists() else 0


def main():
    takeover = "--takeover" in sys.argv
    source = "takeover" if takeover else ""
    if not takeover:
        try:
            source = json.loads(sys.stdin.read() or "{}").get("source", "")
        except (ValueError, OSError):
            source = ""
    if not MEM.exists():
        return  # memops を使っていないプロジェクトでは何も出さない
    try:  # 動いたかをあとから確かめるための記録。失敗しても復元は続ける
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / ".session_start.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {source or '?'}\n")
    except OSError:
        pass
    parts = ["# 文脈の復元（memops SessionStart / takeover）"]
    facts = read(MEM / "facts.md", limit=8000)
    if facts:
        parts += ["## 既知の事実（.claude/memories/facts.md、必ず守る）", facts, ""]
    if source == "clear":
        parts += ["/clear の直後です。会話の文脈は引き継がず、既知の事実だけを踏まえること。"]
        sys.stdout.reconfigure(encoding="utf-8")
        if config()["clear_output"] == "text":
            print("\n".join(parts))
            return
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                 "additionalContext": "\n".join(parts)}},
                         ensure_ascii=False))
        return
    n = unslept()
    if n >= int(config()["sleep_suggest_after_logs"]):
        parts += [f"※ 未整理の session-log が {n} 件ある。区切りでユーザーに /sleep を勧めること。", ""]
    now = read(MEM / "now.md")
    if source == "startup":
        parts += ["新しいセッションの開始です。以下のメモリーを踏まえること。", ""]
        if now:
            parts += ["## 作業中のメモ（.claude/memories/now.md）", now, ""]
    else:
        head = "新しいセッションへの切り替え（/takeover）です。" if takeover else "圧縮または再開の直後です。"
        parts += [head + "以下を踏まえて作業を続けること。"
                  "詳しい経緯が必要なら session-log と handover を Read すること。", ""]
        if now:
            parts += ["## 作業中のメモ（.claude/memories/now.md）", now, ""]
        hos = sorted(MEM.glob("handover-*.md"))
        if hos:
            parts += [f"## 最新の引き継ぎ（{hos[-1].name}）", read(hos[-1]) or "", ""]
        latest = LOG_DIR / "LATEST"
        if latest.exists():
            name = latest.read_text(encoding="utf-8").strip()
            log = read(LOG_DIR / name, limit=8000)
            if log:
                parts += [f"## 直前のセッションログ（session-log/{name}）", log, ""]
    idx = read(MEM / "MEMORY.md", limit=12000)
    if idx:
        parts += ["## メモリー索引（.claude/memories/MEMORY.md）", idx]
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(parts))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"session_start hook error: {e}", file=sys.stderr)
    sys.exit(0)
