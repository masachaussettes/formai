"""/sleep の下ごしらえ: 整理の材料と問題点を一覧にする。最後に --done で印を付ける。

  run memops core/sleep_prep.py          # 材料の一覧
  run memops core/sleep_prep.py --done   # 整理済みの印（session-log/.last_sleep）

材料: 前回の sleep より後の session-log、handover-*.md（status: current のもの）、now.md、
      about 未設定・壊れた関係（build_index の検査）。
"""
import sys

from build_index import check
from memlib import LOG_DIR, MEM, load

MARK = LOG_DIR / ".last_sleep"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    logs = sorted(p for p in LOG_DIR.glob("2*.md")) if LOG_DIR.exists() else []
    if "--done" in sys.argv:
        if logs:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            MARK.write_text(logs[-1].stem, encoding="utf-8")
            print(f"整理済みの印: {logs[-1].stem}")
        return
    try:
        last = MARK.read_text(encoding="utf-8").strip()
    except OSError:
        last = ""
    ents, items = load()
    new = [p for p in logs if p.stem > last]
    print(f"# /sleep の材料（前回: {last or 'なし'}）\n")
    print(f"## 未整理の session-log（{len(new)} 件、{LOG_DIR}）")
    for p in new:
        print(f"- {p.name}")
    hos = [n for n in items.values() if n.name.startswith("handover") and n.status == "current"]
    print(f"\n## 未消化の handover（{len(hos)} 件、中身を事項へ移したら status: history）")
    for n in hos:
        print(f"- {n.rel}: {n.description}")
    print(f"\n## now.md: {MEM / 'now.md'}")
    print(f"\n## 実体（{len(ents)}）: " + "、".join(ents))
    probs = check(ents, items)
    print(f"\n## 関係の問題（{len(probs)} 件）")
    for x in probs:
        print(f"- {x}")


if __name__ == "__main__":
    main()
