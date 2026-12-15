"""Stop フック: 最後の返答が英語なら、日本語で書き直させる。

.claude/memops.json の "reply_lang_guard": true のときだけ動く（既定はオフ）。

- stop_hook_active が true のときは通す（繰り返しを防ぐ）。
- 読めない・壊れているなどの失敗では、何もせず通す。
- 最後のユーザーの発言より後のアシスタントの text だけを見る
  （ツールの呼び出し・thinking は除く）。
- コードブロックとインラインのコードを除いてから数える。
- 英字が 40 文字以上で、日本語が英字の 20 % 未満なら block。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memlib import config, hooks_on  # noqa: E402

MIN_LATIN = 40
MIN_RATIO = 0.20
REASON = "ユーザーへの返答は日本語で書く（.claude/memops.json の reply_lang_guard）。直前の返答を日本語で書き直すこと。"

JA_RE = re.compile(r"[぀-ゟ゠-ヿ㐀-䶿一-鿿ｦ-ﾟ]")
LATIN_RE = re.compile(r"[A-Za-z]")
FENCE_RE = re.compile(r"```.*?(```|\Z)", re.S)
INLINE_RE = re.compile(r"`[^`\n]*`")


def is_real_user(entry):
    """ツールの結果ではない、ユーザーの発言か。"""
    if entry.get("type") != "user" or entry.get("isMeta"):  # isMeta はスキル本文などの注入
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return any(isinstance(c, dict) and c.get("type") == "text" for c in content)
    return False


def last_reply_text(path):
    entries = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    start = 0
    for i, e in enumerate(entries):
        if is_real_user(e):
            start = i + 1
    texts = []
    for e in entries[start:]:
        if e.get("type") != "assistant":
            continue
        content = (e.get("message") or {}).get("content")
        if isinstance(content, str):
            texts.append(content)
        elif isinstance(content, list):
            for c in content:
                if isinstance(c, dict) and c.get("type") == "text":
                    texts.append(c.get("text") or "")
    return "\n".join(texts)


def judge(text):
    """block すべきなら True と数を返す。"""
    body = FENCE_RE.sub(" ", text)
    body = INLINE_RE.sub(" ", body)
    latin = len(LATIN_RE.findall(body))
    ja = len(JA_RE.findall(body))
    block = latin >= MIN_LATIN and ja < latin * MIN_RATIO
    return block, latin, ja


def main():
    try:
        if not hooks_on() or not config()["reply_lang_guard"]:
            return
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if data.get("stop_hook_active"):
            return
        path = data.get("transcript_path")
        if not path:
            return
        block, _, _ = judge(last_reply_text(path))
        if block:
            sys.stdout.write(json.dumps({"decision": "block", "reason": REASON}, ensure_ascii=False))
    except Exception:
        return


if __name__ == "__main__":
    main()
