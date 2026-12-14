"""memops core の自己テスト（標準ライブラリのみ）。  python tests/test_core.py"""
import json
import os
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


def main():
    with tempfile.TemporaryDirectory() as d:
        proj = Path(d) / "proj"
        proj.mkdir()
        # memops を入れていないプロジェクトでは何もしない
        assert run("session_start.py", proj, '{"source":"startup"}') == ""
        assert run("recall.py", proj, '{"prompt":"example"}') == ""
        run("precompact.py", proj, "{}")
        assert not (proj / ".claude").exists()

        out = run("init_project.py", proj)
        assert (proj / "AGENTS.md").exists() and (proj / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
        assert "問題 0 件" in run("build_index.py", proj, "", "--check")
        run("build_index.py", proj)
        assert "feedback-example" in (proj / ".claude/memories/MEMORY.md").read_text(encoding="utf-8")

        s = run("session_start.py", proj, '{"source":"startup"}')
        assert "既知の事実" in s and "作業中のメモ" in s
        cj = json.loads(run("session_start.py", proj, '{"source":"clear"}'))  # /clear の後は JSON で facts.md だけ
        assert cj["hookSpecificOutput"]["hookEventName"] == "SessionStart"
        c = cj["hookSpecificOutput"]["additionalContext"]
        assert "既知の事実" in c and "/clear の直後" in c
        assert "作業中のメモ" not in c and "メモリー索引" not in c and "/sleep" not in c
        cfg = proj / ".claude/memops.json"
        saved = cfg.read_text(encoding="utf-8")
        cfg.write_text('{"clear_output": "text"}', encoding="utf-8")
        t = run("session_start.py", proj, '{"source":"clear"}')  # 検証用: 素の標準出力
        assert t.startswith("# 文脈の復元") and "/clear の直後" in t and "作業中のメモ" not in t
        cfg.write_text(saved, encoding="utf-8")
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

        p = run("precompact.py", proj, json.dumps({"transcript_path": en, "trigger": "manual"}))
        assert p.startswith("saved: .claude/memories/session-log/")
        # スキル本文（isMeta）はユーザー発言として保存しない。Stop フックも本文を区切りにしない
        meta = Path(d) / "meta.jsonl"
        rows = [{"type": "user", "message": {"content": "本当の質問"}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "This English part comes before the skill body and must still be judged."}]}},
                {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": "Base directory for this skill: X\n# /handoff"}]}},
                {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}]
        meta.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
        p = run("precompact.py", proj, json.dumps({"transcript_path": str(meta)}))
        log = (proj / ".claude/memories/session-log" / p.split()[1].split("/")[-1]).read_text(encoding="utf-8")
        assert "本当の質問" in log and "Base directory for this skill" not in log
        assert json.loads(run("reply_lang.py", proj, json.dumps({"transcript_path": str(meta)})))["decision"] == "block"

        (proj / "AGENTS.md").write_text("# mine\n", encoding="utf-8")
        out = run("init_project.py", proj)
        assert (proj / "AGENTS.md").read_text(encoding="utf-8") == "# mine\n"  # 上書きしない
        assert (proj / "AGENTS.md.memops-new").exists()
    print("OK: all memops core checks passed")


if __name__ == "__main__":
    main()
