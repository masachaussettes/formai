---
name: memops-task-ops
description: Claude と共用するタスクを tasks/tNN-名前/ と再帰的な sNN-名前/ で分解・仕様化し、関門 D/A/E/R で状態と結果を記録する。タスク作成・分解・spec・結果の記録を頼まれたときに使う。
---

スクリプトの起動: memops は `{{MEMOPS_HOME}}` にある。Windows の PowerShell では `& "{{MEMOPS_HOME}}\core\run.cmd" <script.py> [引数]`、それ以外では `sh "{{MEMOPS_HOME}}/core/run.sh" <script.py> [引数]`。対象のプロジェクトは今のフォルダの git のルート。

手順は `{{MEMOPS_HOME}}/skills/task-ops/SKILL.md` を読み、そのとおりに行う。spec-approved（A）はユーザーの明示の回答があるときだけ付ける。Codex にはフックが無いので、`git push`・`fetch`・`pull`・`gh` の前に `.claude/memops.json` の `task_remote` を必ず確かめ、`"local"` なら実行しない。
