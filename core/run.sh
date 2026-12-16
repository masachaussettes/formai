#!/usr/bin/env sh
# Run a memops core script with the first working Python 3.7+.
# usage: run.sh <script.py> [args...]
DIR="$(cd "$(dirname "$0")" && pwd)"
S="$1"; shift
for PY in "python3" "python" "py -3"; do
  if $PY -c "import sys; sys.exit(0 if sys.version_info >= (3, 7) else 1)" >/dev/null 2>&1; then
    exec $PY "$DIR/$S" "$@"
  fi
done
echo "memops: Python 3.7+ not found" >&2
# SessionStart だけは、memops を使うプロジェクトなら文脈へ知らせる（標準エラーは誰にも見えないため）
if [ "$S" = "session_start.py" ] && [ -f "${CLAUDE_PROJECT_DIR:-.}/.claude/memops.json" ]; then
  echo "memops: Python 3.7+ が見つからないため、記憶（.claude/agent-memory/_memops/）を復元できなかった。ユーザーに、Python 3.7 以上を入れて Claude Code を再起動するよう伝えること。"
fi
exit 0
