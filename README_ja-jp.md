English README: [README.md](./README.md)

> この文書は README の**日本語版**です。標準は英語版の [README.md](./README.md) です。

# memops

Claude Code と Codex で同じ運用を使うためのアドイン。

- **セカンドブレイン**: メモリーをリポジトリの `.claude/agent-memory/_memops/` に置き、圧縮の前に保存し、起動時に復元し、話題に合わせて思い出す
- **セッションの引き継ぎ**: `/handoff` → `/takeover`、整理は `/sleep`
- **タスクの関門**: `tasks/tNN-名前/sNN-名前/…`（再帰的）と D/A/E/R
- **役割を分けたエージェント**: 計画・実装・検証・文脈なしの監査・「直ったはず」の監査
- **Codex との協働**: 依頼とレビューの形を決めておく

## クイックスタート

入れ方は 2 つ。どちらも、最初に PC ごとに一度だけマーケットプレイスを登録する。

```
claude plugin marketplace add masachaussettes/formai
```

### 全プロジェクトで使う（user）

PC 全体に一度入れる。memops のフックは、`/memops-init` を実行したプロジェクト（`.claude/memops.json` がある）でだけ働くので、ほかのプロジェクトの邪魔にはならない。

```
claude plugin install memops@memops --scope user
```

自前の記憶のフックを使うプロジェクトでは、`/memops-init` を実行しなければ memops は動かない。両方を使うなら、そのプロジェクトのフォルダで `claude plugin disable memops@memops --scope local` を実行すると、そこでだけ memops が止まる（local の設定が user より優先されるため）。

### 1 つのプロジェクトだけで使う（local）

対象のプロジェクト（git リポジトリ）のフォルダで:

```
claude plugin install memops@memops --scope local
```

### 続けて、使うプロジェクトごとに（どちらの入れ方でも必要）

プラグインを入れただけでは記憶もタスクも動かない。使うプロジェクトの Claude Code で:

1. `/reload-plugins` を実行する（または `claude` を起動し直す）。
2. `/memops-init` を実行し、`AGENTS.md`・`.claude/agent-memory/_memops/`・`tasks/` を配る。
3. `AGENTS.md` の `{{...}}` を埋め、配られたファイルをコミットする。

次のセッションからは、記憶が自動で復元される。区切りで `/handoff`、続きは `/takeover`。Python 3.7 以上が必要（[前提](#前提)）。スコープの選び方や Codex での使い方などの詳細は [使い方](#使い方任意のプロジェクトで) を参照。

## 前提

- Python 3.7 以上（標準ライブラリのみ）と git。
  - Python が無いとフックは何もしない。memops を使うプロジェクト（`.claude/memops.json` がある）では、SessionStart フックが「記憶を復元できなかった」と Claude に知らせるので、Claude からユーザーに伝わる。git が無くても動くが、session-log に git の状態が残らない。
- Windows では Git Bash（Claude Code はフックを Git Bash で動かす。`core/run.sh` が `python3` → `python` → `py -3` の順に Python を探す）。
- Claude Code と Codex のどちらか、または両方。

## 使い方（任意のプロジェクトで）

### 1. PC ごとに一度: マーケットプレイスを登録する（Claude Code）

```
claude plugin marketplace add masachaussettes/formai
```

Claude Code の中なら `/plugin marketplace add masachaussettes/formai` でもよい。

### 2. プロジェクトごとに: プラグインを入れる（Claude Code）

プロジェクトのフォルダで、どちらかを実行する。

```
claude plugin install memops@memops --scope project   # チームで使う: .claude/settings.json に記録され、コミットすると共有される
claude plugin install memops@memops --scope local     # 自分だけ: .claude/settings.local.json に記録される（git 管理外）
```

`--scope user`（PC 全体）でも動く（[クイックスタート](#全プロジェクトで使うuser)）。フックは `.claude/memops.json`（`/memops-init` が置く）があるプロジェクトでだけ働き、無いプロジェクトでは何もしない。`.claude/memops.json` を置いたプロジェクトで自前の記憶のフックも使っているなら、二重に動くので、どちらかを止める（下の「既に独自のフックを使っているプロジェクト」）。

- `.claude/memops.json` がコミットされたあとに消されると、起動のたびに「memops が止まっている。`/memops-init` で戻る」と Claude に知らせる。memops をやめたのなら、そのプロジェクトで `claude plugin disable memops@memops --scope local` を実行すれば知らせも止まる。
- 0.2 以前で入れて `.claude/memops.json` が無いプロジェクトは、`/memops-init` をもう一度実行する（既存のファイルは上書きしない）。

範囲の設定は local → project → user の順に優先される。あるプロジェクトで local や project に入れて無効にしてあると、user で入れてもそのプロジェクトでは無効のまま。そこで使うなら、そのプロジェクトで `claude plugin enable memops@memops --scope local`（または `claude plugin uninstall memops@memops --scope local` で user の分に任せる）。今の状態は、そのプロジェクトのフォルダで `claude plugin list` を実行すると、範囲（Scope）と有効・無効（Status）が出る。

起動中のセッションには、`/reload-plugins` を実行するか、`claude` を起動し直すと読み込まれる。

### 3. プロジェクトごとに一度: 雛形を配る

Claude Code で `/memops-init` を実行する（Claude Code を使わないなら `python <memops>/core/init_project.py <プロジェクト>`）。git リポジトリでなければ、先に `git init`。

`/memops-init` は、まずドライラン（何も変えずに、実行したら何が起きるかを出す）の結果を見せ、了承を得てから実行する。スクリプトを直接使うときは `python <memops>/core/init_project.py --dry-run <プロジェクト>` で同じ確認ができる。

| 配られるもの | 役目 |
|---|---|
| `AGENTS.md` | Claude と Codex に共通の規則。`{{...}}` を埋める |
| `CLAUDE.md` | `@AGENTS.md` の 1 行 |
| `CONSTRAINTS.md` | 守る制約の一覧（出典付き） |
| `.claude/agent-memory/_memops/` | facts.md・now.md・MEMORY.md・事項（session-log/ は git 管理外） |
| `.claude/agent-memory/_memops-entities/` | 実体（`aliases` を持つ `*.md`） |
| `.claude/memops.json` | 設定 |
| `tasks/` | タスクの雛形（`_template/`） |

既にあるファイルは上書きしない。
- `AGENTS.md`・`CLAUDE.md`・`CONSTRAINTS.md`・`tasks/README.md`・`.claude/agent-memory/_memops/.gitignore` は、元の内容を残し、末尾の `<!-- memops:start -->` 〜 `<!-- memops:end -->`（`.gitignore` は `# memops:start` 〜 `# memops:end`）に memops の部分を足す。変える前に、元のファイルを `.arcv/<日時>/` に退避する（git 管理外）。新しく作るときも区切りで囲む。区切りの中の `{{...}}` の欄は埋めてよい。もう一度実行しても区切りの中は書き換えず、雛形と違えば横に `*.memops-new` を置く。
- 使い始めた記憶（`facts.md` があるときの `facts.md`・`now.md`・`MEMORY.md`）は触らず、`*.memops-new` も置かない。消した書き方の例（`feedback-example.md`・`_memops-entities/example.md`）も作り直さない。
- それ以外（JSON・HTML・タスクの雛形）は触らず、横に `*.memops-new` を置く。見比べて取り込む。
- 区切りが壊れている（片方だけ・2 組以上）ファイルと、UTF-8 で読めないファイルは、追記せずに `*.memops-new` を置く。前の `*.memops-new` や退避先が残っていれば、上書きせず `-2` などを付けた別名にする。

続けて:
1. `AGENTS.md` の `{{...}}`（プロジェクトの概要、判断の優先順位の 1 位、Codex の結果の置き場所、main ブランチの名前、コミットしないデータ）を埋める。
2. `.claude/agent-memory/_memops/facts.md` に「知らないと実害が出る事実」を書く。`_memops-entities/example.md` と `feedback-example.md` は、実際の実体と事項ができたら消す。
3. 配ったものをコミットする。

### 4. 毎日の使い方（Claude Code）

| いつ | すること | 自動 / 手動 |
|---|---|---|
| セッションの開始・圧縮の後・再開 | facts.md・now.md・索引（圧縮の後は handover と session-log も）が読み込まれる | 自動（SessionStart） |
| `/clear` の後 | facts.md だけが読み込まれる（会話の文脈は戻さない） | 自動（SessionStart） |
| 話題に実体の語（`_memops-entities/*.md` の `aliases`）が出たとき | 関係する事項が差し込まれる | 自動（UserPromptSubmit） |
| 圧縮の直前 | 会話の抜粋と git の状態を session-log に保存 | 自動（PreCompact） |
| 区切り・終わるとき | `/handoff`（now.md を書き直し、必要なら事項・handover を書く） | 手動 |
| 新しいセッションで続けるとき | `/takeover` | 手動 |
| 「/sleep を勧める」と出たとき | `/sleep`（記録を事項と実体へ整理し、索引を作り直す） | 手動 |
| タスクを作る・進める | `/task-ops`（`tasks/tNN-名前/sNN-名前/…`、関門 D/A/E/R） | 手動 |
| 実装を分けて任せる | `/delegate-implementation`（エージェント `memops:autocoding`・`memops:verification` など） | 手動 |
| Codex にレビューを頼む | `/codex-request` | 手動 |
| やり取りを報告書にする（原稿 .md を部品付きの単体の HTML に変換） | `/report-and-ship` | 手動 |
| グローバルの自動メモリーを持ち込む | `/memory-migrate` | 手動 |

報告書は、Markdown の原稿に部品のタグ（`<Tiles>` 数値のタイル・`<Flow>` 流れ図・`<Chart type="bar|line">` グラフ・`<Note>` 囲み・`<Checklist>`）を書き、`core/render_report.py` で単体の HTML にする。画面で操作できる部品（`<Calc>` 計算欄・`<Table sort filter>` 並べ替えと絞り込み・`<Checklist edit>`）もあり、変えた内容は「原稿を書き出す」で `.md` に戻せる。外部への通信と外部の読み込みは禁じる（CSP）。動く部品を使わなければ JavaScript を含まず、使うときも memops の決まったスクリプトだけが動く。書き方は `core/render_report.py` の冒頭にある。

関門 D/A/E/R: D = spec の下書きができた、A = spec の承認（ユーザーの明示の回答があるときだけ）、E = 実行して受入条件を満たした、R = 結果を確かめた（人が確かめた後だけ）。

### 5. Codex でも使うとき

memops を消えない場所に clone し、スキルを入れる。スキルには clone した場所の絶対パスが書き込まれるので、memops を動かしたら入れ直す。

```
git clone https://github.com/masachaussettes/formai.git <memops を置く場所>
python <memops を置く場所>/codex/install.py <プロジェクト>   # そのプロジェクトの .agents/skills/ にだけ入れる
python <memops を置く場所>/codex/install.py                 # または PC 全体: ~/.agents/skills/
```

プロジェクトには 3. の雛形（特に AGENTS.md）が要る。Codex は AGENTS.md を自動で読む。Codex ではフックを使わないので:

| いつ | Codex のスキル |
|---|---|
| セッションの最初 | `memops-takeover` |
| 区切り・終わるとき | `memops-handoff` |
| 整理 | `memops-sleep` |
| タスク | `memops-task-ops` |
| Claude からの依頼（`tasks/codex-request-*.md`）をレビューする | `memops-review` |

Claude と Codex は同じ `.claude/agent-memory/_memops/` と `tasks/` を読み書きする。

### 6. 更新する

```
claude plugin marketplace update memops
claude plugin update memops@memops --scope <入れたときのスコープ>   # user・project・local
```

`--scope` を省くと、今のフォルダのプロジェクトで入っている範囲のうち、いちばん狭いもの（local → project → user の順）を更新する。表示に、どの範囲を更新したかが出る。範囲ごとに入っていれば、それぞれ更新する。更新したら、起動中のセッションで `/reload-plugins` を実行する（または起動し直す）。

0.3 以前で入れたプロジェクトは、記憶が `.claude/memories/` にある。Claude Code は `.claude/` を保護された場所として扱い、AI がそこへ書くたびに確認を求める（auto では止まることがあり、`claude -p` では拒否される）。0.4 からは、保護の例外になっている `.claude/agent-memory/_memops/` に置く（`_` はサブエージェントの名前と重ならないため）。`/memops-init` をもう一度実行すると移す（git 管理下なら `git mv`。コミットはしない）。移すまでは、起動のたびに「古い場所にある」と知らせ、フックは止まる。

保護の例外は `.claude/agent-memory/<名前>/` の直下の Markdown だけで、サブフォルダには効かない。そのため 0.4.1 からは、実体を専用のフォルダ `.claude/agent-memory/_memops-entities/` に置く（0.4.0 では `_memops/entities/` にあり、`/sleep` が実体を書けなかった）。`/memops-init` が移し、MEMORY.md の古い場所の説明も直す。

Codex 側は、clone した memops で `git pull` し、`codex/install.py` をもう一度実行する。雛形の更新はプロジェクトに自動では入らない。`/memops-init` をもう一度実行すると、変わったファイルが `*.memops-new` として横に置かれる（区切りの中も書き換えない）。

### 7. 外す

```
claude plugin uninstall memops@memops --scope <入れたときのスコープ>
```

`.claude/agent-memory/_memops/`・`AGENTS.md`・`tasks/` はプロジェクトのものなので残る（要らなければ手で消す）。Codex 側は `.agents/skills/memops-*` を消す。

## 設定（`.claude/memops.json`）

| キー | 既定 | 意味 |
|---|---|---|
| `hooks` | `true` | `false` にすると、フック（記憶の復元・想起・保存・言語ガード）を止める。スキルは使える |
| `dup_hook_warning` | `true` | `false` にすると、ほかの記憶のフックと二重かもしれない警告を出さない |
| `reply_lang_guard` | `false` | `true` にすると、返答がほぼ英語のとき Stop フックで日本語に書き直させる |
| `reply_lang` | `"ja"` | 返答の言語（今は ja だけ） |
| `recall_max_items` | `12` | 1 回の想起で差し込む事項の上限 |
| `sleep_suggest_after_logs` | `3` | 未整理の session-log がこの数以上で `/sleep` を勧める |
| `task_remote` | `"auto"` | `"auto"`: リモート（GitHub など）があれば Issue / PR を正本にする。`"local"`: リモートを使わず `tasks/` だけで進め、PreToolUse フックが `git push`・`fetch`・`pull` と `gh` を止める（AGENTS.md §5） |

## 中身

| 種類 | 名前 |
|---|---|
| フック | PreCompact（session-log を保存）、SessionStart（復元）、UserPromptSubmit（想起）、Stop（返答の言語。既定はオフ） |
| スキル | memops-init, handoff, takeover, sleep, memory-migrate, task-ops, delegate-implementation, codex-request, report-and-ship |
| エージェント | orchestration, autocoding, verification, blind-audit, third-party-audit |
| Codex のスキル | memops-takeover, memops-handoff, memops-sleep, memops-task-ops, memops-review |
| 共通のスクリプト | `core/`（memlib, build_index, sleep_prep, precompact, session_start, recall, reply_lang, init_project, render_report） |

## 既に独自のフックを使っているプロジェクト

`.claude/memops.json` のあるプロジェクトで、設定ファイルに同じ種類のメモリーのフックがあると二重に動く。起動・再開のときに、memops 以外の記憶らしいフック（`.claude/memories`・memory・recall・handoff などを含むコマンド）が設定ファイル（プロジェクトの `.claude/settings.json`・`.claude/settings.local.json`、`~/.claude/settings.json`）にあれば、Claude に「二重かもしれない」と知らせる。コマンドの文字列からの推測なので、スクリプトの中身や別のプラグインのフックは見えない。誤検出なら `"dup_hook_warning": false`。

- memops に移すなら、そちらの登録を外す。
- 自前のフックを使い続け、memops のスキルだけ使うなら、`.claude/memops.json` に `"hooks": false`（`/handoff`・`/takeover` は手動なので動く）。
- memops を丸ごと止めるなら、そのプロジェクトのフォルダで `claude plugin disable memops@memops --scope local`。

自前の仕組みが `.claude/memories/` を使っていても、`/memops-init` はそれを移さない（`.claude/memops.json` が無いため、memops のものか分からない）。メモリーの形（frontmatter・entities・facts・now）は同じなので、memops に移すなら中身を `.claude/agent-memory/_memops/` へ手で移せばそのまま使える。

## テスト

```
python tests/test_core.py
```

## ライセンス

MIT（`LICENSE`）。Copyright (c) 2026 Masayuki KOBAYASHI
