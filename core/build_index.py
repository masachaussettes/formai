"""MEMORY.md の自動索引を作り直し、関係の不整合を報告する。

  run memops core/build_index.py          # 索引を書き換え＋検査
  run memops core/build_index.py --check  # 検査だけ（書き換えない）

MEMORY.md の <!-- AUTO-INDEX START --> 〜 END の間だけを書き換える（外側は手書きのまま）。
"""
import sys
from collections import defaultdict

from memlib import MEM, load

START, END = "<!-- AUTO-INDEX START -->", "<!-- AUTO-INDEX END -->"


def line(n):
    return f"- [{n.name}]({n.rel}) — {n.description}"


def build(ents, items):
    cur = [n for n in items.values() if n.status == "current"]
    old = [n for n in items.values() if n.status != "current"]
    by_ent = defaultdict(list)
    loose = []
    for n in cur:
        for e in n.about:
            by_ent[e].append(n)
        if not n.about:
            loose.append(n)
    out = [START, "<!-- この間は memops の build_index.py が生成する。手で書き換えない -->", "",
           "## 実体ごとの現行の事項", ""]
    for eid, e in ents.items():
        ns = by_ent.get(eid, [])
        out.append(f"### [{eid}]({e.rel}) — {e.description}")
        out += [line(n) for n in ns if n.about[0] == eid]   # 説明は最初の実体にだけ
        also = [n.name for n in ns if n.about[0] != eid]
        if also:
            out.append("- 関連: " + "、".join(also))
        if not ns:
            out.append("- （なし）")
        out.append("")
    if loose:
        out += ["## 実体に未分類の現行の事項（/sleep で about を付ける）", ""]
        out += [line(n) for n in loose] + [""]
    if old:
        out += ["## 履歴・棄却（今の判断には使わない）", ""]
        for n in old:
            by = [m.name for m in items.values() if n.name in m.supersedes]
            out.append(f"- [{n.name}]({n.rel}) — {n.status}" + (f"（← {', '.join(by)}）" if by else ""))
        out.append("")
    out.append(END)
    return "\n".join(out)


def check(ents, items):
    probs = []
    for n in items.values():
        for e in n.about:
            if e not in ents:
                probs.append(f"{n.rel}: about の実体 '{e}' が _memops-entities/ にない")
        for k in ("depends_on", "supersedes"):
            for x in getattr(n, k):
                if x not in items:
                    probs.append(f"{n.rel}: {k} の '{x}' が見つからない")
        if n.status == "current" and not n.about:
            probs.append(f"{n.rel}: about が未設定")
    # 同じ実体に current の事項が supersedes で連鎖していれば矛盾の疑い
    for n in items.values():
        for old in n.supersedes:
            if old in items and items[old].status == "current":
                probs.append(f"{n.rel}: 置き換えた '{old}' がまだ current")
    return probs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ents, items = load()
    probs = check(ents, items)
    if "--check" not in sys.argv:
        p = MEM / "MEMORY.md"
        t = p.read_text(encoding="utf-8")
        block = build(ents, items)
        if START in t and END in t:
            t = t[:t.index(START)] + block + t[t.index(END) + len(END):]
        else:
            t = t.rstrip() + "\n\n" + block + "\n"
        p.write_text(t, encoding="utf-8")
        print(f"MEMORY.md を更新: 実体 {len(ents)}、事項 {len(items)}")
    print(f"問題 {len(probs)} 件")
    for x in probs:
        print("  -", x)


if __name__ == "__main__":
    main()
