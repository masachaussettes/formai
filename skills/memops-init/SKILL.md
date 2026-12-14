---
name: memops-init
description: memops の雛形（AGENTS.md・CLAUDE.md・CONSTRAINTS.md・.claude/memories/・.claude/memops.json・tasks/）を今のプロジェクトに配る。ユーザーが「memops を入れて」「memops init」「セカンドブレインを使えるようにして」と言ったときに使う。既存のファイルは上書きしない。
---

# /memops-init

スクリプトの起動: このスキルのフォルダ（読み込み時に示される Base directory）から見て `../../core/` にある。
Bash では `sh "<Base directory>/../../core/run.sh" <script.py> [引数]`、PowerShell では `& "<Base directory>\..\..\core\run.cmd" <script.py> [引数]`。以下では `RUN <script.py>` と書く。

## 手順
0. 前提を確かめる: `python --version`（または `python3` / `py -3`）が 3.7 以上か、`git --version` が通るか。
   - Python が無い・古い: フックが何もせずに終わり、記憶が復元されない。https://www.python.org/ から 3.7 以上を入れ、Claude Code を再起動するよう伝えて止める。
   - git が無い: 動作は続くが、session-log に git の状態が残らず、ルートの判定が今のフォルダ頼みになる。https://git-scm.com/ から入れるよう勧める（入れるかはユーザーが決める）。
1. プロジェクトのルートを確かめる（`git rev-parse --show-toplevel`）。git でなければユーザーに確かめる。
2. 既存の `.claude/settings.json` に PreCompact・SessionStart・UserPromptSubmit・Stop のフックで別のメモリーの仕組みが登録されていないか見る。あれば、二重に動くことをユーザーに伝え、外すかどうかを聞く（勝手に外さない）。
3. `RUN init_project.py` を実行する。
4. 出力の「.memops-new」のファイルがあれば、既存のファイルと見比べた差分の要点をユーザーに示し、取り込むかを聞く。
5. AGENTS.md の `{{...}}` の欄を、ユーザーに聞きながら埋める（推測で埋めない）。
6. 最後に伝える:
   - 英語の返答を差し戻す Stop フックは既定でオフ。使うなら `.claude/memops.json` の `"reply_lang_guard": true`。
   - `.claude/memories/session-log/` は git 管理外（.gitignore 済み）。
   - コミットするかはユーザーが決める。
