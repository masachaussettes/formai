"""PreToolUse フック: "task_remote": "local" のとき、リモートに触る操作を止める。

.claude/memops.json の "task_remote" が "local" のときだけ動く（既定は "auto" で、何もしない）。

- Bash / PowerShell のコマンドのうち、git の push・fetch・pull・ls-remote・clone・remote update・
  submodule update と、gh の実行を止める。
- 名前に github を含む MCP ツールも止める。
- 読めない・壊れているなどの失敗では、何もせず通す（作業を止めないため）。
  機械的な止めは補助で、規則（AGENTS.md §5）が本体。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import config  # noqa: E402

REASON = ("このプロジェクトは .claude/memops.json で \"task_remote\": \"local\"（リモートを使わない）に"
          "なっている。リモートに触らず、tasks/ を正本にしてローカルで進めること。"
          "リモートを使うには、ユーザーの指示で \"auto\" に戻す。")
GIT_REMOTE = {"push", "fetch", "pull", "ls-remote", "clone"}
GIT_SUB = {"remote": {"update", "prune"}, "submodule": {"update", "sync"}}
GIT_OPT_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
PREFIX = {"sudo", "env", "command", "time", "nohup", "exec"}
SPLIT = re.compile(r"&&|\|\||[;|&\n(){}]")
TOKEN = re.compile(r"""'[^']*'|"[^"]*"|\S+""")


def words(segment):
    return [t.strip("'\"") for t in TOKEN.findall(segment)]


def prog(tok):
    name = re.split(r"[\\/]", tok)[-1].lower()
    return name[:-4] if name.endswith(".exe") else name


def touches_remote(command):
    for seg in SPLIT.split(command):
        ws = words(seg)
        i = 0
        while i < len(ws) and (ws[i] in PREFIX or re.match(r"^\w+=", ws[i])):
            i += 1  # 先頭の VAR=x・sudo・env などは飛ばす
        if i >= len(ws):
            continue
        p = prog(ws[i])
        if p == "gh":
            return True
        if p == "git":
            rest = ws[i + 1:]
            k = 0
            while k < len(rest) and rest[k].startswith("-"):
                k += 2 if rest[k] in GIT_OPT_ARG else 1
            sub = rest[k] if k < len(rest) else ""
            if sub in GIT_REMOTE:
                return True
            if sub in GIT_SUB and k + 1 < len(rest) and rest[k + 1] in GIT_SUB[sub]:
                return True
    return False


def blocked(data):
    tool = str(data.get("tool_name") or "")
    if tool.startswith("mcp__") and "github" in tool.lower():
        return True
    if tool in ("Bash", "PowerShell"):
        return touches_remote(str((data.get("tool_input") or {}).get("command") or ""))
    return False


def main():
    try:
        if str(config().get("task_remote", "auto")).lower() != "local":
            return
        data = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        if not blocked(data):
            return
    except Exception:  # noqa: BLE001  失敗では止めない
        return
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": REASON,
    }}, ensure_ascii=False))


if __name__ == "__main__":
    main()
