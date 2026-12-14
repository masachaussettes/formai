# memops

Claude Code と Codex で同じ運用を使うためのアドイン。

- **セカンドブレイン**: メモリーをリポジトリの `.claude/memories/` に置き、圧縮の前に保存し、起動時に復元し、話題に合わせて思い出す
- **セッションの引き継ぎ**: `/handoff` → `/takeover`、整理は `/sleep`
- **タスクの関門**: `tasks/tNN-名前/sNN-名前/…`（再帰的）と D/A/E/R
- **役割を分けたエージェント**: 計画・実装・検証・文脈なしの監査・「直ったはず」の監査
- **Codex との協働**: 依頼とレビューの形を決めておく

## 入れ方（Claude Code）

```
/plugin marketplace add masachaussettes/formai
/plugin install memops@memops
```

入れたら、使いたいプロジェクトで一度 `/memops-init` を実行する。次のものが配られる（既にあるファイルは上書きせず、横に `*.memops-new` を置く）。

| ファイル | 役目 |
|---|---|
| `AGENTS.md` | Claude と Codex に共通の規則。`{{...}}` を埋める |
| `CLAUDE.md` | `@AGENTS.md` の 1 行 |
| `CONSTRAINTS.md` | 守る制約の一覧（出典付き） |
| `.claude/memories/` | facts.md・now.md・MEMORY.md・entities/ |
| `.claude/memops.json` | 設定 |
| `tasks/` | タスクの雛形 |

フックは、`.claude/memories/` があるプロジェクトでだけ働く。無いプロジェクトでは何もしない。

### 前提
- Python 3.7 以上（標準ライブラリのみ）、git。
- Windows では Git Bash が要る（Claude Code はフックを Git Bash で動かす。`core/run.sh` が `python3` → `python` → `py -3` の順に探す）。

## 入れ方（Codex）

```
git clone https://github.com/masachaussettes/formai.git memops
python memops/codex/install.py            # ~/.agents/skills/ に入れる
python memops/codex/install.py <repo>     # そのリポジトリの .agents/skills/ にだけ入れる
```

プロジェクトに AGENTS.md が要る。Claude Code の `/memops-init` か、`python memops/core/init_project.py <プロジェクト>` で配る。
Codex はフックを使わないので、セッションの最初に `memops-takeover`、終わりに `memops-handoff` を使う。

## 設定（`.claude/memops.json`）

| キー | 既定 | 意味 |
|---|---|---|
| `reply_lang_guard` | `false` | `true` にすると、返答がほぼ英語のとき Stop フックで日本語に書き直させる |
| `reply_lang` | `"ja"` | 返答の言語（今は ja だけ） |
| `recall_max_items` | `12` | 1 回の想起で差し込む事項の上限 |
| `sleep_suggest_after_logs` | `3` | 未整理の session-log がこの数以上で `/sleep` を勧める |

## 中身

| 種類 | 名前 |
|---|---|
| フック | PreCompact（session-log を保存）、SessionStart（復元）、UserPromptSubmit（想起）、Stop（返答の言語。既定はオフ） |
| スキル | memops-init, handoff, takeover, sleep, memory-migrate, task-ops, delegate-implementation, codex-request, report-and-ship |
| エージェント | orchestration, autocoding, verification, blind-audit, third-party-audit |
| Codex のスキル | memops-takeover, memops-handoff, memops-sleep, memops-task-ops, memops-review |
| 共通のスクリプト | `core/`（memlib, build_index, sleep_prep, precompact, session_start, recall, reply_lang, init_project） |

## 既に独自のフックを使っているプロジェクト

`.claude/settings.json` に同じ種類のメモリーのフックがあると二重に動く。memops に移すなら、そちらの登録を外す。メモリーの形（frontmatter・entities・facts・now）は同じなので、`.claude/memories/` はそのまま使える。

## テスト

```
python tests/test_core.py
```

## ライセンス

MIT（`LICENSE`）。Copyright (c) 2026 Masayuki KOBAYASHI
