"""SessionStart フック（startup / compact / resume / clear）: 文脈の復元に必要な情報を標準出力へ出す。

startup: facts.md・now.md・索引だけ（軽量）。
clear: 見出しと facts.md だけ（/clear の意図どおり、会話の文脈は戻さない）。
compact / resume / --takeover: 加えて最新の handover と session-log。
未整理の session-log が設定値（既定 3）件以上なら /sleep を促す。

手動実行（/takeover、または Codex のセッション開始時）: `run session_start.py --takeover`
標準出力の内容は Claude の文脈に追加される。標準ライブラリのみ使用。
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import CONFIG_PATH, ENT, LOG_DIR, MEM, ROOT, config, hooks_on  # noqa: E402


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


HOOK_EVENTS = ("SessionStart", "PreCompact", "UserPromptSubmit", "Stop")
MEMORY_LIKE = re.compile(r"\.claude[/\\]+memories|memor|recall|handoff|takeover|second.?brain", re.I)


def stopped_note():
    """memops.json が無く、git の履歴にはある（一度コミットされて消された）ときの知らせ。"""
    if CONFIG_PATH.exists():
        return ""
    try:
        r = subprocess.run(["git", "log", "--all", "-1", "--format=%h", "--", ".claude/memops.json"],
                           cwd=ROOT, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    if r.returncode != 0 or not r.stdout.strip():
        return ""
    return ("memops: .claude/memops.json が無いため、memops のフック（記憶の復元・想起・保存）が止まっている"
            "（git の履歴には以前あった）。ユーザーに伝えること。戻すには /memops-init を実行する"
            "（既存のファイルは上書きしない）。memops をやめたのなら、このプロジェクトで"
            " `claude plugin disable memops@memops --scope local` を実行すればこの知らせも止まる。")


def old_place_note():
    """memops.json はあるが、記憶が 0.3 以前の .claude/memories/ のままのときの知らせ。"""
    if CONFIG_PATH.exists() and not MEM.exists() and (ROOT / ".claude" / "memories").is_dir():
        return ("memops: 記憶が古い場所（.claude/memories/）にあるため、memops のフックが止まっている。"
                "ユーザーに伝えること。/memops-init を実行すると .claude/agent-memory/_memops/ へ移す"
                "（.claude/ の保護で AI が記憶を書けないのを避けるため。既存のファイルは上書きしない）。")
    return ""


def old_entities_note():
    """実体が 0.4 の _memops/entities/ のままのときの知らせ（サブフォルダは .claude/ の保護で書けない）。"""
    if (MEM / "entities").is_dir() and not ENT.exists():
        return ("※ 実体が古い場所（.claude/agent-memory/_memops/entities/）にあり、/sleep で実体を書けない。"
                "ユーザーに伝えること。/memops-init を実行すると .claude/agent-memory/_memops-entities/ へ移す。")
    return ""


def other_memory_hooks():
    """設定ファイルのフックのうち、memops 以外で記憶らしいもの（推測）。"""
    files = [ROOT / ".claude" / "settings.json", ROOT / ".claude" / "settings.local.json",
             Path.home() / ".claude" / "settings.json"]
    found = []
    for f in files:
        try:
            hooks = json.loads(f.read_text(encoding="utf-8")).get("hooks") or {}
        except (OSError, ValueError, AttributeError):
            continue
        for ev in HOOK_EVENTS:
            for group in hooks.get(ev) or []:
                for h in (group or {}).get("hooks") or []:
                    cmd = str((h or {}).get("command") or "")
                    if cmd and "memops" not in cmd.lower() and MEMORY_LIKE.search(cmd):
                        found.append(f"{ev}: {cmd}（{f.name}）")
    return found


def main():
    takeover = "--takeover" in sys.argv
    source = "takeover" if takeover else ""
    if not takeover:
        try:
            source = json.loads(sys.stdin.read() or "{}").get("source", "")
        except (ValueError, OSError):
            source = ""
    if not takeover and not hooks_on():
        note = stopped_note() or old_place_note()  # 止まっている・古い場所のままなら知らせる
        if note:
            sys.stdout.reconfigure(encoding="utf-8")
            print(note)
        return  # memops を使っていない・フックを止めたプロジェクトでは何も出さない
    if not MEM.exists():
        return
    try:  # 動いたかをあとから確かめるための記録。失敗しても復元は続ける
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_DIR / ".session_start.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {source or '?'}\n")
    except OSError:
        pass
    parts = ["# 文脈の復元（memops SessionStart / takeover）"]
    facts = read(MEM / "facts.md", limit=8000)
    if facts:
        parts += ["## 既知の事実（.claude/agent-memory/_memops/facts.md、必ず守る）", facts, ""]
    if source == "clear":
        parts += ["/clear の直後です。会話の文脈は引き継がず、既知の事実だけを踏まえること。"]
        sys.stdout.reconfigure(encoding="utf-8")
        print("\n".join(parts))
        return
    if source in ("startup", "resume") and old_entities_note():
        parts += [old_entities_note(), ""]
    n = unslept()
    if n >= int(config()["sleep_suggest_after_logs"]):
        parts += [f"※ 未整理の session-log が {n} 件ある。区切りでユーザーに /sleep を勧めること。", ""]
    now = read(MEM / "now.md")
    if source == "startup":
        parts += ["新しいセッションの開始です。以下のメモリーを踏まえること。", ""]
        if now:
            parts += ["## 作業中のメモ（.claude/agent-memory/_memops/now.md）", now, ""]
    else:
        head = "新しいセッションへの切り替え（/takeover）です。" if takeover else "圧縮または再開の直後です。"
        parts += [head + "以下を踏まえて作業を続けること。"
                  "詳しい経緯が必要なら session-log と handover を Read すること。", ""]
        if now:
            parts += ["## 作業中のメモ（.claude/agent-memory/_memops/now.md）", now, ""]
        hos = sorted(MEM.glob("handover-*.md"))
        if hos:
            parts += [f"## 最新の引き継ぎ（{hos[-1].name}）", read(hos[-1]) or "", ""]
        latest = LOG_DIR / "LATEST"
        if latest.exists():
            name = latest.read_text(encoding="utf-8").strip()
            log = read(LOG_DIR / name, limit=8000)
            if log:
                parts += [f"## 直前のセッションログ（session-log/{name}）", log, ""]
    if source in ("startup", "resume") and config().get("dup_hook_warning", True) is not False:
        dups = other_memory_hooks()
        if dups:
            parts += ["## 注意: ほかの記憶のフックと二重に動いているかもしれない（推測）",
                      "設定ファイルに、memops 以外の記憶らしいフックがある。記憶が二重に差し込まれていないか"
                      "ユーザーに伝えて確かめること。二重なら、どちらかを止める（memops を止めるなら"
                      " .claude/memops.json の \"hooks\": false。誤検出なら \"dup_hook_warning\": false）。",
                      *[f"- {d}" for d in dups], ""]
    idx = read(MEM / "MEMORY.md", limit=12000)
    if idx:
        parts += ["## メモリー索引（.claude/agent-memory/_memops/MEMORY.md）", idx]
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(parts))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"session_start hook error: {e}", file=sys.stderr)
    sys.exit(0)
