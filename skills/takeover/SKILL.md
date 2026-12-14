---
name: takeover
description: 新しいセッションの開始時に、セカンドブレイン（now.md・最新の handover・最新の session-log・メモリー索引）から前のセッションの文脈を復元する。ユーザーが「引き継いで」「takeover」「前の続き」「再開」と言ったとき、または /handoff の後の新しいセッションで使う。
---

# /takeover（新セッション側：復元）

スクリプトの起動: このスキルのフォルダ（読み込み時に示される Base directory）から見て `../../core/` にある。
Bash では `sh "<Base directory>/../../core/run.sh" <script.py> [引数]`、PowerShell では `& "<Base directory>\..\..\core\run.cmd" <script.py> [引数]`。以下では `RUN <script.py>` と書く。

## 手順
1. 復元用の情報を出す: `RUN session_start.py --takeover`。
2. git の現況を確かめる: `git branch --show-current`・`git status --short`・`git log --oneline -5`。
   - session-log の記録と現況（ブランチ・未コミット）が食い違えば指摘する（別の PC での作業や、保存後の変更の可能性）。
   - session-log が古い・無い場合は now.md と handover を正とする。
3. now.md・handover が参照するファイルのうち、次の一手に要るものだけを Read する。
4. 長く動くプロセス（サーバーなど）を扱うなら、プロセスのメタデータを信じず、実際に要求を送って今のコードで動いているかを確かめる。
5. ユーザーに短く報告する: 現在の作業、次の一手、未決事項。そのうえで次の一手に進んでよいか確かめる。
