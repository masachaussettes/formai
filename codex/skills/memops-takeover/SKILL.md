---
name: memops-takeover
description: セッションの開始時に、プロジェクトの .claude/agent-memory/_memops/（facts.md・now.md・最新の handover・索引）から前の文脈を復元する。新しいセッションの最初、または「引き継いで」「前の続き」「再開」と言われたときに使う。
---

スクリプトの起動: memops は `{{MEMOPS_HOME}}` にある。Windows の PowerShell では `& "{{MEMOPS_HOME}}\core\run.cmd" <script.py> [引数]`、それ以外では `sh "{{MEMOPS_HOME}}/core/run.sh" <script.py> [引数]`。対象のプロジェクトは今のフォルダの git のルート。

手順は `{{MEMOPS_HOME}}/skills/takeover/SKILL.md` を読み、そのとおりに行う。`RUN` は上の起動方法に読み替える。
Codex での違い: 自動のフックが無いので、新しいセッションでは毎回これを最初に実行する。
