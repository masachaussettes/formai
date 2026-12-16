---
name: sleep
description: セカンドブレインの整理（睡眠による記憶の固定に相当）。溜まった session-log・handover・now.md から事実・判断・棄却・叱責を抜き出してメモリーの事項と実体のグラフへ移し、矛盾を解消し、facts.md と索引を作り直す。ユーザーが「sleep」「整理」「メモリーを整理」と言ったとき、または SessionStart で /sleep を勧められたときに使う。
---

# /sleep（メモリーの整理）

記録（session-log・handover）は溜まるだけでは思い出せない。区切りごとに、それを**実体につながった事項**へ移し、古い判断を**履歴**へ下げる。

スクリプトの起動: このスキルのフォルダ（読み込み時に示される Base directory）から見て `../../core/` にある。
Bash では `sh "<Base directory>/../../core/run.sh" <script.py> [引数]`、PowerShell では `& "<Base directory>\..\..\core\run.cmd" <script.py> [引数]`。以下では `RUN <script.py>` と書く。

## 構造（core/memlib.py の冒頭に定義）
- 実体 `.claude/agent-memory/_memops-entities/*.md`: プロジェクトの主要な「もの」。`aliases` が想起フックの手がかり語
- 事項 `.claude/agent-memory/_memops/*.md`: 1 ファイル 1 事項。frontmatter に `about`（実体）・`depends_on`・`supersedes`・`status`（current / history / rejected）
- `facts.md`: 知らないと実害が出る事実の短い一覧。起動のたびに読み込まれる（30 行程度）
- `MEMORY.md` の AUTO-INDEX 部分は build_index.py が生成する

## 手順
1. **材料を出す**: `RUN sleep_prep.py`
2. **読む**: 未整理の session-log、未消化の handover、now.md を Read する（長いものは要点を拾う）。
3. **抜き出す**: 4 種に分ける。
   - 事実（確定した事項）
   - 判断（ユーザーが決めたこと。日付と決めた人）
   - 棄却（捨てた案と理由）
   - 叱責・指摘（→ feedback 型の事項。「経緯 / Why / How to apply」。必要なら facts.md）
4. **事項へ移す**:
   - 既存の事項があれば更新する。なければ新しい事項を作る（1 ファイル 1 事項）。
   - 必ず `about` を付ける。合う実体がなければ `.claude/agent-memory/_memops-entities/` に作る（aliases は実際にユーザーが使う語）。
   - 前の判断を置き換えるなら、新しい事項に `supersedes: [旧 name]`、旧事項は `status: history`（**消さない**）。
   - 1 つの事項に経緯が積み重なっていたら、現行の判断を先頭に残し、経緯は別の history 事項へ分ける。
5. **facts.md を見直す**: 新しく「知らないと実害が出る」事実があれば足す。置き換わった事実は直す。
6. **handover を消化する**: 中身を事項へ移し終えた handover は `status: history`（ファイルは残す）。
7. **索引を作り直す**: `RUN build_index.py`。「問題」が 0 件になるまで直す。
8. **差分を見せる**: `git diff --stat .claude/agent-memory/_memops` と、足した・置き換えた・履歴にしたものの短い一覧。facts.md の変更は必ず全文を示す。
9. **印を付ける**: ユーザーが了承したら `RUN sleep_prep.py --done`。コミット・push はユーザーの了承を得てから。

## 注意
- 記憶は Write・Edit でプロジェクトのフォルダから書く。シェルで `cd .claude/...` と `.claude/` の中へ移らない（移った後は、保護の例外の `.claude/agent-memory/` でも書き込みが拒否される）。シェルでの書き込み（`cat >` など）もしない。
- 推測で事実を作らない。根拠がないことは書かない。推測は「推測」と書く。
- session-log の中身（会話の抜粋）をそのまま事項に貼らない。要点だけを書く。
- 判断の優先順位（AGENTS.md §2）に反する「判断」を事項にしない。
