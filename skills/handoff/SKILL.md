---
name: handoff
description: 今のセッションを終えて新しいセッションへ切り替える前に、セカンドブレイン（session-log・now.md・handover）へ作業状態を保存する。ユーザーが「引き継ぎ」「handoff」「今日はここまで」「引き継ぎメモを残して」「セッションを切り替える」と言ったときに使う。
---

# /handoff（旧セッション側：保存）

スクリプトの起動: このスキルのフォルダ（読み込み時に示される Base directory）から見て `../../core/` にある。
Bash では `sh "<Base directory>/../../core/run.sh" <script.py> [引数]`、PowerShell では `& "<Base directory>\..\..\core\run.cmd" <script.py> [引数]`。以下では `RUN <script.py>` と書く。

## 手順
1. **session-log を保存する**（会話の抜粋と git の状態。git 管理外）: `RUN precompact.py --handoff`。
   出力の `saved:` のパスと transcript が今のセッションのものかを確かめる。
2. **変化点を洗い出す**: `git status`・`git diff --stat`・`git log --oneline -10`。合意した判断、途中で撤回した判断、保留の論点、次にやることを挙げる。済んだものと未着手を分ける。
3. **now.md を上書きする**（`.claude/agent-memory/_memops/now.md`）。書くのは 3 つだけ:
   - 現在の作業（ブランチ、どこまで済んだか）
   - 次の一手（新しいセッションで最初にやること。要約ではなく、判断に要る文脈そのもの）
   - 捨てた案（理由を一言）
   - 先頭の「更新:」行に日時と「/handoff」を書く。
4. **長く残す判断・踏んだ罠があれば**事項に書く。
   - 先に `MEMORY.md` を読み、関係する事項があればそこに追記する（重複・矛盾を作らない）。
   - 新しい話題だけ新しいファイルにする。frontmatter: `name`・`description`（状態と日付）・`type`・`about`・`status`。
   - feedback / project 型は末尾に **How to apply:** を書く。
   - 前の判断を覆したら、新しい事項に `supersedes`、古い事項は `status: history`（消さない）。
   - 途中経過だけなら now.md だけでよい。handover は毎回作らない（作るなら `handover-YYYYMMDD.md`、既にあれば `## HH:MM 追記`）。
5. **コミットするか確認する**。メモリーの変更だけを stage し（パス指定）、メッセージは `memories: <要約>`。ユーザーの了承を得てから。push もユーザーの了承を得てから。session-log はコミットしない。
6. ユーザーに、新しいセッションで `/takeover` を実行するよう伝える。未コミットの変更があれば併記する。

## 注意
- 記憶は Write・Edit でプロジェクトのフォルダから書く。シェルで `cd .claude/...` と `.claude/` の中へ移らない（移った後は、保護の例外の `.claude/agent-memory/` でも書き込みが拒否される）。シェルでの書き込み（`cat >` など）もしない。
- session-log は会話の抜粋を含むため外に出さない。
- 別の PC へ移るときは session-log は運ばれない。now.md と handover を push しておく。
