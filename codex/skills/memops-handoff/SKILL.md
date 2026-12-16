---
name: memops-handoff
description: セッションを終える前に、作業状態を .claude/agent-memory/_memops/ の now.md（と必要なら handover・事項）へ保存する。「引き継ぎ」「今日はここまで」「handoff」と言われたときに使う。
---

スクリプトの起動: memops は `{{MEMOPS_HOME}}` にある。Windows の PowerShell では `& "{{MEMOPS_HOME}}\core\run.cmd" <script.py> [引数]`、それ以外では `sh "{{MEMOPS_HOME}}/core/run.sh" <script.py> [引数]`。対象のプロジェクトは今のフォルダの git のルート。

手順は `{{MEMOPS_HOME}}/skills/handoff/SKILL.md` を読み、そのとおりに行う。`RUN` は上の起動方法に読み替える。
Codex での違い: 手順 1（precompact.py --handoff）は Claude Code の会話記録を読むものなので**飛ばす**。その代わり、now.md の「現在の作業」に、このセッションで変えたファイルと確かめたことを具体的に書く。
