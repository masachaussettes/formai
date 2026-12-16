"""メモリー（.claude/agent-memory/_memops/）をグラフとして読む共通ライブラリ。標準ライブラリのみ。

ノードは 2 種類:
- 実体（../_memops-entities/*.md）: 車両・計測点・時計・構成など。frontmatter に aliases（想起の手がかり語）
- 事項（*.md）: 1 ファイル 1 事項のメモリー。frontmatter の関係で実体・他の事項とつながる

frontmatter のキー（トップレベルでも metadata: の下でもよい）:
  name, description, type
  about:      [実体 id, ...]        この事項がどの実体についてか
  depends_on: [事項 name, ...]      前提にしている事項
  supersedes: [事項 name, ...]      置き換えた古い事項（相手は status: history にする）
  status:     current | history | rejected   （省略時 current）
  aliases:    [語, ...]             実体のみ。プロンプト中の語と照らす
本文中の [[name]] もつながりとして数える。
"""
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


def project_root():
    """対象プロジェクトのルート。CLAUDE_PROJECT_DIR → git のルート → 今のフォルダの順。"""
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env).resolve()
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, encoding="utf-8", timeout=10).stdout.strip()
        if top:
            return Path(top).resolve()
    except Exception:  # noqa: BLE001
        pass
    return Path.cwd().resolve()


ROOT = project_root()
MEM = ROOT / ".claude" / "agent-memory" / "_memops"
CONFIG_PATH = ROOT / ".claude" / "memops.json"
DEFAULTS = {
    "reply_lang_guard": False,      # Stop フックで英語の返答を差し戻すか（既定はオフ）
    "reply_lang": "ja",
    "recall_max_items": 12,
    "sleep_suggest_after_logs": 3,
    "task_remote": "auto",          # "local" ならリモート（git push/fetch/pull・gh）を使わない
    "hooks": True,                  # false ならフック（復元・想起・保存・言語ガード）を止め、スキルだけ使う
    "dup_hook_warning": True,       # false なら、ほかの記憶のフックと二重かもしれない警告を出さない
}


def config():
    """.claude/memops.json を既定値に重ねて返す。壊れていれば既定値。"""
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg
ENT = MEM.parent / "_memops-entities"   # 直下に置く（.claude/ の保護の除外は agent-memory/<名前>/ の直下だけ）
LOG_DIR = MEM / "session-log"


def hooks_on():
    """フックが働くか。/memops-init が置く .claude/memops.json があり、"hooks" が false でないこと。"""
    return CONFIG_PATH.exists() and MEM.exists() and config().get("hooks", True) is not False
SKIP = {"MEMORY.md", "now.md", "facts.md"}
LINK = re.compile(r"\[\[([^\]]+)\]\]")


@dataclass
class Node:
    path: Path
    kind: str                      # "entity" | "item"
    name: str
    description: str = ""
    type: str = ""
    status: str = "current"
    about: list = field(default_factory=list)
    depends_on: list = field(default_factory=list)
    supersedes: list = field(default_factory=list)
    aliases: list = field(default_factory=list)
    links: list = field(default_factory=list)
    body: str = ""

    @property
    def rel(self):
        return Path(os.path.relpath(self.path, MEM)).as_posix()


def _val(v):
    v = v.strip()
    if v.startswith("[") and v.endswith("]"):
        return [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
    return v.strip("'\"")


def parse(path, kind):
    text = path.read_text(encoding="utf-8")
    fm, body = {}, text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            for line in text[3:end].splitlines():
                m = re.match(r"\s*([A-Za-z_]+):\s*(.*)$", line)
                if m and m.group(2):
                    fm[m.group(1)] = _val(m.group(2))
            body = text[end + 4:]
    as_list = lambda v: v if isinstance(v, list) else ([v] if v else [])  # noqa: E731
    return Node(
        path=path, kind=kind, name=fm.get("name", path.stem),
        description=fm.get("description", ""), type=fm.get("type", ""),
        status=fm.get("status", "current") or "current",
        about=as_list(fm.get("about")), depends_on=as_list(fm.get("depends_on")),
        supersedes=as_list(fm.get("supersedes")), aliases=as_list(fm.get("aliases")),
        links=LINK.findall(body), body=body.strip(),
    )


def load():
    """(entities: {id: Node}, items: {name: Node}) を返す。"""
    ents = {}
    if ENT.exists():
        for p in sorted(ENT.glob("*.md")):
            n = parse(p, "entity")
            ents[n.name] = n
    items = {}
    for p in sorted(MEM.glob("*.md")):
        if p.name in SKIP:
            continue
        n = parse(p, "item")
        items[n.name] = n
    # supersedes された側は自動で history 扱い
    for n in list(items.values()):
        for old in n.supersedes:
            if old in items and items[old].status == "current":
                items[old].status = "history"
    return ents, items


def neighbors(name, ents, items):
    """事項 name に 1 歩でつながる事項の name の集合（依存・置換・[[ ]]・同じ実体は含めない）。"""
    n = items.get(name)
    out = set()
    if n:
        out |= set(n.depends_on) | set(n.links)
    for m in items.values():
        if name in m.depends_on or name in m.links:
            out.add(m.name)
    return {x for x in out if x in items and x != name}
