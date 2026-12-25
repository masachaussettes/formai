日本語版 README: [README_ja-jp.md](./README_ja-jp.md)

# memops

An add-in that gives Claude Code and Codex the same way of working.

- **Second brain**: memory lives in the repository under `.claude/agent-memory/_memops/`. It is saved before compaction, restored at session start, and recalled by topic.
- **Session handoff**: `/handoff` → `/takeover`; consolidate with `/sleep`.
- **Task gates**: `tasks/tNN-name/sNN-name/…` (recursive) with gates D/A/E/R.
- **Role-separated agents**: planning, implementation, verification, a zero-context audit, and a "it was supposedly fixed" audit.
- **Working with Codex**: fixed formats for review requests and reviews.

The skills, templates and agent reports are written in Japanese (user-facing text is Japanese; internal reasoning and code are English).

## Quickstart

There are two ways to install. Either way, first add the marketplace once per PC:

```
claude plugin marketplace add masachaussettes/formai
```

### All projects (user scope)

Install once for the whole PC. The memops hooks act only in projects where `/memops-init` was run (those with `.claude/memops.json`), so they stay out of the way elsewhere.

```
claude plugin install memops@memops --scope user
```

In a project with its own memory hooks, memops does nothing unless you run `/memops-init` there. If you do use both, run `claude plugin disable memops@memops --scope local` in that project folder to turn memops off there only (local settings take precedence over user settings).

### Single project (local scope)

In the project folder (a git repository):

```
claude plugin install memops@memops --scope local
```

### Then, in each project you use it in (needed either way)

Installing the plugin alone does not start memory or tasks. In Claude Code, in that project:

1. Run `/reload-plugins` (or restart `claude`).
2. Run `/memops-init` to deploy `AGENTS.md`, `.claude/agent-memory/_memops/` and `tasks/`.
3. Fill in the `{{...}}` fields of `AGENTS.md` and commit the deployed files.

From the next session on, memory is restored automatically. Run `/handoff` when you stop, and `/takeover` when you continue. Python 3.7+ is required (see [Requirements](#requirements)); for scopes, Codex and the details, see [Usage](#usage-in-any-project).

## Requirements

- Python 3.7+ (standard library only) and git.
  - Without Python, the hooks do nothing; in a project that uses memops (has `.claude/memops.json`), the SessionStart hook tells Claude that the memories were not restored, so Claude can tell you. Without git, everything still works, but session-logs carry no git state.
- On Windows, Git Bash (Claude Code runs hooks in Git Bash; `core/run.sh` looks for `python3` → `python` → `py -3`).
- Claude Code, Codex, or both.

## Usage (in any project)

### 1. Once per PC: add the marketplace (Claude Code)

```
claude plugin marketplace add masachaussettes/formai
```

Inside Claude Code, `/plugin marketplace add masachaussettes/formai` also works.

### 2. Per project: install the plugin (Claude Code)

Run one of these in the project folder.

```
claude plugin install memops@memops --scope project   # for the team: recorded in .claude/settings.json, shared once committed
claude plugin install memops@memops --scope local     # only you: recorded in .claude/settings.local.json (not tracked by git)
```

`--scope user` (the whole PC) also works (see [Quickstart](#all-projects-user-scope)). The hooks act only in projects that have `.claude/memops.json` (deployed by `/memops-init`) and do nothing elsewhere. If a project with `.claude/memops.json` also uses its own memory hooks, both run, so turn one of them off (see "Projects that already use their own hooks" below).

- If `.claude/memops.json` was committed and later deleted, every session start tells Claude that memops is stopped and that `/memops-init` brings it back. If you stopped using memops there, `claude plugin disable memops@memops --scope local` in that project silences this too.
- Projects set up with 0.2 or earlier that have no `.claude/memops.json`: run `/memops-init` again (existing files are not overwritten).

Scope settings take precedence in the order local → project → user. If memops is installed and disabled at local or project scope in a project, a user-scope install stays disabled there. To use it in that project, run `claude plugin enable memops@memops --scope local` there (or `claude plugin uninstall memops@memops --scope local` to leave it to the user-scope install). `claude plugin list`, run in the project folder, shows each install's Scope and Status.

A running session picks the plugin up after `/reload-plugins` or a restart of `claude`.

### 3. Once per project: deploy the templates

Run `/memops-init` in Claude Code (without Claude Code: `python <memops>/core/init_project.py <project>`). If the project is not a git repository yet, run `git init` first.

`/memops-init` first shows a dry run (what would change, with nothing changed) and runs only after you agree. With the script directly, use `python <memops>/core/init_project.py --dry-run <project>` for the same check.

| Deployed file | Purpose |
|---|---|
| `AGENTS.md` | Rules shared by Claude and Codex. Fill in the `{{...}}` fields |
| `CLAUDE.md` | A single line: `@AGENTS.md` |
| `CONSTRAINTS.md` | The list of constraints, each with its source |
| `.claude/agent-memory/_memops/` | facts.md, now.md, MEMORY.md, items (session-log/ is not tracked by git) |
| `.claude/agent-memory/_memops-entities/` | entities (`*.md` with `aliases`) |
| `.claude/memops.json` | Settings |
| `tasks/` | Task templates (`_template/`) |

Existing files are never overwritten:
- `AGENTS.md`, `CLAUDE.md`, `CONSTRAINTS.md`, `tasks/README.md` and `.claude/agent-memory/_memops/.gitignore` keep their content; the memops part is appended at the end between `<!-- memops:start -->` and `<!-- memops:end -->` (`# memops:start` / `# memops:end` in `.gitignore`). The original is first copied to `.arcv/<date-time>/` (not tracked by git). New copies of these files are created with the markers too. You may fill in the `{{...}}` fields inside the markers: running again never rewrites the marked part; if it differs from the template, a `*.memops-new` copy is placed next to the file instead.
- Memories already in use (`facts.md`, `now.md`, `MEMORY.md` once `facts.md` exists) are left alone with no `*.memops-new`, and deleted examples (`feedback-example.md`, `_memops-entities/example.md`) are not recreated.
- Other files (JSON, HTML, task templates) are left alone and a `*.memops-new` copy is placed next to them for you to compare and merge.
- Files with broken markers (only one of them, or more than one pair) and files that are not UTF-8 are not appended to; a `*.memops-new` copy is placed instead. An existing `*.memops-new` or archive folder is never overwritten: a `-2`, `-3`… suffix is added.

Then:
1. Fill in the `{{...}}` fields of `AGENTS.md` (project overview, the top of the decision priority, where Codex results go, the main branch name, data that must not be committed).
2. Write in `.claude/agent-memory/_memops/facts.md` the facts that cause real damage if unknown. Delete `_memops-entities/example.md` and `feedback-example.md` once real entities and items exist.
3. Commit the deployed files.

### 4. Daily use (Claude Code)

| When | What happens / what to do | Automatic / manual |
|---|---|---|
| Session start, after compaction, on resume | facts.md, now.md and the index are loaded (after compaction also the handover and session-log) | Automatic (SessionStart) |
| After `/clear` | Only facts.md is loaded (the conversation context is not restored) | Automatic (SessionStart) |
| An entity word (`aliases` in `_memops-entities/*.md`) appears in your prompt | Related memory items are injected | Automatic (UserPromptSubmit) |
| Just before compaction | An excerpt of the conversation and the git state are saved to session-log | Automatic (PreCompact) |
| At a break or when finishing | `/handoff` (rewrites now.md; writes items or a handover if needed) | Manual |
| Continuing in a new session | `/takeover` | Manual |
| When /sleep is suggested | `/sleep` (moves records into items and entities, rebuilds the index) | Manual |
| Creating or advancing a task | `/task-ops` (`tasks/tNN-name/sNN-name/…`, gates D/A/E/R) | Manual |
| Splitting implementation across agents | `/delegate-implementation` (agents `memops:autocoding`, `memops:verification`, …) | Manual |
| Asking Codex for a review | `/codex-request` | Manual |
| Turning the thread into a report (a `.md` draft rendered to a standalone HTML with components) | `/report-and-ship` | Manual |
| Bringing in the global auto-memory | `/memory-migrate` | Manual |

Reports are written as a Markdown draft with component tags (`<Tiles>` number tiles, `<Flow>` flow diagram, `<Chart type="bar|line">` chart, `<Note>` callout, `<Checklist>`) and rendered by `core/render_report.py` into a standalone HTML. Interactive parts are available too (`<Calc>` calculator, `<Table sort filter>`, `<Checklist edit>`); changes go back to the draft with "export draft" as a `.md`. Network access and external loads are blocked (CSP). Without interactive parts the HTML has no JavaScript; with them, only memops' own fixed script runs. The syntax is described at the top of `core/render_report.py`.

The D/A/E/R gates: D = spec drafted, A = spec approved (only on the user's explicit answer), E = execution complete, R = result reviewed (only after a human checked).

### 5. Using it with Codex as well

Clone memops to a permanent place and install the skills. The skills contain the absolute path of the clone, so reinstall them if you move memops.

```
git clone https://github.com/masachaussettes/formai.git <memops location>
python <memops location>/codex/install.py <project>   # only that project's .agents/skills/
python <memops location>/codex/install.py             # or the whole PC: ~/.agents/skills/
```

The project needs the templates from step 3 (especially AGENTS.md). Codex reads AGENTS.md automatically. Codex does not use the hooks, so:

| When | Codex skill |
|---|---|
| Start of a session | `memops-takeover` |
| At a break or when finishing | `memops-handoff` |
| Consolidation | `memops-sleep` |
| Tasks | `memops-task-ops` |
| Reviewing a request from Claude (`tasks/codex-request-*.md`) | `memops-review` |

Claude and Codex read and write the same `.claude/agent-memory/_memops/` and `tasks/`.

### 6. Update

```
claude plugin marketplace update memops
claude plugin update memops@memops --scope <the scope you installed with>   # user, project or local
```

Without `--scope`, the most specific scope installed for the current project is updated (local, then project, then user); the output says which scope was updated. If memops is installed at more than one scope, update each. Then run `/reload-plugins` in running sessions (or restart them).

Projects set up with 0.3 or earlier keep their memories in `.claude/memories/`. Claude Code treats `.claude/` as a protected path and asks before every AI write there (auto mode may block it, `claude -p` refuses it). From 0.4, memories live in `.claude/agent-memory/_memops/`, which is exempt (the `_` keeps it apart from subagent names). Run `/memops-init` again to move them (`git mv` if tracked; nothing is committed). Until then, each session start says the memories are in the old place, and the hooks stay off.

The exemption covers only Markdown directly inside `.claude/agent-memory/<name>/`, not subfolders. So from 0.4.1, entities live in their own folder `.claude/agent-memory/_memops-entities/` (in 0.4.0 they were in `_memops/entities/`, where `/sleep` could not write them). `/memops-init` moves them and fixes the old location note in MEMORY.md.

For Codex, `git pull` in the memops clone and run `codex/install.py` again. Template updates do not reach projects automatically: run `/memops-init` again and changed files appear as `*.memops-new` next to yours (the marked part is not rewritten either).

### 7. Uninstall

```
claude plugin uninstall memops@memops --scope <the scope you installed with>
```

`.claude/agent-memory/_memops/`, `AGENTS.md` and `tasks/` belong to the project and stay (delete them by hand if unwanted). For Codex, delete `.agents/skills/memops-*`.

## Settings (`.claude/memops.json`)

| Key | Default | Meaning |
|---|---|---|
| `hooks` | `true` | When `false`, the hooks (restore, recall, save, language guard) are off; the skills still work |
| `dup_hook_warning` | `true` | When `false`, no warning about other memory hooks possibly running twice |
| `reply_lang_guard` | `false` | When `true`, a Stop hook asks for a rewrite in Japanese if a reply is mostly English |
| `reply_lang` | `"ja"` | Reply language (only `ja` for now) |
| `recall_max_items` | `12` | Maximum items injected per recall |
| `sleep_suggest_after_logs` | `3` | Suggest `/sleep` when at least this many session-logs are unconsolidated |
| `task_remote` | `"auto"` | `"auto"`: when a remote (GitHub etc.) is available, Issues / PRs are the source of truth for tasks. `"local"`: never touch the remote; work from `tasks/` only, and a PreToolUse hook blocks `git push` / `fetch` / `pull` and `gh` (AGENTS.md §5) |

## Contents

| Kind | Names |
|---|---|
| Hooks | PreCompact (save session-log), SessionStart (restore), UserPromptSubmit (recall), Stop (reply language; off by default) |
| Skills | memops-init, handoff, takeover, sleep, memory-migrate, task-ops, delegate-implementation, codex-request, report-and-ship |
| Agents | orchestration, autocoding, verification, blind-audit, third-party-audit |
| Codex skills | memops-takeover, memops-handoff, memops-sleep, memops-task-ops, memops-review |
| Shared scripts | `core/` (memlib, build_index, sleep_prep, precompact, session_start, recall, reply_lang, init_project, render_report) |

## Projects that already use their own hooks

In a project with `.claude/memops.json`, memory hooks of the same kind in the settings files run alongside memops. On startup and resume, if the settings files (the project's `.claude/settings.json` and `.claude/settings.local.json`, and `~/.claude/settings.json`) contain non-memops hooks that look memory-related (commands containing `.claude/memories`, memory, recall, handoff and so on), Claude is told they may be running twice. This is a guess from the command text: script contents and other plugins' hooks are not visible. Set `"dup_hook_warning": false` for a false alarm.

- To move to memops, remove those registrations.
- To keep your own hooks and use only the memops skills, set `"hooks": false` in `.claude/memops.json` (`/handoff` and `/takeover` are manual and still work).
- To turn memops off entirely there, run `claude plugin disable memops@memops --scope local` in that project folder.

If your own system uses `.claude/memories/`, `/memops-init` does not move it (without `.claude/memops.json` it cannot tell whether it belongs to memops). The memory format (frontmatter, entities, facts, now) is the same, so to switch to memops, move its contents to `.claude/agent-memory/_memops/` by hand.

## Tests

```
python tests/test_core.py
```

## License

MIT (`LICENSE`). Copyright (c) 2026 Masayuki KOBAYASHI
