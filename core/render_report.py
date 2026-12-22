"""報告の原稿（Markdown ＋ 部品のタグ）を、単体で開ける HTML に変換する。

  run render_report.py 原稿.md [-o 出力.html]   # 省略時は同じ名前の .html
  run render_report.py --check 原稿.md          # 書き間違いだけを調べる（書き出さない）

原稿の書き方:
- 本文は Markdown（見出し #〜####・段落・箇条書き - / 1.・表・コードの囲み ```・引用 >・区切り ---・
  `コード`・**太字**・*斜体*・[文字](URL)）。生の HTML は使えず、そのまま文字として表示する。
- 部品は、行の頭に置いた決まった名前のタグで囲む。中は行ごとの短い書き方。
    <Tiles>        ラベル | 値 | PASS・FAIL・WARN（3 つ目は省略可）
    <Flow>         箱 -> 箱 -> 箱（1 行が 1 本の流れ）
    <Chart type="bar|line">  1 行目が見出し、2 行目から「ラベル, 数値, 数値…」
    <Note kind="注意|決定|訂正|メモ">  本文（Markdown の行内の書き方が使える）
    <Checklist>    [x] 済んだこと / [ ] まだのこと（表示だけ。<Checklist edit> で画面から変えられる）
  画面で操作できる部品（動く部品）:
    <Calc title="…" digits="小数の桁（既定 4）">
      名前 = 数値                 入力欄
      名前 = 数値 [最小..最大 刻み]  スライダー（刻みは省略可）
      名前 = 式                   結果（四則演算・かっこ・round(値, 桁)・min・max。前の行の名前だけ使える）
                                  round は書いた 10 進の値で四捨五入（.5 は 0 から遠い方へ。Decimal の ROUND_HALF_UP と同じ）。
                                  それ以外の計算は 2 進の小数（float）なので、ごく小さい誤差が出ることがある
    <Table sort filter>  Markdown の表を囲む。sort で見出しを押すと並べ替え、filter で文字の絞り込み
  閉じタグ </名前> も行の頭に置く。コードの囲みの中のタグは変換しない。
- 見出し（## と ###）が 2 つ以上あれば、目次を自動で付ける。

出力は CSP で外部への通信と外部の読み込みを禁じる。動く部品を使わなければ JavaScript を含まない。
動く部品を使うと、memops の決まったスクリプトだけを入れ、CSP はそのハッシュだけを許す（原稿からスクリプトは入れられない）。
画面で変えたチェック・入力値は「原稿を書き出す」で反映済みの .md としてダウンロードされる。原稿と置き換えて変換し直す。
書き間違い（閉じ忘れ・知らない属性・数値でない値など）は「原稿:行: 内容」で知らせ、書き出さない。
"""
import base64
from decimal import ROUND_HALF_UP, Decimal
import hashlib
import html
import math
import re
import sys
from pathlib import Path

COMPONENTS = {
    "Tiles": set(),
    "Flow": set(),
    "Chart": {"type", "title"},
    "Note": {"kind"},
    "Checklist": {"edit"},
    "Calc": {"digits", "title"},
    "Table": {"sort", "filter"},
}
FLAGS = {"edit", "sort", "filter"}  # 値を書かない属性
OPEN = re.compile(r"^<(" + "|".join(COMPONENTS) + r")((?:\s+[a-z]+(?:=\"[^\"]*\")?)*)\s*>\s*$")
CLOSE = re.compile(r"^</(" + "|".join(COMPONENTS) + r")>\s*$")
ATTR = re.compile(r'([a-z]+)(?:="([^"]*)")?')
JS_USED = []  # 動く部品を使ったら印を入れる（convert のたびに空にする）
NOTE_KINDS = {"注意": "warn", "決定": "decide", "訂正": "fix", "メモ": "memo"}
STATUS = {"PASS", "FAIL", "WARN"}


class ReportError(Exception):
    def __init__(self, line, msg):
        super().__init__(f"{line}: {msg}")
        self.line, self.msg = line, msg


def esc(s):
    return html.escape(s, quote=True)


def inline(text):
    """行内の Markdown。先に全体をエスケープし、記号だけを置き換える。"""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for p in parts:
        if len(p) > 1 and p.startswith("`") and p.endswith("`"):
            out.append(f"<code>{esc(p[1:-1])}</code>")
            continue
        s = esc(p)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)

        def link(m):
            label, url = m.group(1), html.unescape(m.group(2))
            if not re.match(r"^(https?://|#|\.{0,2}/|[\w.-]+(/|$|#))", url) or url.lower().startswith("javascript:"):
                return m.group(0)
            return f'<a href="{esc(url)}">{label}</a>'
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
        out.append(s)
    return "".join(out)


def text_width(s, size=14):
    """SVG の文字幅の見積もり（全角は 1 文字、半角は 0.6 文字）。"""
    return sum(size if ord(c) > 0x2E7F else size * 0.6 for c in s)


# ---------- 部品 ----------

def tiles(rows, attrs, start):
    cells = []
    for i, line in rows:
        f = [x.strip() for x in line.split("|")]
        if len(f) < 2 or len(f) > 3 or not f[0]:
            raise ReportError(i, "Tiles の行は「ラベル | 値 | PASS・FAIL・WARN（省略可）」")
        st = f[2].upper() if len(f) == 3 and f[2] else ""
        if st and st not in STATUS:
            raise ReportError(i, f"Tiles の 3 つ目は PASS・FAIL・WARN のどれか（'{f[2]}'）")
        badge = f'<span class="badge {st.lower()}">{st}</span>' if st else ""
        cells.append(f'<div class="tile"><div class="tl">{inline(f[0])}</div>'
                     f'<div class="tv">{inline(f[1])}{badge}</div></div>')
    if not cells:
        raise ReportError(start, "Tiles が空")
    return f'<div class="tiles">{"".join(cells)}</div>'


def flow(rows, attrs, start):
    lines = []
    for i, line in rows:
        nodes = [x.strip() for x in line.split("->")]
        if len(nodes) < 1 or any(not n for n in nodes):
            raise ReportError(i, "Flow の行は「箱 -> 箱 -> 箱」（空の箱は書けない）")
        lines.append(nodes)
    if not lines:
        raise ReportError(start, "Flow が空")
    pad, gap, h, rowgap = 12, 36, 40, 20
    width, y, out = 0, 4, []
    for nodes in lines:
        x = 4
        for k, n in enumerate(nodes):
            w = text_width(n) + pad * 2
            out.append(f'<rect x="{x:.0f}" y="{y}" width="{w:.0f}" height="{h}" rx="6" class="box"/>'
                       f'<text x="{x + w / 2:.0f}" y="{y + h / 2 + 5}" text-anchor="middle">{esc(n)}</text>')
            x += w
            if k < len(nodes) - 1:
                out.append(f'<line x1="{x + 4:.0f}" y1="{y + h / 2}" x2="{x + gap - 6:.0f}" y2="{y + h / 2}" '
                           f'class="arrow" marker-end="url(#ah{start})"/>')
                x += gap
        width = max(width, x + 4)
        y += h + rowgap
    height = y - rowgap + 4
    return (f'<figure class="fig"><svg viewBox="0 0 {width:.0f} {height}" width="{width:.0f}" role="img" '
            f'aria-label="流れ図"><defs><marker id="ah{start}" viewBox="0 0 10 10" refX="9" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" class="ahead"/>'
            f'</marker></defs>{"".join(out)}</svg></figure>')


def nice_max(v):
    if v <= 0:
        return 1
    e = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * e:
            return m * e
    return 10 * e


def fmt(v):
    return f"{v:,.0f}" if float(v).is_integer() else f"{v:,.2f}".rstrip("0").rstrip(".")


def chart(rows, attrs, start):
    kind = attrs.get("type", "bar")
    if kind not in ("bar", "line"):
        raise ReportError(start, f'Chart の type は "bar" か "line"（"{kind}"）')
    if len(rows) < 2:
        raise ReportError(start, "Chart には見出しの行と、1 行以上のデータが要る")
    head = [x.strip() for x in rows[0][1].split(",")]
    if len(head) < 2:
        raise ReportError(rows[0][0], "Chart の見出しは「ラベル, 系列名, …」")
    labels, series = [], [[] for _ in head[1:]]
    for i, line in rows[1:]:
        f = [x.strip() for x in line.split(",")]
        if len(f) != len(head):
            raise ReportError(i, f"Chart の列の数が見出し（{len(head)} 列）と違う")
        labels.append(f[0])
        for k, v in enumerate(f[1:]):
            try:
                series[k].append(float(v.replace("_", "")))
            except ValueError:
                raise ReportError(i, f"Chart の値が数値でない（'{v}'）")
    lo = min(0.0, min(min(s) for s in series))
    hi = nice_max(max(max(s) for s in series))
    W, H, L, R, T, B = 640, 300, 64, 16, 16, 40
    pw, ph = W - L - R, H - T - B
    sy = lambda v: T + ph - (v - lo) / (hi - lo) * ph  # noqa: E731
    out = []
    for t in range(5):
        v = lo + (hi - lo) * t / 4
        y = sy(v)
        out.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W - R}" y2="{y:.1f}" class="grid"/>'
                   f'<text x="{L - 6}" y="{y + 4:.1f}" text-anchor="end" class="ax">{fmt(v)}</text>')
    n, ns = len(labels), len(series)
    band = pw / n
    for j, lab in enumerate(labels):
        out.append(f'<text x="{L + band * (j + 0.5):.1f}" y="{H - B + 18}" text-anchor="middle" class="ax">'
                   f'{esc(lab)}</text>')
    for k, s in enumerate(series):
        cls = f"s{k % 6}"
        if kind == "bar":
            bw = band * 0.7 / ns
            for j, v in enumerate(s):
                x = L + band * j + band * 0.15 + bw * k
                y0, y1 = sy(max(v, 0)), sy(min(v, 0))
                out.append(f'<rect x="{x:.1f}" y="{y0:.1f}" width="{bw - 2:.1f}" height="{max(y1 - y0, 0.5):.1f}" '
                           f'class="{cls}"><title>{esc(labels[j])}: {fmt(v)}</title></rect>')
        else:
            pts = " ".join(f"{L + band * (j + 0.5):.1f},{sy(v):.1f}" for j, v in enumerate(s))
            out.append(f'<polyline points="{pts}" class="line {cls}"/>')
            for j, v in enumerate(s):
                out.append(f'<circle cx="{L + band * (j + 0.5):.1f}" cy="{sy(v):.1f}" r="3.5" class="{cls}">'
                           f'<title>{esc(labels[j])}: {fmt(v)}</title></circle>')
    legend = ""
    if ns > 1:
        legend = '<div class="legend">' + "".join(
            f'<span><i class="s{k % 6}"></i>{esc(name)}</span>' for k, name in enumerate(head[1:])) + "</div>"
    title = attrs.get("title") or (head[1] if ns == 1 else "")
    cap = f"<figcaption>{esc(title)}</figcaption>" if title else ""
    return (f'<figure class="fig chart">{cap}{legend}<svg viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{esc(title or "グラフ")}">{"".join(out)}</svg></figure>')


def note(rows, attrs, start):
    kind = attrs.get("kind", "メモ")
    if kind not in NOTE_KINDS:
        raise ReportError(start, f"Note の kind は {'・'.join(NOTE_KINDS)} のどれか（'{kind}'）")
    body = "".join(f"<p>{inline(line)}</p>" for _, line in rows if line.strip())
    return f'<aside class="note {NOTE_KINDS[kind]}"><div class="nk">{esc(kind)}</div>{body}</aside>'


def checklist(rows, attrs, start):
    items = []
    for i, line in rows:
        m = re.match(r"^\s*\[([ xX])\]\s+(.+)$", line)
        if not m:
            raise ReportError(i, "Checklist の行は「[x] 済んだこと」か「[ ] まだのこと」")
        done = m.group(1) != " "
        box = (f'<input type="checkbox" data-line="{i}"' if "edit" in attrs else '<input type="checkbox" disabled')
        items.append(f'<li class="{"done" if done else ""}"><label>{box}'
                     f'{" checked" if done else ""}> {inline(m.group(2))}</label></li>')
    if not items:
        raise ReportError(start, "Checklist が空")
    if "edit" in attrs:
        JS_USED.append("Checklist")
    return f'<ul class="checklist{" edit" if "edit" in attrs else ""}">{"".join(items)}</ul>'


# ---------- 計算欄（式は四則演算・かっこ・round/min/max だけ。eval は使わない） ----------

TOKEN = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([^\W\d]\w*)|([-+*/(),]))")
FUNCS = {"round", "min", "max"}


def tokens(expr, line):
    out, pos, expr = [], 0, expr.rstrip()
    while pos < len(expr):
        m = TOKEN.match(expr, pos)
        if not m or m.end() == pos:
            raise ReportError(line, f"式に使えない文字がある: '{expr[pos:].strip()[:10]}'")
        num, name, op = m.groups()
        out.append(("n", float(num)) if num else ("v", name) if name else ("o", op))
        pos = m.end()
    return out


def evaluate(expr, env, line):
    """式を計算する（JavaScript 側も同じ文法）。知らない名前・文法の誤りは ReportError。"""
    toks, k = tokens(expr, line), [0]

    def peek():
        return toks[k[0]] if k[0] < len(toks) else ("", "")

    def take(v=None):
        t = peek()
        if v is not None and t[1] != v:
            raise ReportError(line, f"式の文法が違う（'{v}' が要る）: {expr}")
        k[0] += 1
        return t

    def primary():
        t = take()
        if t[0] == "n":
            return t[1]
        if t[0] == "v":
            if peek()[1] == "(":
                if t[1] not in FUNCS:
                    raise ReportError(line, f"使えない関数: {t[1]}（round・min・max だけ）")
                take("(")
                args = [expr_()]
                while peek()[1] == ",":
                    take(",")
                    args.append(expr_())
                take(")")
                if t[1] == "round":
                    if len(args) > 2:
                        raise ReportError(line, "round は round(値) か round(値, 桁)")
                    d = int(args[1]) if len(args) == 2 else 0
                    return round_half_up(args[0], d)
                return (min if t[1] == "min" else max)(args)
            if t[1] not in env:
                raise ReportError(line, f"式に知らない名前がある: {t[1]}（前の行で決めた名前だけ使える）")
            return env[t[1]]
        if t[1] == "(":
            v = expr_()
            take(")")
            return v
        raise ReportError(line, f"式の文法が違う: {expr}")

    def unary():
        if peek()[1] == "-":
            take()
            return -unary()
        return primary()

    def term():
        v = unary()
        while peek()[1] in ("*", "/"):
            op, r = take()[1], unary()
            v = v * r if op == "*" else (v / r if r != 0 else float("nan"))
        return v

    def expr_():
        v = term()
        while peek()[1] in ("+", "-"):
            op, r = take()[1], term()
            v = v + r if op == "+" else v - r
        return v

    if not toks:
        raise ReportError(line, "式が空")
    v = expr_()
    if k[0] != len(toks):
        raise ReportError(line, f"式の文法が違う（余分なもの）: {expr}")
    return v


def round_half_up(v, d):
    """書いた 10 進の値で四捨五入（.5 は 0 から遠い方へ。Decimal の ROUND_HALF_UP と同じ）。
    1.005 → 1.01 のように、2 進の誤差で切り捨てにならない。JavaScript 側も同じ方法。"""
    if not isfinite(v):
        return v
    q = Decimal(1).scaleb(-d)
    return float(Decimal(repr(v)).quantize(q, rounding=ROUND_HALF_UP))


def isfinite(v):
    return v == v and v not in (float("inf"), float("-inf"))


def calc(rows, attrs, start):
    try:
        digits = int(attrs.get("digits", "4"))
    except ValueError:
        raise ReportError(start, "Calc の digits は 0 以上の整数")
    env, parts = {}, []
    for i, line in rows:
        m = re.match(r"^\s*([^\W\d]\w*)\s*=\s*(.+?)\s*$", line)
        if not m:
            raise ReportError(i, "Calc の行は「名前 = 数値」「名前 = 数値 [最小..最大]」「名前 = 式」")
        name, rhs = m.groups()
        if name in env or name in FUNCS:
            raise ReportError(i, f"Calc の名前が重なっている・使えない: {name}")
        rm = re.match(r"^(-?\d+(?:\.\d+)?)(?:\s*\[\s*(-?\d+(?:\.\d+)?)\s*\.\.\s*(-?\d+(?:\.\d+)?)(?:\s+(\d+(?:\.\d+)?))?\s*\])?$", rhs)
        lab = f'<span class="cl">{esc(name)}</span>'
        if rm:
            v = float(rm.group(1))
            env[name] = v
            if rm.group(2) is not None:
                lo, hi = float(rm.group(2)), float(rm.group(3))
                if not lo < hi or not lo <= v <= hi:
                    raise ReportError(i, f"範囲は「最小 < 最大」で、値がその中にあること: {rhs}")
                # 刻みの既定は、書いた値の小数の桁に合わせる（合わないとブラウザーが値を丸めてしまう）
                places = max(len(x.split(".")[1]) if "." in x else 0 for x in rm.group(1, 2, 3))
                step = rm.group(4) or ("1" if places == 0 else "0." + "0" * (places - 1) + "1")
                ds, dv = Decimal(step), Decimal(rm.group(1)) - Decimal(rm.group(2))
                if ds <= 0 or dv % ds != 0:
                    raise ReportError(i, f"刻み {step} では値 {rm.group(1)} に止められない（最小 {rm.group(2)} から刻みの倍数にする）")
                parts.append(f'<label class="ci">{lab}<input type="range" min="{rm.group(2)}" max="{rm.group(3)}" '
                             f'step="{esc(step)}" value="{rm.group(1)}" data-name="{esc(name)}" data-line="{i}">'
                             f'<output class="cv">{fmt_n(v, digits)}</output></label>')
            else:
                parts.append(f'<label class="ci">{lab}<input type="number" step="any" value="{rm.group(1)}" '
                             f'data-name="{esc(name)}" data-line="{i}"></label>')
        else:
            v = evaluate(rhs, env, i)
            env[name] = v
            parts.append(f'<div class="co">{lab}<output data-name="{esc(name)}" data-expr="{esc(rhs)}">'
                         f'{fmt_n(v, digits)}</output></div>')
    if not parts:
        raise ReportError(start, "Calc が空")
    JS_USED.append("Calc")
    cap = f'<div class="ct">{esc(attrs["title"])}</div>' if attrs.get("title") else ""
    return f'<div class="calc" data-digits="{digits}">{cap}{"".join(parts)}</div>'


def fmt_n(v, digits):
    if not isfinite(v):
        return "—"
    s = f"{v:,.{digits}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def table(rows, attrs, start):
    lines = [line for _, line in rows]
    if len(lines) < 2 or not re.match(r"^\s*\|?\s*:?-{2,}", lines[1]):
        raise ReportError(start, "Table の中には Markdown の表（見出しの行と区切りの行 |---|）を書く")
    html_, used = table_html(lines, 0)
    if used != len(lines):
        raise ReportError(rows[used][0], "Table の中には表だけを書く")
    flags = [f for f in ("sort", "filter") if f in attrs]
    if not flags:
        raise ReportError(start, "Table には sort か filter（または両方）を付ける")
    JS_USED.append("Table")
    return html_.replace('<div class="tw">', f'<div class="tw it" data-{" data-".join(flags)}>', 1)


def table_html(lines, i):
    """lines[i] から始まる Markdown の表を HTML にする。(HTML, 次の行の位置) を返す。"""
    cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]  # noqa: E731
    head = cells(lines[i])
    aligns = []
    for c in cells(lines[i + 1]):
        aligns.append("right" if c.endswith(":") and not c.startswith(":") else
                      "center" if c.startswith(":") and c.endswith(":") else "")
    al = lambda k: f' style="text-align:{aligns[k]}"' if k < len(aligns) and aligns[k] else ""  # noqa: E731
    rows = []
    i += 2
    while i < len(lines) and lines[i].strip().startswith("|"):
        r = cells(lines[i])
        rows.append("<tr>" + "".join(f"<td{al(k)}>{inline(c)}</td>" for k, c in enumerate(r)) + "</tr>")
        i += 1
    return ('<div class="tw"><table><thead><tr>' +
            "".join(f"<th{al(k)}>{inline(c)}</th>" for k, c in enumerate(head)) +
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"), i


RENDER = {"Tiles": tiles, "Flow": flow, "Chart": chart, "Note": note, "Checklist": checklist,
          "Calc": calc, "Table": table}


# ---------- Markdown ----------

def slug(text, used):
    base = re.sub(r"[^\w\u3040-\u30ff\u3400-\u9fff-]+", "-", text).strip("-").lower() or "s"
    s, n = base, 1
    while s in used:
        n += 1
        s = f"{base}-{n}"
    used.add(s)
    return s


def convert(src):
    """原稿の文字列 → (題名, 本文の HTML, 目次の [(深さ, id, 見出し)], 動く部品を使ったか)。"""
    JS_USED.clear()
    lines = src.replace("\r\n", "\n").split("\n")
    out, toc, used, title = [], [], set(), ""
    para, i = [], 0

    def flush():
        if para:
            out.append("<p>" + "<br>".join(inline(x) for x in para) + "</p>")
            para.clear()

    while i < len(lines):
        line, no = lines[i], i + 1
        s = line.strip()
        if s.startswith("```"):
            flush()
            lang = s[3:].strip()
            body, i = [], i + 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                body.append(lines[i])
                i += 1
            if i >= len(lines):
                raise ReportError(no, "コードの囲み ``` が閉じていない")
            cls = f' class="lang-{esc(lang)}"' if lang else ""
            out.append(f"<pre><code{cls}>{esc(chr(10).join(body))}</code></pre>")
            i += 1
            continue
        m = OPEN.match(line)
        if m:
            flush()
            name, attrs = m.group(1), dict(ATTR.findall(m.group(2)))
            bad = set(attrs) - COMPONENTS[name]
            if bad:
                raise ReportError(no, f"{name} に知らない属性がある: {', '.join(sorted(bad))}")
            for a, v in attrs.items():
                if (a in FLAGS) != (v == "" and f'{a}="' not in m.group(2)):
                    raise ReportError(no, f"{name} の {a} は" + ("値を書かない（例: <Table sort>）" if a in FLAGS
                                                                else f'値を書く（例: {a}="…"）'))
            rows, i = [], i + 1
            while i < len(lines) and not CLOSE.match(lines[i]):
                if OPEN.match(lines[i]):
                    raise ReportError(i + 1, f"<{name}> の中に部品は入れられない（{no} 行目の <{name}> が閉じていない）")
                if lines[i].strip():
                    rows.append((i + 1, lines[i]))
                i += 1
            if i >= len(lines):
                raise ReportError(no, f"<{name}> が閉じていない（</{name}> が無い）")
            if CLOSE.match(lines[i]).group(1) != name:
                raise ReportError(i + 1, f"<{name}>（{no} 行目）を </{CLOSE.match(lines[i]).group(1)}> で閉じている")
            out.append(RENDER[name](rows, attrs, no))
            i += 1
            continue
        if CLOSE.match(line):
            raise ReportError(no, f"対応する開きタグの無い {s}")
        h = re.match(r"^(#{1,4})\s+(.+?)\s*#*\s*$", line)
        if h:
            flush()
            d, text = len(h.group(1)), h.group(2)
            if d == 1 and not title:
                title = text
                out.append(f"<h1>{inline(text)}</h1>")
            else:
                sid = slug(text, used)
                out.append(f'<h{d} id="{sid}">{inline(text)}</h{d}>')
                if d in (2, 3):
                    toc.append((d, sid, text))
            i += 1
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            flush()
            t, i = table_html(lines, i)
            out.append(t)
            continue
        lm = re.match(r"^(\s*)([-*]|\d+[.)])\s+(.*)$", line)
        if lm:
            flush()
            ordered = lm.group(2)[0].isdigit()
            tag = "ol" if ordered else "ul"
            items = []
            while i < len(lines):
                lm = re.match(r"^(\s*)([-*]|\d+[.)])\s+(.*)$", lines[i])
                if lm and (lm.group(2)[0].isdigit()) == ordered:
                    depth = len(lm.group(1).replace("\t", "  ")) // 2
                    items.append([depth, lm.group(3)])
                    i += 1
                elif items and lines[i].startswith("  ") and lines[i].strip():
                    items[-1][1] += " " + lines[i].strip()  # 続きの行
                    i += 1
                else:
                    break
            out.append(render_list(items, tag))
            continue
        if s.startswith(">"):
            flush()
            q = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + "<br>".join(inline(x) for x in q) + "</blockquote>")
            continue
        if not s:
            flush()
        else:
            para.append(s)
        i += 1
    flush()
    return title, "\n".join(out), toc, bool(JS_USED)


def render_list(items, tag):
    html_, depth = [f"<{tag}>"], 0
    for k, (d, text) in enumerate(items):
        d = min(d, depth + 1)
        while d > depth:
            html_.append(f"<{tag}>")
            depth += 1
        while d < depth:
            html_.append(f"</li></{tag}>")
            depth -= 1
        if k and html_[-1] != f"<{tag}>":
            html_.append("</li>")
        html_.append(f"<li>{inline(text)}")
    html_.append("</li>")
    while depth > 0:
        html_.append(f"</{tag}></li>")
        depth -= 1
    html_.append(f"</{tag}>")
    return "".join(html_)


CSS = """
:root{--bg:#fff;--fg:#1f2328;--mut:#59636e;--line:#d1d9e0;--card:#f6f8fa;--acc:#0969da;
--pass:#1a7f37;--fail:#cf222e;--warn:#9a6700;
--s0:#2f6fdc;--s1:#e07b39;--s2:#3a9e6f;--s3:#a65fd1;--s4:#c9a227;--s5:#d6457a}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--mut:#9198a1;--line:#3d444d;--card:#161b22;
--acc:#4493f8;--pass:#3fb950;--fail:#f85149;--warn:#d29922;
--s0:#5b8def;--s1:#f0954f;--s2:#4cc38a;--s3:#c084fc;--s4:#e3c04a;--s5:#f06c9b}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.7 system-ui,-apple-system,"Segoe UI","Hiragino Sans",
"Yu Gothic UI",Meiryo,sans-serif}
main{max-width:960px;margin:0 auto;padding:32px 24px 64px}
h1{font-size:1.8em;line-height:1.3;margin:0 0 .6em}h2{font-size:1.35em;border-bottom:1px solid var(--line);
padding-bottom:.2em;margin-top:2em}h3{font-size:1.12em;margin-top:1.6em}h4{font-size:1em}
a{color:var(--acc)}code{font:.9em ui-monospace,SFMono-Regular,Consolas,monospace;background:var(--card);
padding:.1em .35em;border-radius:4px}
pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 14px;overflow:auto}
pre code{background:none;padding:0}
blockquote{margin:1em 0;padding:.2em 1em;border-left:4px solid var(--line);color:var(--mut)}
hr{border:0;border-top:1px solid var(--line);margin:2em 0}
.tw{overflow-x:auto}table{border-collapse:collapse;margin:1em 0;min-width:50%}
th,td{border:1px solid var(--line);padding:6px 10px;text-align:left;vertical-align:top}th{background:var(--card)}
nav.toc{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 18px;margin:0 0 1.5em}
nav.toc ul{margin:.2em 0;padding-left:1.2em}nav.toc .d3{margin-left:1.4em;list-style:circle;font-size:.95em}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:1.2em 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.tl{color:var(--mut);font-size:.85em}.tv{font-size:1.5em;font-weight:650;line-height:1.3;display:flex;
align-items:center;gap:.4em;flex-wrap:wrap}
.badge{font-size:.55em;font-weight:700;padding:.15em .55em;border-radius:99px;color:#fff;letter-spacing:.04em}
.badge.pass{background:var(--pass)}.badge.fail{background:var(--fail)}.badge.warn{background:var(--warn)}
.fig{margin:1.4em 0;overflow-x:auto}.fig svg{max-width:100%;height:auto;display:block}
.fig figcaption{font-weight:600;margin-bottom:.3em}
.fig text{fill:var(--fg);font-size:14px;font-family:inherit}.fig .ax{fill:var(--mut);font-size:12px}
.box{fill:var(--card);stroke:var(--acc);stroke-width:1.5}.arrow{stroke:var(--mut);stroke-width:1.5}
.ahead{fill:var(--mut)}.grid{stroke:var(--line);stroke-width:1}
.line{fill:none;stroke-width:2.5}
.s0{fill:var(--s0);stroke:var(--s0)}.s1{fill:var(--s1);stroke:var(--s1)}.s2{fill:var(--s2);stroke:var(--s2)}
.s3{fill:var(--s3);stroke:var(--s3)}.s4{fill:var(--s4);stroke:var(--s4)}.s5{fill:var(--s5);stroke:var(--s5)}
polyline.line{fill:none}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:.9em;color:var(--mut)}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;background:currentColor}
.legend i.s0{color:var(--s0)}.legend i.s1{color:var(--s1)}.legend i.s2{color:var(--s2)}
.legend i.s3{color:var(--s3)}.legend i.s4{color:var(--s4)}.legend i.s5{color:var(--s5)}
.note{border:1px solid var(--line);border-left:5px solid var(--mut);border-radius:8px;padding:8px 14px;
margin:1.2em 0;background:var(--card)}.note p{margin:.3em 0}.nk{font-weight:700;font-size:.85em}
.note.warn{border-left-color:var(--warn)}.note.warn .nk{color:var(--warn)}
.note.decide{border-left-color:var(--acc)}.note.decide .nk{color:var(--acc)}
.note.fix{border-left-color:var(--fail)}.note.fix .nk{color:var(--fail)}
.checklist{list-style:none;padding-left:.2em}.checklist li{margin:.2em 0}.checklist li.done{color:var(--mut)}
footer{color:var(--mut);font-size:.8em;margin-top:3em;border-top:1px solid var(--line);padding-top:.8em}
@media print{body{font-size:12px}main{max-width:none;padding:0}nav.toc{display:none}
.tile,.note,pre,.fig{break-inside:avoid}a{color:inherit}}
"""
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"
CSS_JS = """
.calc{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px 18px;background:var(--card);
border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:1.2em 0}
.calc .ct{grid-column:1/-1;font-weight:600}.ci,.co{display:flex;flex-direction:column;gap:2px}
.cl{color:var(--mut);font-size:.85em}.ci input[type=number]{font:inherit;padding:4px 8px;border:1px solid var(--line);
border-radius:6px;background:var(--bg);color:var(--fg);max-width:12em}.ci input[type=range]{max-width:16em}
.cv{font-size:.9em}.co output{font-size:1.4em;font-weight:650}
.it table th{cursor:pointer;user-select:none}.it th[data-dir=asc]::after{content:" ▲"}.it th[data-dir=desc]::after{content:" ▼"}
.tfilter{font:inherit;padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);
color:var(--fg);margin:.6em 0 0;width:min(20em,100%)}
.checklist.edit input{cursor:pointer}
.export{position:sticky;bottom:12px;display:flex;justify-content:flex-end;gap:10px;align-items:center;margin-top:2em}
.export button{font:inherit;padding:6px 14px;border-radius:8px;border:1px solid var(--acc);background:var(--acc);
color:#fff;cursor:pointer}.export span{color:var(--mut);font-size:.85em}
@media print{.export,.tfilter{display:none}}
"""
# 動く部品のためのスクリプト。CSP はこの中身のハッシュだけを許可する（原稿からはスクリプトを入れられない）
JS = r"""
(function(){
"use strict";
var NAME=/^[\p{L}\p{M}_][\p{L}\p{M}\p{N}_]*/u;
function toks(s){var o=[],i=0,m;s=s.trim();while(i<s.length){var c=s[i];
if(/\s/.test(c)){i++;continue}
if((m=/^\d+(?:\.\d+)?/.exec(s.slice(i)))){o.push(["n",parseFloat(m[0])]);i+=m[0].length;continue}
if((m=NAME.exec(s.slice(i)))){o.push(["v",m[0]]);i+=m[0].length;continue}
if("+-*/(),".indexOf(c)>=0){o.push(["o",c]);i++;continue}throw new Error("bad")}return o}
function calc(s,env){var t=toks(s),k=0;function pk(){return t[k]||["",""]}
function tk(v){var x=pk();if(v!==undefined&&x[1]!==v)throw new Error("bad");k++;return x}
function prim(){var x=tk();if(x[0]==="n")return x[1];
if(x[0]==="v"){if(pk()[1]==="("){tk("(");var a=[ex()];while(pk()[1]===","){tk(",");a.push(ex())}tk(")");
if(x[1]==="round"){var d=a.length>1?Math.trunc(a[1]):0;return rhu(a[0],d)}
return x[1]==="min"?Math.min.apply(null,a):Math.max.apply(null,a)}
if(!(x[1] in env))throw new Error("bad");return env[x[1]]}
if(x[1]==="("){var v=ex();tk(")");return v}throw new Error("bad")}
function un(){if(pk()[1]==="-"){tk();return -un()}return prim()}
function te(){var v=un();while(pk()[1]==="*"||pk()[1]==="/"){var o=tk()[1],r=un();v=o==="*"?v*r:(r!==0?v/r:NaN)}return v}
function ex(){var v=te();while(pk()[1]==="+"||pk()[1]==="-"){var o=tk()[1],r=te();v=o==="+"?v+r:v-r}return v}
var v=ex();if(k!==t.length)throw new Error("bad");return v}
function rhu(v,d){if(!isFinite(v))return v;var s=v<0?-1:1,a=Math.abs(v),t=String(a);
if(t.indexOf("e")<0){var r=Number(Math.round(Number(t+"e"+d))+"e"+(-d));return s*r}
var p=Math.pow(10,d);return s*Math.round(a*p)/p}
function fmt(v,d){if(!isFinite(v))return "\u2014";return v.toLocaleString("en-US",{maximumFractionDigits:d})}
document.querySelectorAll(".calc").forEach(function(box){var d=+box.dataset.digits;
function run(){var env=Object.create(null);box.querySelectorAll("input,output[data-expr]").forEach(function(el){
if(el.tagName==="INPUT"){var x=parseFloat(el.value);env[el.dataset.name]=isNaN(x)?NaN:x;
var cv=el.parentNode.querySelector(".cv");if(cv)cv.textContent=fmt(env[el.dataset.name],d)}
else{var r;try{r=calc(el.dataset.expr,env)}catch(e){r=NaN}env[el.dataset.name]=r;el.textContent=fmt(r,d)}})}
box.addEventListener("input",function(){run();dirty()});run()});
document.querySelectorAll(".it").forEach(function(w){var tb=w.querySelector("tbody"),rows=[].slice.call(tb.rows);
if(w.hasAttribute("data-filter")){var f=document.createElement("input");f.type="search";f.className="tfilter";
f.placeholder="\u7d5e\u308a\u8fbc\u3080\uff08\u542b\u3080\u6587\u5b57\uff09";w.parentNode.insertBefore(f,w);
f.addEventListener("input",function(){var q=f.value.trim().toLowerCase();rows.forEach(function(r){
r.hidden=q!==""&&r.textContent.toLowerCase().indexOf(q)<0})})}
if(w.hasAttribute("data-sort")){w.querySelectorAll("th").forEach(function(th,c){th.addEventListener("click",function(){
var dir=th.dataset.dir==="asc"?"desc":"asc";w.querySelectorAll("th").forEach(function(h){delete h.dataset.dir});th.dataset.dir=dir;
function key(r){var s=(r.cells[c]||{textContent:""}).textContent.trim(),n=parseFloat(s.replace(/[,\s]/g,""));
return /^-?[\d,.\s]+%?$/.test(s)&&!isNaN(n)?[0,n]:[1,s]}
rows.slice().sort(function(a,b){var x=key(a),y=key(b),r=x[0]-y[0]||(x[0]?x[1].localeCompare(y[1],"ja"):x[1]-y[1]);
return dir==="asc"?r:-r}).forEach(function(r){tb.appendChild(r)})})})}});
document.querySelectorAll(".checklist.edit input").forEach(function(c){c.addEventListener("change",function(){
c.closest("li").classList.toggle("done",c.checked);dirty()})});
var note=document.querySelector(".export span");function dirty(){if(note)note.textContent="\u5909\u66f4\u3042\u308a\uff08\u307e\u3060\u539f\u7a3f\u306b\u623b\u3057\u3066\u3044\u306a\u3044\uff09"}
var btn=document.getElementById("export");if(btn)btn.addEventListener("click",function(){
var src=document.getElementById("memops-src").value.split("\n");
document.querySelectorAll(".checklist.edit input[data-line]").forEach(function(c){var i=+c.dataset.line-1;
src[i]=src[i].replace(/\[[ xX]\]/,c.checked?"[x]":"[ ]")});
document.querySelectorAll(".calc input[data-line]").forEach(function(el){var i=+el.dataset.line-1,x=parseFloat(el.value);
if(!isNaN(x))src[i]=src[i].replace(/=\s*-?\d+(?:\.\d+)?/,"= "+String(x))});
var a=document.createElement("a");a.href=URL.createObjectURL(new Blob([src.join("\n")],{type:"text/markdown"}));
a.download=btn.dataset.name;document.body.appendChild(a);a.click();a.remove();
if(note)note.textContent="\u66f8\u304d\u51fa\u3057\u305f\u3002\u539f\u7a3f\u3068\u7f6e\u304d\u63db\u3048\u3066\u5909\u63db\u3057\u76f4\u3059"});
document.documentElement.dataset.memopsJs="ready";
})();
"""


def page(title, body, toc, source_name, js=False, src=""):
    nav = ""
    if len(toc) >= 2:
        nav = '<nav class="toc"><strong>目次</strong><ul>' + "".join(
            f'<li class="d{d}"><a href="#{sid}">{inline(t)}</a></li>' for d, sid, t in toc) + "</ul></nav>"
    if nav and body.startswith("<h1>"):
        end = body.index("</h1>") + 5
        body = body[:end] + "\n" + nav + body[end:]
    elif nav:
        body = nav + body
    csp, tail, script = CSP, "", ""
    if js:
        digest = base64.b64encode(hashlib.sha256(JS.encode("utf-8")).digest()).decode()
        csp = CSP.replace("default-src 'none';", f"default-src 'none'; script-src 'sha256-{digest}';")
        tail = (f'<div class="export"><span>画面で変えたチェック・入力値は、書き出すまで原稿に戻らない</span>'
                f'<button id="export" type="button" data-name="{esc(source_name)}">原稿を書き出す</button></div>\n'
                f'<textarea id="memops-src" hidden>{esc(src)}</textarea>\n')
        script = f"<script>{JS}</script>\n"
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="generator" content="memops render_report">
<title>{esc(title or source_name)}</title>
<style>{CSS}{CSS_JS if js else ""}</style>
</head>
<body>
<main>
{body}
{tail}<footer>原稿: {esc(source_name)}（この HTML は memops の render_report.py が作った。直すときは原稿を直して作り直す）</footer>
</main>
{script}</body>
</html>
"""


def render_file(src_path):
    text = Path(src_path).read_text(encoding="utf-8")
    title, body, toc, js = convert(text)
    return page(title, body, toc, Path(src_path).name, js, text.replace("\r\n", "\n"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    out = None
    if "-o" in args:
        k = args.index("-o")
        if k + 1 >= len(args):
            print("-o の後に出力のファイル名が要る", file=sys.stderr)
            sys.exit(2)
        out = Path(args[k + 1])
        del args[k:k + 2]
    if len(args) != 1:
        print(__doc__.strip().split("\n\n")[1] if "\n\n" in __doc__ else __doc__, file=sys.stderr)
        sys.exit(2)
    src = Path(args[0])
    if not src.is_file():
        print(f"原稿が無い: {src}", file=sys.stderr)
        sys.exit(1)
    try:
        doc = render_file(src)
    except ReportError as e:
        print(f"{src}:{e.line}: {e.msg}", file=sys.stderr)
        sys.exit(1)
    except UnicodeDecodeError:
        print(f"{src}: UTF-8 で読めない", file=sys.stderr)
        sys.exit(1)
    if check:
        print(f"OK: {src}")
        return
    out = out or src.with_suffix(".html")
    out.write_text(doc, encoding="utf-8", newline="\n")
    print(f"書き出した: {out}")


if __name__ == "__main__":
    main()
