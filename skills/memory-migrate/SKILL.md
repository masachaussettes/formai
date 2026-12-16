---
name: memory-migrate
description: Claude Code のグローバルの自動メモリー（~/.claude/projects/<slug>/memory/）を、このリポジトリの .claude/agent-memory/_memops/ へ移し、元の場所には 1 行の案内だけを残す。ユーザーが「メモリー移設」「メモリーを移動」「move memory to project」「sync memory into repo」と言ったときに使う。
---

# /memory-migrate

自動メモリーは常にグローバルの場所に書かれる（場所は変えられない）。このスキルはそれを**写して**リポジトリに持ち込み、持ち運べて差分が見えるようにする。繰り返し実行してよい。

## 手順
1. **元を探す**: `<slug>` はリポジトリの絶対パスの英数字以外を `-` にしたもの（大文字小文字は区別しない）。`~/.claude/projects/<slug>/memory/` があるか確かめ、一覧を出す。
2. **先**: `<リポジトリ>/.claude/agent-memory/_memops/`。無ければ作る。
3. **前回の移設を見分ける**: 元の `MEMORY.md` が既に案内 1 行だけなら、今回は追加分の取り込み。先の `MEMORY.md` を読み、先にしかない項目を消さないよう**統合する**（上書きしない）。
4. **事項を写す**: 元の `MEMORY.md` 以外の `.md` をそのまま写す。同名で中身が違うファイルがあれば、上書きせずユーザーに見せて決めてもらう。memops の frontmatter（`about`・`status`）が無いものは、そのまま写し、`/sleep` で `about` を付けるよう伝える。
5. **索引を統合する**: 先の `MEMORY.md` の手書き部分に `- [題](file.md) — 一行` の形で足す（AUTO-INDEX の中には書かない）。
6. **元を片づける**: ユーザーの了承を得てから、元の事項ファイルを消し、元の `MEMORY.md` を案内 1 行にする:
   `- このプロジェクトのメモリーは <リポジトリ>/.claude/agent-memory/_memops/ に移した（索引は同じ場所の MEMORY.md）。こちらではなく、そちらを読むこと。`
7. **報告する**: 移した件数と先のパス。

## 注意
- 記憶は Write・Edit でプロジェクトのフォルダから書く。シェルで `cd .claude/...` と `.claude/` の中へ移らない（移った後は、保護の例外の `.claude/agent-memory/` でも書き込みが拒否される）。シェルでの書き込み（`cat >` など）もしない。
- そのプロジェクトのメモリーフォルダ以外に触れない。
- `.claude/agent-memory/_memops/` は git 管理する方針。gitignore を提案しない（session-log/ だけは管理外）。
