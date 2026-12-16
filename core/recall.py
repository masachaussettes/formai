"""UserPromptSubmit フック: プロンプトに出た実体の語から、関連するメモリーを文脈へ差し込む（連想想起）。

1. _memops-entities/*.md の name と aliases をプロンプトと照らす（2 文字以上は部分一致、1 文字は英字の単独語のみ）
2. その実体を about に持つ現行（status: current）の事項を集める
3. それらに 1 歩でつながる事項（depends_on・[[ ]]・逆向き）を足す
4. 同じセッションで差し込み済みの事項は省く（session-log/.recall-<session>.json、git 管理外）

出力は description だけ（本文は必要なら Read させる）。標準ライブラリのみ。失敗しても止めない。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import LOG_DIR, MEM, config, hooks_on, load, neighbors  # noqa: E402


def hit(alias, prompt):
    if len(alias) == 1:
        return re.search(rf"(?<![A-Za-z]){re.escape(alias)}(?![A-Za-z])", prompt) is not None
    return alias.lower() in prompt.lower()


def main():
    data = json.loads(sys.stdin.read() or "{}")
    prompt = data.get("prompt", "")
    sid = data.get("session_id", "nosession")
    if not prompt.strip() or not hooks_on():
        return
    ents, items = load()
    hits = [e for e in ents.values() if any(hit(a, prompt) for a in [e.name, *e.aliases] if a)]
    if not hits:
        return
    direct = [n for n in items.values()
              if n.status == "current" and set(n.about) & {e.name for e in hits}]
    pick = {n.name for n in direct}
    for n in direct:
        pick |= {x for x in neighbors(n.name, ents, items) if items[x].status == "current"}

    state = LOG_DIR / f".recall-{sid}.json"
    seen = set()
    try:
        seen = set(json.loads(state.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    new = [items[x] for x in sorted(pick) if x not in seen][:int(config()["recall_max_items"])]
    if not new:
        return
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps(sorted(seen | {n.name for n in new}), ensure_ascii=False),
                         encoding="utf-8")
    except OSError:
        pass
    lines = ["# 関連するメモリー（想起フック）",
             "話題の実体: " + "、".join(e.name for e in hits)
             + "。判断の前に、関係するものは本文を Read すること。"]
    lines += [f"- {n.name}（.claude/agent-memory/_memops/{n.rel}）: {n.description}" for n in new]
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        print(f"recall hook error: {e}", file=sys.stderr)
    sys.exit(0)
