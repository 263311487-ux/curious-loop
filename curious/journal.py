"""Render a portable, offline snapshot. Receipts are data, never markup."""

from base64 import b64encode
from collections import defaultdict
from hashlib import sha256
from html import escape
import json

_STATUS = {
    "open": ("Open", "待查"),
    "measured": ("Measured", "已实测"),
    "counterexample": ("Counterexample", "反例"),
    "resolved": ("Resolved", "已解决"),
    "revised": ("Revised", "已修正"),
    "inconclusive": ("Inconclusive", "暂无定论"),
}
_OUTCOMES = {
    "useful": ("Useful", "有用"),
    "dismissed": ("Dismissed", "已忽略"),
    "unclear": ("Unclear", "待判断"),
}


def _text(value):
    return escape(str(value if value is not None else ""), quote=True)


def _label(en, zh):
    return f'<span lang="en">{_text(en)}</span><span lang="zh">{_text(zh)}</span>'


def _field(en, zh, value):
    if not value:
        return ""
    return f'<dt>{_label(en, zh)}</dt><dd dir="auto">{_text(value)}</dd>'


def _review(row):
    outcome = _OUTCOMES.get(str(row.get("outcome")))
    title = _label("Reported review", "复核记录")
    if outcome:
        title += " · " + _label(*outcome)
    fields = (
        _field("Result", "结论", row.get("result"))
        + _field("Reference", "依据", row.get("evidence"))
        + _field("Follow-up", "追问", row.get("follow_up"))
    )
    return f'<aside><strong>{title}</strong><dl>{fields}</dl></aside>'


def _trace(row):
    fields = (
        _field("Observation", "观察", row.get("observation"))
        + _field("Prediction", "预测", row.get("prediction"))
        + _field("Prior evidence", "先前依据", row.get("prior_evidence"))
        + _field("Falsifier", "可推翻条件", row.get("falsifier"))
        + _field("Proposal source", "提案来源", row.get("origin"))
        + _field("Test", "检验", json.dumps(row.get("test"), ensure_ascii=False) if row.get("test") else "")
        + _field("Table", "数据表", row.get("table"))
    )
    steps = "".join(
        f'<li><strong>{_text(s.get("label"))}</strong> {_text(s.get("detail"))}</li>'
        for s in row.get("steps") or [] if isinstance(s, dict)
    )
    if not steps and not fields:
        return ""
    title = _label("Inspect the reasoning", "查看判断过程")
    sequence = f"<ol>{steps}</ol>" if steps else ""
    return f"<details><summary>{title}</summary><dl>{fields}</dl>{sequence}</details>"


def _lead(row, reviews, parent_number, number):
    state = str(row.get("status", "open"))
    status = _label(*_STATUS[state]) if state in _STATUS else _text(state)
    tone = state if state in _STATUS else "other"
    meta = f'<span class="badge {tone}">{status}</span>'
    if parent_number:
        meta += f'<a href="#lead-{parent_number}">{_label("From", "源自")} #{parent_number}</a>'
    elif row.get("parent"):
        meta += f'<span>{_label("Parent unavailable", "缺少上级记录")} · {_text(row["parent"])}</span>'
    source = _text(row.get("source"))
    if row.get("manifest"):
        source += " + " + _text(row["manifest"])
    if source:
        meta += f"<code>{source}</code>"
    title = _text(row.get("question"))
    evidence = _text(row.get("evidence"))
    quote = f'<blockquote dir="auto">{evidence}</blockquote>' if evidence else ""
    next_step = _field("Next test", "下一步", row.get("next"))
    review_html = "".join(_review(r) for r in reviews)
    receipt = _text(row["id"])
    return (
        f'<article id="lead-{number}"><div class="node">#{number}</div>'
        f'<div class="meta">{meta}</div><h2 dir="auto">{title}</h2>{quote}'
        f'<dl>{next_step}</dl>{_trace(row)}{review_html}'
        f'<small>ID · {receipt}</small></article>'
    )


def _threads(leads, reviews):
    by_id = {}
    children = defaultdict(list)
    reports = defaultdict(list)
    for row in leads:
        key = row.get("id")
        if not isinstance(key, str) or not key or key in by_id:
            raise ValueError("Journal expects distinct lead IDs")
        by_id[key] = row
    for key, row in by_id.items():
        parent = str(row.get("parent") or "")
        children[parent if parent in by_id else ""].append(key)
    for review in reviews:
        reports[str(review.get("parent") or "")].append(review)

    # Iterative traversal also displays detached or cyclic records exactly once.
    numbers = {}
    for root in [*children[""], *by_id]:
        if root in numbers:
            continue
        pending, items, filters = [root], [], set()
        while pending:
            key = pending.pop()
            if key in numbers:
                continue
            row = by_id[key]
            parent = numbers.get(str(row.get("parent")))
            numbers[key] = len(numbers) + 1
            state = str(row.get("status"))
            if state in _STATUS:
                filters.add(state)
            attached = reports.pop(key, [])
            if attached:
                filters.add("reviewed")
            items.append(_lead(row, attached, parent, numbers[key]))
            pending.extend(reversed(children.get(key, [])))
        yield f'<section data-tags="{" ".join(sorted(filters))}">{"".join(items)}</section>'
    for parent, rows in reports.items():
        title = _label("Lead unavailable", "缺少原线索")
        yield (
            f'<section data-tags="reviewed"><article><h2>{title} · {_text(parent)}</h2>'
            + "".join(_review(row) for row in rows)
            + "</article></section>"
        )


_STYLE = """
*{box-sizing:border-box}body{margin:0;background:#eff0fc;color:#201d40;font:16px/1.55 "Segoe UI",Arial,sans-serif}
main{width:min(94%,926px);margin:auto;padding:30px 14px 54px;overflow-wrap:anywhere}
html[lang=en] span[lang=zh],html[lang=zh] span[lang=en],[hidden]{display:none!important}
header,.brand,.toolbar,.meta{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.toolbar{justify-content:space-between}.brand{letter-spacing:-.8px;font-size:21px}
button,select,summary{color:#4835cd;font:600 14px/1.55 "Segoe UI",Arial,sans-serif;cursor:pointer}
button,select{background:#fff;border:1px solid #cecce6;border-radius:20px;padding:7px 15px}
:focus-visible{outline:3px solid #b53818;outline-offset:4px}a{color:#4835cd;text-underline-offset:3px}
h1{font:700 clamp(36px,6vw,58px)/1.1 "Trebuchet MS",Arial,sans-serif;letter-spacing:-.05em;margin:38px 0 16px}
em{color:#4835cd;font-family:Georgia,serif}html[lang=zh] em{font-style:normal}
.toolbar,footer,.empty{color:#55516d;font-size:15px}footer{margin-top:28px}.toolbar{margin-bottom:22px}
section{background:#fff;border:1px solid #dedff5;border-radius:24px;margin-bottom:18px;padding:0 28px 0 81px;box-shadow:0 8px 22px #38328208}
article{position:relative;padding:26px 0 22px}article+article{border-top:1px solid #e1e1f7}
article:not(:last-child):before{content:"";position:absolute;left:-41px;top:52px;height:100%;border-left:2px solid #cdc7f9}
.node{position:absolute;top:23px;left:-59px;border:2px solid #cbc7fa;background:#f3f2ff;color:#4835cd;min-width:38px;
height:38px;border-radius:30px;display:grid;place-items:center;font:bold 13px Consolas,monospace}
.meta{font-size:13px;color:#55516d;gap:10px}.badge{border-radius:6px;background:#efedff;color:#4835cd;padding:3px 9px;font-weight:650}
.counterexample,.revised{background:#fff0eb;color:#a83216}.measured,.resolved{background:#e6f7ef;color:#12604f}
code,small{font:13px/1.5 Consolas,monospace}small{display:block;color:#65617e;margin-top:16px;font-size:12px}
h2{margin:13px 0 8px;font:700 clamp(21px,3vw,28px)/1.24 "Trebuchet MS",Arial,sans-serif;letter-spacing:-.025em}
blockquote,dd,li{white-space:pre-wrap}blockquote{margin:14px 0;color:#342d72;padding-left:16px;border-left:3px solid #8173ee}
dl{display:grid;grid-template-columns:118px minmax(0,1fr);gap:7px;margin:12px 0;color:#55516d;font-size:15px}
dt{font-weight:600;color:#201d40}dd{margin:0}dl:empty{display:none}
details,ol{margin:14px 0 0}ol{padding-left:22px}li{margin-bottom:8px}li::marker{color:#4835cd}
aside{background:#f4f4fe;border-radius:14px;margin-top:17px;padding:14px 18px}aside dl{margin-bottom:0}
@media(max-width:600px){main{width:100%;padding:18px 14px 38px}.brand{font-size:18px}h1{margin:24px 0 14px}
section{padding:0 16px}article{padding:20px 0}.node{position:static;float:left;margin:-2px 9px 0 0;min-width:31px;height:31px;font-size:11px}
article:not(:last-child):before{display:none}h2{clear:both}.meta{gap:6px}dl{display:block}dd+dt{margin-top:8px}
aside{padding:12px}.toolbar{gap:9px}small{font-size:11px}}
"""

_SCRIPT = """const root=document.documentElement,language=document.getElementById('language'),
filter=document.getElementById('filter'),groups=document.querySelectorAll('section');
function update(){
 const zh=root.lang==='zh';
 language.textContent=zh?'English':'中文';
 filter.setAttribute('aria-label',zh?'筛选探索记录':'Filter threads');
 for(const opt of filter.options)opt.textContent=zh?opt.dataset.zh:opt.dataset.en;
 let count=0;
 for(const group of groups){
  group.hidden=!!filter.value&&!group.dataset.tags.split(' ').includes(filter.value);
  if(!group.hidden)count++;
 }
 document.getElementById('count').textContent=count;
 document.getElementById('empty').hidden=!!count;
}
language.onclick=()=>{root.lang=root.lang==='en'?'zh':'en';update()};
filter.onchange=update;
if(new URLSearchParams(location.search).get('lang')==='zh')root.lang='zh';
update();"""

_LOGO = """<svg width="38" height="38" viewBox="0 0 44 44" aria-hidden="true">
<g fill="none" stroke="#4835cd" stroke-width="3.5">
<ellipse cx="22" cy="22" rx="11" ry="21" transform="rotate(42 22 22)"/>
<ellipse cx="22" cy="22" rx="11" ry="21" transform="rotate(-42 22 22)"/></g>
<circle cx="22" cy="22" r="4" fill="#c14427"/></svg>"""


def _profile(scores):
    if not scores:
        return ""
    rows = "".join(
        f'<dt>#{_text(item["topic"])}</dt><dd>{item["score"]:+.4f} · '
        f'{item["useful"]} {_label("useful", "有用")} / {item["dismissed"]} {_label("dismissed", "忽略")}</dd>'
        for item in scores
    )
    return (f'<details><summary>{_label("Topic preferences at export", "导出时的兴趣分数")} '
            f'({len(scores)})</summary><dl>{rows}</dl></details>')


def render(leads: list[dict], reviews: list[dict], scores=()) -> str:
    """Create an offline journal. A filter keeps the entire matching family visible."""
    groups = list(_threads(leads, reviews))
    options = {"": ("All threads", "全部记录"), **_STATUS, "reviewed": ("Reviewed", "已复核")}
    choices = "".join(
        f'<option value="{key}" data-en="{en}" data-zh="{zh}">{en}</option>'
        for key, (en, zh) in options.items()
    )
    digest = b64encode(sha256(_SCRIPT.encode()).digest()).decode("ascii")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
<title>Curious Loop · Exploration journal</title>
<style>{_STYLE}</style></head>
<body><main>
<header><strong class="brand">{_LOGO}Curious Loop</strong><button id="language">中文</button></header>
<h1><span lang="en">Exploration <em>journal</em></span><span lang="zh">探索<em>日志</em></span></h1>
<div class="toolbar">
<div aria-live="polite">{_label("Threads", "探索路径")} <b id="count">{len(groups)}</b>　
{_label("Total leads", "线索总数")} <b>{len(leads)}</b>　
{_label("Reviews", "复核记录")} <b>{len(reviews)}</b></div>
<select id="filter" aria-label="Filter threads">{choices}</select></div>{_profile(scores)}
<p class="empty" id="empty"{' hidden' if groups else ''}>{_label("No matching threads.", "暂无符合条件的探索记录。")}</p>
{''.join(groups)}
<footer>{_label("Offline snapshot. Check for private quotes before sharing.", "本地快照。分享前请检查引文中是否有私人内容。")}</footer>
</main><script>{_SCRIPT}</script></body></html>"""
