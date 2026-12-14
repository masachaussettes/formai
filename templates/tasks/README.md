# tasks/

- タスク: `tNN-名前/`、サブタスク: その中の `sNN-名前/`。同じ構成を必要な深さまで再帰的に繰り返す。
- 各階層: `index.html`（状態の正本）・`spec.md`・`result.md`。
- 新しいタスクは `_template/` を写して作る（`/task-ops` が手順を持つ）。
- 関門 D/A/E/R の意味と、誰が付けてよいかは AGENTS.md §5。
- リモート（GitHub など）があるときは Issue / PR が正本で、ここは関門ごとの控え（AGENTS.md §5、`.claude/memops.json` の `task_remote`）。
- 決定の記録: `decisions.md`（追記のみ）。
