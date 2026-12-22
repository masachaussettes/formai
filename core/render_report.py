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
    <Checklist>    [x] 済んだこと / [ ] まだのこと（表示だけ）
  閉じタグ </名前> も行の頭に置く。コードの囲みの中のタグは変換しない。
- 見出し（## と ###）が 2 つ以上あれば、目次を自動で付ける。

出力は JavaScript を含まず、CSP で外部への通信と外部の読み込みを禁じる。
書き間違い（閉じ忘れ・知らない属性・数値でない値など）は「原稿:行: 内容」で知らせ、書き出さない。
"""
import html
import re
import sys
from pathlib import Path

COMPONENTS = {
    "Tiles": set(),
    "Flow": set(),
    "Chart": {"type", "title"},
    "Note": {"kind"},
    "Checklist": set(),
}
OPEN = re.compile(r"^<(" + "|".join(COMPONENTS) + r")((?:\s+[a-z]+=\"[^\"]*\")*)\s*>\s*$")
CLOSE = re.compile(r"^</(" + "|".join(COMPONENTS) + r")>\s*$")
ATTR = re.compile(r'([a-z]+)="([^"]*)"')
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
    import math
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
        items.append(f'<li class="{"done" if done else ""}"><input type="checkbox" disabled'
                     f'{" checked" if done else ""}> {inline(m.group(2))}</li>')
    if not items:
        raise ReportError(start, "Checklist が空")
    return f'<ul class="checklist">{"".join(items)}</ul>'


RENDER = {"Tiles": tiles, "Flow": flow, "Chart": chart, "Note": note, "Checklist": checklist}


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
    """原稿の文字列 → (題名, 本文の HTML, 目次の [(深さ, id, 見出し)])。"""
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
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]  # noqa: E731
            head = cells(line)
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
            out.append('<div class="tw"><table><thead><tr>' +
                       "".join(f"<th{al(k)}>{inline(c)}</th>" for k, c in enumerate(head)) +
                       "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")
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
    return title, "\n".join(out), toc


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


def page(title, body, toc, source_name):
    nav = ""
    if len(toc) >= 2:
        nav = '<nav class="toc"><strong>目次</strong><ul>' + "".join(
            f'<li class="d{d}"><a href="#{sid}">{inline(t)}</a></li>' for d, sid, t in toc) + "</ul></nav>"
    if nav and body.startswith("<h1>"):
        end = body.index("</h1>") + 5
        body = body[:end] + "\n" + nav + body[end:]
    elif nav:
        body = nav + body
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="generator" content="memops render_report">
<title>{esc(title or source_name)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
{body}
<footer>原稿: {esc(source_name)}（この HTML は memops の render_report.py が作った。直すときは原稿を直して作り直す）</footer>
</main>
</body>
</html>
"""


def render_file(src_path):
    text = Path(src_path).read_text(encoding="utf-8")
    title, body, toc = convert(text)
    return page(title, body, toc, Path(src_path).name)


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
