"""memops core の自己テスト（標準ライブラリのみ）。  python tests/test_core.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "core"


def run(script, proj, stdin="", *args):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(proj), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, str(CORE / script), *args], input=stdin, env=env,
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, (script, r.stderr)
    return r.stdout


def transcript(d, reply):
    p = Path(d) / "t.jsonl"
    rows = [{"type": "user", "message": {"content": "質問"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}]
    p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    return str(p)


def runner_without_python(proj, empty):
    """PATH を空にして run.sh（Windows では run.cmd も）を起動し、session_start.py の出力を返す。"""
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "PATHEXT")}
    env.update(PATH=str(empty), CLAUDE_PROJECT_DIR=str(proj))
    outs = []
    sh = shutil.which("sh")
    if sh:
        r = subprocess.run([sh, str(CORE / "run.sh"), "session_start.py"], input="{}", env=env,
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert r.returncode == 0, r.stderr
        outs.append(r.stdout)
    if os.name == "nt":
        cmd = os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe")
        r = subprocess.run([cmd, "/c", str(CORE / "run.cmd"), "session_start.py"], input="{}", env=env,
                           capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        outs.append(r.stdout)
    return outs


def check_init_merge(proj):
    """途中から入れるプロジェクト: 既存ファイルを上書きせず、退避して末尾に足す／横に置く。"""
    proj.mkdir()
    (proj / "AGENTS.md").write_text("# mine\n\n既存のルール\n", encoding="utf-8")
    (proj / "CLAUDE.md").write_bytes(b"# my claude\r\n@AGENTS.md\r\n")  # 既に読み込み済み・CRLF
    (proj / "CONSTRAINTS.md").write_text("# 制約\n", encoding="utf-8")
    (proj / ".claude").mkdir()
    (proj / ".claude/memops.json").write_text('{"recall_max_items": 5}', encoding="utf-8")
    (proj / ".claude/agent-memory/_memops").mkdir(parents=True)
    (proj / ".claude/agent-memory/_memops/.gitignore").write_text("*.tmp\n", encoding="utf-8")
    (proj / ".claude/agent-memory/_memops/facts.md").write_text("# 自分の事実\n", encoding="utf-8")
    out = run("init_project.py", proj)
    assert "末尾に memops の部分を足した 3 件" in out, out
    g = (proj / ".claude/agent-memory/_memops/.gitignore").read_text(encoding="utf-8")
    assert g.startswith("*.tmp\n\n# memops:start\n") and "session-log/" in g and g.endswith("# memops:end\n")
    assert (proj / ".claude/agent-memory/_memops/facts.md").read_text(encoding="utf-8") == "# 自分の事実\n"  # 記憶は触らない
    assert not (proj / ".claude/agent-memory/_memops/facts.md.memops-new").exists()
    assert "使い始めた記憶なので触っていない" in out, out
    # 使い始めた後は、書き方の例を作らない（消した例を作り直さない）
    assert not (proj / ".claude/agent-memory/_memops/feedback-example.md").exists()
    assert not (proj / ".claude/agent-memory/_memops-entities/example.md").exists()
    assert (proj / ".claude/agent-memory/_memops/now.md").exists()  # 無い記憶のファイルは作る
    a = (proj / "AGENTS.md").read_text(encoding="utf-8")
    assert a.startswith("# mine\n\n既存のルール\n\n<!-- memops:start -->\n") and a.endswith("<!-- memops:end -->\n")
    assert (proj / "CLAUDE.md").read_bytes() == b"# my claude\r\n@AGENTS.md\r\n"  # 既に含むので触らない
    assert not (proj / "CLAUDE.md.memops-new").exists()
    arc = [p for p in (proj / ".arcv").iterdir() if p.is_dir()]
    assert len(arc) == 1 and (arc[0] / "AGENTS.md").read_text(encoding="utf-8") == "# mine\n\n既存のルール\n"
    assert (proj / ".arcv/.gitignore").read_text(encoding="utf-8") == "*\n"
    assert (proj / ".claude/memops.json").read_text(encoding="utf-8") == '{"recall_max_items": 5}'  # JSON は横に置く
    assert (proj / ".claude/memops.json.memops-new").exists()
    # 2 回目: 重ならず、退避も増えない
    out = run("init_project.py", proj)
    assert "末尾に memops の部分を足した 0 件" in out, out
    assert (proj / "AGENTS.md").read_text(encoding="utf-8") == a
    assert len([p for p in (proj / ".arcv").iterdir() if p.is_dir()]) == 1
    # 区切りの中を書き換えていたら（欄を埋めた等）、触らずに .memops-new を横に置く
    filled = a.replace("<!-- memops:end -->", "埋めた値\n<!-- memops:end -->")
    (proj / "AGENTS.md").write_text(filled, encoding="utf-8")
    out = run("init_project.py", proj)
    assert (proj / "AGENTS.md").read_text(encoding="utf-8") == filled
    assert (proj / "AGENTS.md.memops-new").exists() and "末尾に memops の部分を足した 0 件" in out
    assert len([p for p in (proj / ".arcv").iterdir() if p.is_dir()]) == 1


def check_init_rerun(base):
    """新規に入れて欄を埋めたあと、または以前の版（区切りなし）で入れたあとの再実行。"""
    fresh = base / "fresh"
    fresh.mkdir()
    run("init_project.py", fresh)
    c = (fresh / "CLAUDE.md").read_text(encoding="utf-8")
    assert c == "<!-- memops:start -->\n@AGENTS.md\n<!-- memops:end -->\n"
    a = (fresh / "AGENTS.md").read_text(encoding="utf-8")
    assert a.startswith("<!-- memops:start -->\n") and "{{" in a
    (fresh / "AGENTS.md").write_text(a.replace("{{", "（埋めた）", 1), encoding="utf-8")
    out = run("init_project.py", fresh)
    assert "末尾に memops の部分を足した 0 件" in out, out
    assert (fresh / "AGENTS.md").read_text(encoding="utf-8").count("<!-- memops:start -->") == 1
    assert (fresh / "AGENTS.md.memops-new").exists() and not (fresh / ".arcv").exists()
    # 以前の版: 区切りなしで雛形が入り、欄が埋められている
    legacy = base / "legacy"
    legacy.mkdir()
    tmpl = (CORE.parent / "templates/AGENTS.md").read_text(encoding="utf-8")
    (legacy / "AGENTS.md").write_text(tmpl.replace("{{", "（埋めた）", 1), encoding="utf-8")
    (legacy / "CLAUDE.md").write_text("@AGENTS.md\n", encoding="utf-8")
    out = run("init_project.py", legacy)
    assert "末尾に memops の部分を足した 0 件" in out, out
    assert "<!-- memops:start -->" not in (legacy / "AGENTS.md").read_text(encoding="utf-8")
    assert (legacy / "AGENTS.md.memops-new").exists() and not (legacy / "CLAUDE.md.memops-new").exists()


def check_init_edge(base):
    """区切りが壊れている・UTF-8 でない・.memops-new や退避先が既にある。"""
    tmpl = (CORE.parent / "templates/AGENTS.md").read_text(encoding="utf-8")
    cases = {
        "start-only": "<!-- memops:start -->\n# 自分のルール\n",
        "end-only": "# 自分のルール\n<!-- memops:end -->\n",
        "two-pairs": "<!-- memops:start -->\nA\n<!-- memops:end -->\n<!-- memops:start -->\nB\n<!-- memops:end -->\n",
        "reversed": "<!-- memops:end -->\nA\n<!-- memops:start -->\n",
    }
    for name, text in cases.items():
        p = base / name
        p.mkdir()
        (p / "AGENTS.md").write_text(text, encoding="utf-8")
        out = run("init_project.py", p)
        assert "区切りが壊れている" in out and "末尾に memops の部分を足した 0 件" in out, (name, out)
        assert (p / "AGENTS.md").read_text(encoding="utf-8") == text, name
        assert (p / "AGENTS.md.memops-new").exists() and not (p / ".arcv").exists(), name
    for name, data in {"sjis": "# 規則\n".encode("cp932"), "utf16": "# 規則\n".encode("utf-16")}.items():
        p = base / name
        p.mkdir()
        (p / "AGENTS.md").write_bytes(data)
        out = run("init_project.py", p)
        assert "末尾に memops の部分を足した 0 件" in out, (name, out)
        assert (p / "AGENTS.md").read_bytes() == data and (p / "AGENTS.md.memops-new").exists(), name
    # BOM 付き UTF-8 は読めるので、BOM を残したまま末尾に足す
    p = base / "bom"
    p.mkdir()
    (p / "AGENTS.md").write_bytes("\ufeff# 規則\n".encode("utf-8"))
    out = run("init_project.py", p)
    a = (p / "AGENTS.md").read_bytes().decode("utf-8")
    assert a.startswith("\ufeff# 規則\n") and a.count("<!-- memops:start -->") == 1, out
    # 既にある .memops-new: 中身が違えば別名、同じなら置き直さない
    p = base / "stage"
    p.mkdir()
    (p / "AGENTS.md").write_text(tmpl.replace("{{", "（埋めた）", 1), encoding="utf-8")
    run("init_project.py", p)
    assert (p / "AGENTS.md.memops-new").read_text(encoding="utf-8") == tmpl
    run("init_project.py", p)
    assert not (p / "AGENTS.md.memops-new-2").exists()
    (p / "AGENTS.md.memops-new").write_text("取り込み中のメモ\n", encoding="utf-8")
    out = run("init_project.py", p)
    assert (p / "AGENTS.md.memops-new").read_text(encoding="utf-8") == "取り込み中のメモ\n"
    assert (p / "AGENTS.md.memops-new-2").exists() and "AGENTS.md.memops-new-2" in out, out
    # 退避先の日時フォルダが既にあれば別名にする
    sys.path.insert(0, str(CORE))
    import init_project
    p = base / "stamp"
    p.mkdir()
    (p / "AGENTS.md").write_text("# 一回目\n", encoding="utf-8")
    init_project.deploy(p, "20990101-000000")
    (p / "AGENTS.md").write_text("# 二回目\n", encoding="utf-8")
    init_project.deploy(p, "20990101-000000")
    arc = p / ".arcv"
    assert (arc / "20990101-000000/AGENTS.md").read_text(encoding="utf-8") == "# 一回目\n"
    assert (arc / "20990101-000000-2/AGENTS.md").read_text(encoding="utf-8") == "# 二回目\n"


def check_activation(base):
    """フックは .claude/memops.json があるときだけ動く。消されたら促す。ほかの記憶のフックを警告する。"""
    p = base / "act"
    p.mkdir()
    git = lambda *a: subprocess.run(["git", *a], cwd=p, capture_output=True, text=True, check=True)
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    run("init_project.py", p)
    start = json.dumps({"source": "startup"})
    assert "文脈の復元" in run("session_start.py", p, start)
    # 自前の仕組み: .claude/agent-memory/_memops はあるが memops.json は無い（履歴にも無い）→ 何もしない
    cfg = p / ".claude/memops.json"
    saved = cfg.read_text(encoding="utf-8")
    cfg.unlink()
    assert run("session_start.py", p, start) == ""
    assert run("recall.py", p, json.dumps({"prompt": "example を直して", "session_id": "z"})) == ""
    run("precompact.py", p, "{}")
    assert not list((p / ".claude/agent-memory/_memops/session-log").glob("2*.md"))
    # 一度コミットして消した → 起動のたびに促す
    cfg.write_text(saved, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "init")
    git("rm", "-q", ".claude/memops.json")
    for src in ("startup", "resume", "clear"):
        out = run("session_start.py", p, json.dumps({"source": src}))
        assert "memops.json が無い" in out and "/memops-init" in out and "文脈の復元" not in out, out
    # "hooks": false → フックは止まるが、/handoff（手動）は動く
    cfg.write_text('{"hooks": false}', encoding="utf-8")
    assert run("session_start.py", p, start) == ""
    assert run("recall.py", p, json.dumps({"prompt": "example を直して", "session_id": "w"})) == ""
    run("precompact.py", p, "{}")
    assert not list((p / ".claude/agent-memory/_memops/session-log").glob("2*.md"))
    run("precompact.py", p, "", "--handoff")
    assert list((p / ".claude/agent-memory/_memops/session-log").glob("2*.md"))
    assert "文脈の復元" in run("session_start.py", p, "", "--takeover")
    # ほかの記憶のフックがあれば、startup・resume で警告する。止める設定もある
    cfg.write_text(saved, encoding="utf-8")
    (p / ".claude/settings.local.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [
        {"type": "command", "command": "python .claude/hooks/load_memory.py"}]}],
        "Stop": [{"hooks": [{"type": "command", "command": "echo done"}]}]}}), encoding="utf-8")
    out = run("session_start.py", p, start)
    assert "二重に動いているかもしれない" in out and "load_memory.py" in out and "echo done" not in out, out
    assert "二重に動いて" not in run("session_start.py", p, json.dumps({"source": "compact"}))
    cfg.write_text('{"dup_hook_warning": false}', encoding="utf-8")
    assert "二重に動いて" not in run("session_start.py", p, start)


def snapshot(root):
    """フォルダの中身（相対パス → バイト列）と git の状態。"""
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
             if p.is_file() and ".git" not in p.relative_to(root).parts}
    st = subprocess.run(["git", "status", "--short"], cwd=root, capture_output=True, text=True).stdout
    return files, st


def check_migrate(base):
    """0.3 以前の .claude/memories/ を /memops-init が .claude/agent-memory/_memops/ へ移す。"""
    p = base / "legacy-mem"
    p.mkdir()
    git = lambda *a: subprocess.run(["git", *a], cwd=p, capture_output=True, text=True, check=True)
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    old = p / ".claude/memories"
    (old / "session-log").mkdir(parents=True)
    (old / "facts.md").write_text("# 事実\n- 自分の事実\n", encoding="utf-8")
    (old / "session-log/20260101-000000.md").write_text("log\n", encoding="utf-8")
    (p / ".claude/memops.json").write_text("{}", encoding="utf-8")
    git("add", ".claude/memories/facts.md", ".claude/memops.json")
    git("commit", "-qm", "old")
    out = run("session_start.py", p, json.dumps({"source": "startup"}))
    assert "古い場所" in out and "/memops-init" in out, out
    before = snapshot(p)
    dry = run("init_project.py", p, "", "--dry-run")
    assert "【ドライラン】" in dry and "へ移した（git mv" in dry, dry
    assert snapshot(p) == before  # ドライランは何も変えない
    out = run("init_project.py", p)
    assert "へ移した（git mv" in out, out
    assert dry.splitlines()[1:-1] == out.splitlines()[1:], (dry, out)  # 本番と同じ結果を予告する
    new = p / ".claude/agent-memory/_memops"
    assert not old.exists()
    assert "自分の事実" in (new / "facts.md").read_text(encoding="utf-8")  # 上書きしない
    assert (new / "session-log/20260101-000000.md").exists()  # git 管理外も移る
    assert "agent-memory/_memops/facts.md" in subprocess.run(
        ["git", "status", "--short"], cwd=p, capture_output=True, text=True).stdout
    assert "文脈の復元" in run("session_start.py", p, json.dumps({"source": "startup"}))
    # 両方あるときは触らない
    (old).mkdir(parents=True)
    (old / "facts.md").write_text("x\n", encoding="utf-8")
    out = run("init_project.py", p)
    assert "両方がある" in out and (old / "facts.md").exists(), out


def check_entities_move(base):
    """0.4 の _memops/entities/ を /memops-init が _memops-entities/ へ移し、MEMORY.md の古い説明も直す。"""
    p = base / "ent-04"
    p.mkdir()
    git = lambda *a: subprocess.run(["git", *a], cwd=p, capture_output=True, text=True, check=True)
    git("init", "-q")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    run("init_project.py", p)
    mem, ent = p / ".claude/agent-memory/_memops", p / ".claude/agent-memory/_memops-entities"
    assert (ent / "example.md").exists() and not (mem / "entities").exists()
    shutil.move(str(ent), str(mem / "entities"))  # 0.4 の形に戻す
    idx = mem / "MEMORY.md"
    idx.write_text(idx.read_text(encoding="utf-8").replace(
        "正本は `.claude/agent-memory/_memops/`", "正本は `.claude/memories/`"), encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "v0.4")
    out = run("session_start.py", p, json.dumps({"source": "startup"}))
    assert "_memops-entities" in out and "/memops-init" in out, out
    out = run("init_project.py", p)
    assert "実体を" in out and "git mv" in out and "古い場所の説明を書き換えた" in out, out
    assert (ent / "example.md").exists() and not (mem / "entities").exists()
    assert ".claude/memories" not in idx.read_text(encoding="utf-8")
    assert "実体が古い場所" not in run("session_start.py", p, json.dumps({"source": "startup"}))
    r = run("recall.py", p, json.dumps({"prompt": "example を直して", "session_id": "e"}))
    assert "feedback-example" in r, r
    run("build_index.py", p)
    assert "../_memops-entities/example.md" in idx.read_text(encoding="utf-8")
    assert "問題 0 件" in run("build_index.py", p, "", "--check")


def check_render_report(base):
    """報告の原稿 → 単体の HTML。部品・エスケープ・コードの囲み・書き間違いのエラー。"""
    p = base / "report"
    p.mkdir()
    src = p / "r.md"
    src.write_text("""# 題

## 結果
<Tiles>
テスト | 6/6 | PASS
残り | 1 | WARN
</Tiles>

## 流れ
<Flow>
読む -> 集計 -> 書く
</Flow>

<Chart type="bar">
月, 売上, 前年
1月, 1200.5, 900
2月, -30, 1100
</Chart>

<Chart type="line" title="件数">
週, 件数
W1, 3
</Chart>

<Note kind="決定">
**Decimal** で扱う
</Note>

<Checklist>
[x] 実装
[ ] 確認
</Checklist>

| 例 | 値 |
|---|--:|
| `List<int>` | x < 3 |

- 箇条 <script>alert(1)</script>
  - 入れ子
- [良い](https://example.com) [悪い](javascript:alert(1))

```
<Chart type="bar">
変換しない
</Chart>
```
""", encoding="utf-8")
    out = run("render_report.py", p, "", str(src))
    assert "書き出した" in out, out
    h = (p / "r.html").read_text(encoding="utf-8")
    assert "<script" not in h.lower() and "default-src 'none'" in h
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h and "<code>List&lt;int&gt;</code>" in h and "x &lt; 3" in h
    assert 'href="https://example.com"' in h and 'href="javascript' not in h
    assert 'class="badge pass"' in h and 'class="badge warn"' in h
    assert h.count("<svg") == 3 and "<polyline" in h and "<strong>Decimal</strong>" in h
    assert "&lt;Chart type=&quot;bar&quot;&gt;" in h  # コードの囲みの中は変換しない
    assert '<nav class="toc">' in h and 'href="#結果"' in h
    assert "checked" in h and "<title>題</title>" in h
    # 書き間違いは行番号付きのエラーにし、書き出さない
    bad = {
        "<Note>\nx\n": "1: <Note> が閉じていない",
        "a\n<Chart type=\"pie\">\nm, v\na, 1\n</Chart>\n": "2: Chart の type",
        "<Chart>\nm, v\na, x\n</Chart>\n": "3: Chart の値が数値でない",
        "<Tiles size=\"2\">\na | 1\n</Tiles>\n": "1: Tiles に知らない属性",
        "<Tiles>\na | 1 | OK\n</Tiles>\n": "2: Tiles の 3 つ目",
        "<Note>\n<Tiles>\n</Tiles>\n</Note>\n": "2: <Note> の中に部品は入れられない",
        "</Flow>\n": "1: 対応する開きタグの無い",
        "```\nx\n": "1: コードの囲み",
    }
    for text, msg in bad.items():
        f = p / "bad.md"
        f.write_text(text, encoding="utf-8")
        (p / "bad.html").unlink() if (p / "bad.html").exists() else None
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, str(CORE / "render_report.py"), str(f)], env=env,
                           capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 1 and msg in r.stderr, (text, r.stderr)
        assert not (p / "bad.html").exists()
    # B: 動く部品。スクリプトは CSP のハッシュと一致し、原稿の写しはエスケープされる
    src2 = p / "b.md"
    src2.write_text("""# 動く
<Calc digits="2">
単価 = 1200.5
数量 = 3 [1..100]
合計 = round(単価 * 数量 * 1.1, 1)
ゼロ = 合計 / 0
半分 = round(2.5) + round(-2.5) * 10
誤差 = round(1.005, 2) * 1000
</Calc>

<Table sort filter>
| 名前 | 件数 |
|---|--:|
| a</textarea><script>x()</script> | 1 |
</Table>

<Checklist edit>
[ ] 確認
</Checklist>
""", encoding="utf-8")
    run("render_report.py", p, "", str(src2))
    h2 = (p / "b.html").read_text(encoding="utf-8")
    import base64
    import hashlib
    import re as _re
    body = _re.search(r"<script>(.*?)</script>", h2, _re.S).group(1)
    digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in h2 and h2.count("<script>") == 1
    assert "connect-src" not in h2 and "default-src 'none'" in h2  # 通信は default-src で禁じたまま
    assert "a&lt;/textarea&gt;&lt;script&gt;x()&lt;/script&gt;" in h2  # 原稿の写しも本文もエスケープ
    assert ">3,961.7</output>" in h2 and ">—</output>" in h2  # 初期値は Python で計算
    assert ">-27</output>" in h2  # .5 は 0 から遠い方へ（3 + -3*10）
    assert ">1,010</output>" in h2  # 1.005 は 2 進では 1.00499… だが、書いた値で四捨五入して 1.01
    assert 'type="range" min="1" max="100" step="1" value="3"' in h2 and 'data-line="4"' in h2
    assert 'class="tw it" data-sort data-filter' in h2 and 'id="export"' in h2 and 'data-name="b.md"' in h2
    assert '<input type="checkbox" data-line="18"' in h2
    bad2 = {
        "<Calc>\nx = y + 1\n</Calc>\n": "2: 式に知らない名前",
        "<Calc>\na = 1\nb = a +\n</Calc>\n": "3: 式の文法が違う",
        "<Calc>\na = 1\nb = pow(a, 2)\n</Calc>\n": "3: 使えない関数",
        "<Calc>\na = 5 [10..1]\n</Calc>\n": "2: 範囲は",
        "<Calc>\na = 1\na = 2\n</Calc>\n": "3: Calc の名前が重なっている",
        "<Calc>\na = 3 [0..10 2]\n</Calc>\n": "2: 刻み 2 では値 3 に止められない",
        "<Calc>\na = 1; alert(1)\n</Calc>\n": "2: 式に使えない文字",
        "<Table>\n| a |\n|---|\n</Table>\n": "1: Table には sort か filter",
        "<Table sort>\nただの文\n</Table>\n": "1: Table の中には Markdown の表",
        '<Table sort="1">\n| a |\n|---|\n</Table>\n': "1: Table の sort は値を書かない",
        "<Chart type>\nm, v\na, 1\n</Chart>\n": "1: Chart の type は値を書く",
    }
    for text, msg in bad2.items():
        f = p / "bad.md"
        f.write_text(text, encoding="utf-8")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, str(CORE / "render_report.py"), str(f)], env=env,
                           capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 1 and msg in r.stderr, (text, r.stderr)
    # --check は書き出さない。-o で出力先を選べる
    (p / "r.html").unlink()
    assert "OK" in run("render_report.py", p, "", "--check", str(src)) and not (p / "r.html").exists()
    run("render_report.py", p, "", str(src), "-o", str(p / "x.html"))
    assert (p / "x.html").exists()


def main():
    with tempfile.TemporaryDirectory() as d:
        proj = Path(d) / "proj"
        proj.mkdir()
        # memops を入れていないプロジェクトでは何もしない
        assert run("session_start.py", proj, '{"source":"startup"}') == ""
        assert run("recall.py", proj, '{"prompt":"example"}') == ""
        run("precompact.py", proj, "{}")
        assert not (proj / ".claude").exists()
        empty = Path(d) / "empty-path"
        empty.mkdir()
        # Python が無くても、memops を使っていないプロジェクトでは何も出さない
        assert all(o == "" for o in runner_without_python(proj, empty))

        dry = run("init_project.py", proj, "", "--dry-run")
        assert "【ドライラン】" in dry and "AGENTS.md" in dry and not any(proj.iterdir()), dry
        out = run("init_project.py", proj)
        assert (proj / "AGENTS.md").exists() and "@AGENTS.md" in (proj / "CLAUDE.md").read_text(encoding="utf-8")
        assert "問題 0 件" in run("build_index.py", proj, "", "--check")
        run("build_index.py", proj)
        assert "feedback-example" in (proj / ".claude/agent-memory/_memops/MEMORY.md").read_text(encoding="utf-8")

        # Python が無いと、memops を使うプロジェクトでは SessionStart が文脈へ知らせる
        for o in runner_without_python(proj, empty):
            assert "Python 3.7" in o and ".claude/agent-memory/_memops" in o
        s = run("session_start.py", proj, '{"source":"startup"}')
        assert "既知の事実" in s and "作業中のメモ" in s
        c = run("session_start.py", proj, '{"source":"clear"}')  # /clear の後は facts.md だけ
        assert "既知の事実" in c and "/clear の直後" in c
        assert "作業中のメモ" not in c and "メモリー索引" not in c and "/sleep" not in c
        r = run("recall.py", proj, json.dumps({"prompt": "example を直して", "session_id": "x"}))
        assert "feedback-example" in r
        assert run("recall.py", proj, json.dumps({"prompt": "example を直して", "session_id": "x"})) == ""  # 同じセッションでは 1 回だけ
        assert run("recall.py", proj, json.dumps({"prompt": "関係ない話", "session_id": "y"})) == ""

        en = transcript(d, "This reply is written entirely in English and should be blocked by the guard.")
        ja = transcript(d + "/..", "この返答は日本語なので通る。This has some English too.")
        assert run("reply_lang.py", proj, json.dumps({"transcript_path": en})) == ""  # 既定はオフ
        (proj / ".claude/memops.json").write_text('{"reply_lang_guard": true}', encoding="utf-8")
        assert json.loads(run("reply_lang.py", proj, json.dumps({"transcript_path": en})))["decision"] == "block"
        assert run("reply_lang.py", proj, json.dumps({"transcript_path": ja})) == ""
        assert run("reply_lang.py", proj, json.dumps({"transcript_path": en, "stop_hook_active": True})) == ""

        # task_remote: 既定（auto）では止めない。local ではリモートに触る操作だけ止める
        def guard(tool, command=""):
            out = run("remote_guard.py", proj, json.dumps({"tool_name": tool, "tool_input": {"command": command}}))
            return out and json.loads(out)["hookSpecificOutput"]["permissionDecision"]
        assert guard("Bash", "git push") == ""
        cfg = proj / ".claude/memops.json"
        cfg.write_text('{"task_remote": "local"}', encoding="utf-8")
        for c in ("git push origin x", "cd a && git -C b fetch", "gh pr list", "& \"C:/Git/bin/git.exe\" pull",
                  "GIT_TRACE=1 git ls-remote", "git remote update"):
            assert guard("Bash", c) == "deny", c
        assert guard("PowerShell", "git pull") == "deny"
        assert guard("mcp__github__create_issue") == "deny"
        for c in ("git status", "git commit -m 'push later'", "echo gh", "git remote -v", "git log --oneline"):
            assert guard("Bash", c) == "", c
        assert guard("Read") == ""
        cfg.write_text("{broken", encoding="utf-8")
        assert guard("Bash", "git push") == ""  # 壊れた設定では止めない（既定の auto）
        cfg.write_text('{"reply_lang_guard": true}', encoding="utf-8")

        p = run("precompact.py", proj, json.dumps({"transcript_path": en, "trigger": "manual"}))
        assert p.startswith("saved: .claude/agent-memory/_memops/session-log/")
        # スキル本文（isMeta）はユーザー発言として保存しない。Stop フックも本文を区切りにしない
        meta = Path(d) / "meta.jsonl"
        rows = [{"type": "user", "message": {"content": "本当の質問"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "This English part comes before the skill body and must still be judged."}]}},
                {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": "Base directory for this skill: X\n# /handoff"}]}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}]
        meta.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
        p = run("precompact.py", proj, json.dumps({"transcript_path": str(meta)}))
        log = (proj / ".claude/agent-memory/_memops/session-log" / p.split()[1].split("/")[-1]).read_text(encoding="utf-8")
        assert "本当の質問" in log and "Base directory for this skill" not in log
        assert json.loads(run("reply_lang.py", proj, json.dumps({"transcript_path": str(meta)})))["decision"] == "block"

        check_init_merge(Path(d) / "mid")
        check_init_rerun(Path(d))
        check_init_edge(Path(d))
        check_activation(Path(d))
        check_migrate(Path(d))
        check_entities_move(Path(d))
        check_render_report(Path(d))
    print("OK: all memops core checks passed")


if __name__ == "__main__":
    main()
