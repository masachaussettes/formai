---
name: memops-review
description: Claude が書いた依頼（tasks/codex-request-*.md）を読み、独立したレビュー・解析を決まった形で返す。「レビューして」「codex-request を見て」と言われたときに使う。
---

スクリプトの起動: memops は `{{MEMOPS_HOME}}` にある。Windows の PowerShell では `& "{{MEMOPS_HOME}}\core\run.cmd" <script.py> [引数]`、それ以外では `sh "{{MEMOPS_HOME}}/core/run.sh" <script.py> [引数]`。対象のプロジェクトは今のフォルダの git のルート。

## 手順
1. 指定された（または最新の）`tasks/codex-request-*.md` を読む。末尾の「参考: こちらの仮説」は**最後に**読む。先に自分で確かめて意見を作る。
2. 見てほしいファイル・コミットを読み、必要なら自分でスクリプトを書いて確かめる。プロジェクトのファイルは変えない。自分のスクリプトと出力は依頼に書かれた場所（無ければ AGENTS.md §7 の場所）に置く。
3. 依頼の「前回の指摘への対応表」を見て、対応が正しいかも確かめる。
4. 返す形（`{{MEMOPS_HOME}}/skills/codex-request/SKILL.md` の B）:
   - 結論
   - 指摘の表（番号・重さ・場所・内容）
   - 問いの番号ごとの答え
   - 次の手順（順番付き）
   - 確かめたこと / していないこと
5. 発注者の仕様とユーザーの判断（AGENTS.md §2）に反する提案はしない。食い違いに気づいたら、その旨を書く。
6. 日本語で書く。推測は「推測」と書く。
