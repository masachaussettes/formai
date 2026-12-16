---
name: memops-init
description: memops の雛形（AGENTS.md・CLAUDE.md・CONSTRAINTS.md・.claude/agent-memory/_memops/・.claude/memops.json・tasks/）を今のプロジェクトに配る。ユーザーが「memops を入れて」「memops init」「セカンドブレインを使えるようにして」と言ったときに使う。既存のファイルは上書きしない（退避して末尾に足すか、横に .memops-new を置く）。
---

# /memops-init

スクリプトの起動: このスキルのフォルダ（読み込み時に示される Base directory）から見て `../../core/` にある。
Bash では `sh "<Base directory>/../../core/run.sh" <script.py> [引数]`、PowerShell では `& "<Base directory>\..\..\core\run.cmd" <script.py> [引数]`。以下では `RUN <script.py>` と書く。

## 手順
0. 前提を確かめる: `python --version`（または `python3` / `py -3`）が 3.7 以上か、`git --version` が通るか。
   - Python が無い・古い: フックが何もせずに終わり、記憶が復元されない。https://www.python.org/ から 3.7 以上を入れ、Claude Code を再起動するよう伝えて止める。
   - git が無い: 動作は続くが、session-log に git の状態が残らず、ルートの判定が今のフォルダ頼みになる。https://git-scm.com/ から入れるよう勧める（入れるかはユーザーが決める）。
1. プロジェクトのルートを確かめる（`git rev-parse --show-toplevel`）。git でなければユーザーに確かめる。
2. 既存の `.claude/settings.json` に PreCompact・SessionStart・UserPromptSubmit・Stop のフックで別のメモリーの仕組みが登録されていないか見る。あれば、二重に動くことをユーザーに伝え、どうするか聞く（勝手に外さない）: 自前の登録を外す／自前を残してスキルだけ使う（`.claude/memops.json` に `"hooks": false`）／このプロジェクトでは memops を使わない（init を中止）。`.claude/settings.local.json` と `~/.claude/settings.json` も見る。
3. まず `RUN init_project.py --dry-run` を実行する（何も変えずに、実行したら何が起きるかだけを出す）。
   - 結果をユーザーに見せ、とくに「末尾に足す」「.memops-new を置く」「移す」ファイルを挙げて、実行してよいかを聞く。了承を得るまで次へ進まない。
   - ユーザーが中止を選んだら、そこで止める（何も変わっていない）。
   - 了承を得たら `RUN init_project.py` を実行する。
4. 出力を見てユーザーに伝える:
   - 「記憶を .claude/memories/ から .claude/agent-memory/_memops/ へ移した」: 0.3 以前の場所から移した（`.claude/` は保護された場所で AI が書けないため）。コミットはしていないので、コミットするかを聞く。「実体を .claude/agent-memory/_memops/entities/ から .claude/agent-memory/_memops-entities/ へ移した」: 0.4.0 の場所から移した（サブフォルダは保護の例外にならず、/sleep が実体を書けないため）。「MEMORY.md の古い場所の説明を書き換えた」も同じく直したもの。どちらもコミットはしていない。「両方がある」「移していない」と出たら、その文のとおりユーザーに伝え、勝手に移さない。
   - 「末尾に memops の部分を足した」ファイル: 元の内容は先頭に残り、末尾の `<!-- memops:start -->` 〜 `<!-- memops:end -->`（`.gitignore` は `# memops:start` 〜 `# memops:end`）に memops の部分が入った。元のファイルは `.arcv/<日時>/` に退避した（git 管理外）。足した部分が既存のルールと食い違っていないか確かめ、食い違いがあればユーザーに聞く。区切りの中の `{{...}}` の欄は埋めてよい（次回の実行でも区切りの中は書き換えず、雛形と違えば .memops-new を横に置く）。
   - 「使い始めた記憶なので触っていない」: facts.md・now.md・MEMORY.md と書き方の例。そのままでよい。
   - 「.memops-new を横に置いた」ファイル（JSON・HTML・タスクの雛形）: 既存のファイルと見比べた差分の要点を示し、取り込むかを聞く。取り込み終えたら .memops-new は消す。前回の .memops-new が残っていて中身が違えば `.memops-new-2` などの別名で置かれる。「区切りが壊れている」と出たファイルは、区切り（開始と終了が 1 組）を直してから見比べる。UTF-8 で読めないファイルも、追記せずに .memops-new を置く。
5. AGENTS.md の `{{...}}` の欄を、ユーザーに聞きながら埋める（推測で埋めない）。
6. 最後に伝える:
   - 英語の返答を差し戻す Stop フックは既定でオフ。使うなら `.claude/memops.json` の `"reply_lang_guard": true`。
   - `.claude/agent-memory/_memops/session-log/` は git 管理外（.gitignore 済み）。
   - タスクは、リモート（GitHub など）があれば Issue / PR と組にして進める（AGENTS.md §5.1）。リモートを使わせたくないときは `.claude/memops.json` の `"task_remote": "local"`（フックが `git push`・`gh` などを止める）。
   - コミットするかはユーザーが決める。
