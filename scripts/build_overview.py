#!/usr/bin/env python3
"""Build a clickable HTML overview and rendered detail docs from .learn/ markdown.

Usage:
    python build_overview.py <project_root>

Reads (under <project_root>/.learn/):
    README.md
    overview/overview.md
    interfaces/frontend-pages/*.md
    interfaces/backend-apis/*.md

Writes:
    .learn/overview/overview.html
    .learn/overview/site/frontend-pages/*.html
    .learn/overview/site/backend-apis/*.html

The overview page has a three-column interactive interface map:
    frontend pages (with a "预览接口" button on every card)
    interface preview (lists ALL interfaces of the selected page)
    backend endpoints
Standard library only. Markdown support is intentionally small.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import posixpath
import re
import shutil
import sys
from datetime import datetime

CSS = r"""
:root { --bg:#f5f7fb; --card:#fff; --ink:#1f2937; --muted:#6b7280; --line:#e5e7eb; --brand:#2563eb; --brand-soft:#eff6ff; }
* { box-sizing: border-box; }
body { margin:0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--ink); line-height:1.65; }
a { color: var(--brand); text-decoration: none; }
a:hover { text-decoration: underline; }
.wrap { max-width: 1360px; margin: 0 auto; padding: 28px 24px 60px; }
.hero { background: linear-gradient(135deg,#1e3a8a,#2563eb); color:#fff; border-radius: 18px; padding: 28px 32px; }
.hero h1 { margin:0 0 6px; font-size: 30px; }
.hero p { margin: 0; opacity:.9; }
.stats { display:flex; gap:14px; margin-top:18px; flex-wrap:wrap; }
.stat { background: rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25); border-radius: 12px; padding: 10px 16px; }
.stat b { font-size: 22px; display:block; }
.section { margin-top: 30px; }
.section h2 { font-size: 21px; margin: 0 0 12px; padding-left: 10px; border-left: 4px solid var(--brand); }
.card { background: var(--card); border:1px solid var(--line); border-radius: 14px; padding: 18px 20px; box-shadow: 0 1px 2px rgba(16,24,40,.04); }
.grid { display:grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.grid3 { display:grid; grid-template-columns: 5fr 4fr 5fr; gap: 14px; height: calc(100vh - 250px); min-height: 520px; max-height: 880px; }
.panel { border:1px solid var(--line); border-radius: 12px; background:#fbfdff; padding:10px; display:flex; flex-direction:column; overflow:hidden; min-height:0; height:100%; }
.panel-title { font-size: 14px; font-weight: 700; color: #374151; margin: 0 0 10px; }
.col-title { font-size: 15px; font-weight: 700; color: var(--muted); margin: 0 0 10px; }
.item { border:1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin-bottom: 10px; background:#fff; }
.item:last-child { margin-bottom: 0; }
.item .title { font-weight: 700; font-size: 15px; }
.item .meta { font-size: 12px; color: var(--muted); margin-top: 2px; word-break: break-all; }
.page-card.active { border-color: var(--brand); box-shadow: 0 0 0 2px rgba(37,99,235,.15); }
.btn { display:inline-block; margin-top: 8px; border:1px solid #93c5fd; background: #eff6ff; color: #1d4ed8; border-radius: 8px; padding: 4px 10px; font-size: 12px; cursor: pointer; font-family: inherit; }
.btn:hover { background: #dbeafe; }
.hint { color: var(--muted); font-size: 13px; margin: 0; }
.prev-title { font-weight: 700; font-size: 14px; margin: 0 0 8px; color: #1f2937; }
.prev-list { overflow: auto; }
.prev-item { border:1px solid var(--line); border-radius: 10px; padding: 10px 12px; margin-bottom: 8px; background: #fff; }
.prev-api { font-weight: 700; margin-bottom: 4px; }
.prev-row { font-size: 12px; color: #4b5563; margin-top: 2px; }
.prev-link, .more-link { display: inline-block; margin-top: 6px; font-size: 12px; font-weight: 600; }
.more-link { margin-top: 10px; }
.m { display:inline-block; font-size: 11px; font-weight: 700; padding: 1px 7px; border-radius: 6px; color:#fff; margin-right: 6px; }
.m-GET { background:#059669; } .m-POST { background:#2563eb; } .m-PUT,.m-PATCH { background:#d97706; } .m-DELETE { background:#dc2626; } .m-ANY { background:#6b7280; }
table { width:100%; border-collapse: collapse; font-size: 14px; }
th, td { border-bottom:1px solid var(--line); padding: 8px 10px; text-align:left; vertical-align: top; }
th { background:#f9fafb; font-weight: 700; white-space: nowrap; }
code { background:#f3f4f6; padding: 1px 5px; border-radius: 5px; font-size: 0.92em; }
pre.code { background:#0f172a; color:#e2e8f0; padding: 14px 16px; border-radius: 10px; overflow:auto; font-size: 13px; }
pre.code code { background: transparent; padding: 0; color: inherit; }
blockquote { margin: 10px 0; padding: 8px 14px; border-left: 4px solid #cbd5e1; background:#f8fafc; color:#334155; }
ul, ol { padding-left: 22px; }
.topbar { position: sticky; top: 0; background: rgba(255,255,255,.94); border-bottom:1px solid var(--line); padding: 10px 24px; display:flex; gap: 14px; align-items:center; font-size: 14px; z-index: 10; }
.topbar .back-btn { display:inline-block; background: var(--brand); color: #fff; padding: 6px 14px; border-radius: 8px; font-weight: 600; }
.topbar .back-btn:hover { background: #1d4ed8; text-decoration: none; }
.crumb { color: var(--muted); }
.doc { max-width: 980px; margin: 0 auto; padding: 24px 24px 60px; }
.doc h1 { font-size: 26px; margin: 8px 0 14px; }
.doc h2 { font-size: 20px; margin: 26px 0 10px; border-left: 4px solid var(--brand); padding-left: 10px; }
.doc h3 { font-size: 17px; margin: 20px 0 8px; }
.doc table { background:#fff; border:1px solid var(--line); border-radius: 10px; overflow:hidden; }
.doc img.doc-img { display:block; max-width:100%; height:auto; margin:10px 0 18px; border:1px solid var(--line); border-radius:12px; background:#fff; padding:8px; }

.layout { display:flex; max-width:1660px; margin:0 auto; align-items:flex-start; }
.sidenav { position:sticky; top:0; width:212px; flex:0 0 212px; padding:32px 12px 24px 18px; max-height:100vh; overflow:auto; }
.sidenav-title { font-size:13px; font-weight:700; color:var(--muted); margin:0 0 10px 10px; letter-spacing:.04em; }
.sidenav a { display:block; padding:7px 12px; border-radius:8px; color:#4b5563; font-size:14px; margin-bottom:4px; }
.sidenav a:hover { background:#e8efff; color:#1d4ed8; text-decoration:none; }
.sidenav a.active { background:#dbe7ff; color:#1d4ed8; font-weight:700; }
.wrap { flex:1; min-width:0; max-width:none; margin:0; padding:28px 28px 60px; }
.flow { display:flex; flex-direction:column; align-items:flex-start; margin:14px 0 18px; }
.flow-node { display:flex; align-items:center; gap:10px; background:#eff6ff; border:1px solid #bfdbfe; border-left:4px solid #2563eb; border-radius:10px; padding:9px 14px; font-size:14px; max-width:100%; }
.flow-num { display:inline-block; background:#2563eb; color:#fff; font-weight:700; font-size:12px; border-radius:6px; padding:2px 7px; white-space:nowrap; }
.flow-text { line-height:1.55; }
.flow-arrow { color:#93c5fd; font-size:14px; line-height:1; padding:4px 0 4px 20px; }
.folder-section h3 { font-size:19px; margin:18px 0 10px; color:#111827; }
.tree-first pre.code { font-size:16px !important; line-height:1.78; padding:20px 22px; border-radius:12px; }
.toggle-btn { margin-top:14px; display:inline-block; background:#2563eb; color:#fff; border:none; border-radius:10px; padding:9px 18px; font-size:14px; font-weight:600; cursor:pointer; font-family:inherit; }
.toggle-btn:hover { background:#1d4ed8; }
.folder-extra { margin-top:10px; padding-left:26px; border-left:4px solid #bfdbfe; font-family:Georgia, "Songti SC", "SimSun", serif; font-weight:600; }
.folder-extra h3 { font-size:20px; font-family:-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; font-weight:800; color:#1e3a8a; margin:22px 0 10px; }
.folder-extra .tree-extra pre.code { font-size:15.5px !important; line-height:1.9; padding:18px 22px 18px 30px; font-family:Georgia, "Songti SC", "SimSun", serif; font-weight:600; }

.all-grid { display:grid; grid-template-columns: repeat(3, 1fr); gap:14px; }
.all-grid .all-item { margin-bottom:0; }
.pager { display:flex; gap:12px; align-items:center; margin-top:14px; }
.pager-btn { border:1px solid #93c5fd; background:#eff6ff; color:#1d4ed8; border-radius:8px; padding:6px 14px; font-size:13px; font-weight:600; cursor:pointer; font-family:inherit; }
.pager-btn:hover { background:#dbeafe; }
.pager-btn:disabled { opacity:.45; cursor:not-allowed; }
.pager-info { font-size:13px; color:var(--muted); }
.chip-group-label { font-size:12px; color:var(--muted); margin-right:4px; font-weight:600; }
@media (max-width: 1000px) { .all-grid { grid-template-columns: 1fr; } }
@media (max-width: 1000px) { .layout { display:block; } .sidenav { position:static; width:auto; max-height:none; display:flex; flex-wrap:wrap; gap:4px; padding:12px 20px 0; } .sidenav-title { width:100%; margin-bottom:4px; } .wrap { padding:16px 16px 50px; } .grid, .grid3 { grid-template-columns:1fr; } .folder-extra { padding-left:12px; } }
@media (max-width: 1000px) { .grid, .grid3 { grid-template-columns: 1fr; } }
.panel-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; gap:8px; }
.panel-head .panel-title { margin:0; }
.all-btn { font-size:12px; font-weight:600; color:#1d4ed8; background:#eff6ff; border:1px solid #93c5fd; border-radius:8px; padding:3px 10px; white-space:nowrap; }
.all-btn:hover { background:#dbeafe; text-decoration:none; }
.panel-tools { margin-bottom:8px; display:flex; flex-direction:column; gap:6px; }
.search-input { width:100%; border:1px solid var(--line); border-radius:8px; padding:6px 10px; font-size:13px; font-family:inherit; background:#fff; }
.search-input:focus { outline:2px solid #bfdbfe; }
.chips { display:flex; flex-wrap:wrap; gap:6px; }
.chip { font-size:12px; padding:2px 10px; border-radius:999px; border:1px solid var(--line); background:#fff; color:#4b5563; cursor:pointer; user-select:none; }
.chip.active { background:#2563eb; color:#fff; border-color:#2563eb; font-weight:600; }
.panel-body { flex:1; overflow:auto; min-height:0; padding-right:4px; }
.doc-layout { display:flex; max-width:1340px; margin:0 auto; align-items:flex-start; }
.doc-sidenav { position:sticky; top:52px; width:224px; flex:0 0 224px; padding:18px 10px 24px 12px; max-height:calc(100vh - 60px); overflow:auto; }
.doc-sidenav .sidenav-title { font-size:13px; font-weight:700; color:var(--muted); margin:0 0 8px 8px; }
.doc-sidenav a { display:block; padding:6px 10px; border-radius:8px; color:#4b5563; font-size:13px; margin-bottom:3px; }
.doc-sidenav a:hover { background:#e8efff; color:#1d4ed8; text-decoration:none; }
.doc-sidenav a.active { background:#dbe7ff; color:#1d4ed8; font-weight:700; }
.doc { flex:1; min-width:0; max-width:none; margin:0; padding:20px 24px 60px; }
.all-list .item { border:1px solid var(--line); border-radius:12px; padding:12px 14px; margin-bottom:10px; background:#fff; }
.filter-card { margin-bottom:14px; }
@media (max-width: 1000px) { .grid3 { height:auto; max-height:none; } .panel-body { max-height:420px; } .doc-layout { display:block; } .doc-sidenav { position:static; width:auto; max-height:none; display:flex; flex-wrap:wrap; gap:4px; padding:10px 16px 0; } .doc { padding:16px; } }

"""

PREVIEW_JS = """<script>
const PAGE_DATA = __PAGE_DATA__;
function escHtml(s) {
  return String(s || '').replace(/[&<>"]/g, function (c) {
    return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c];
  });
}
function methodBadgeHtml(methodPath) {
  var mp = String(methodPath || '').trim();
  var parts = mp.split(' ').filter(function (x) { return x; });
  if (parts.length >= 2 && /^(GET|POST|PUT|DELETE|PATCH)$/i.test(parts[0])) {
    var method = parts[0].toUpperCase();
    return '<span class="m m-' + method + '">' + method + '</span><code>' + escHtml(parts.slice(1).join(' ')) + '</code>';
  }
  return '<code>' + escHtml(mp) + '</code>';
}
function firstMethod(methodPath) {
  var parts = String(methodPath || '').trim().split(' ').filter(function (x) { return x; });
  return (parts.length && /^(GET|POST|PUT|DELETE|PATCH)$/i.test(parts[0])) ? parts[0].toUpperCase() : 'ANY';
}
function previewPage(idx) {
  var data = PAGE_DATA[String(idx)];
  if (!data) { return; }
  var cards = document.querySelectorAll('.page-card');
  for (var i = 0; i < cards.length; i++) {
    cards[i].classList.toggle('active', cards[i].getAttribute('data-page') === String(idx));
  }
  var items = data.interfaces || [];
  var html = '<div class="prev-title">' + escHtml(data.name) + ' 的全部接口（共 ' + items.length + ' 个）</div>';
  if (!items.length) {
    html += '<p class="hint">该页面暂未解析到接口记录，请打开页面详解查看完整内容。</p>';
  }
  html += '<div class="prev-list">';
  for (var j = 0; j < items.length; j++) {
    var it = items[j];
    var search = [it.method_path, it.trigger].filter(Boolean).join(' ').toLowerCase();
    html += '<div class="prev-item" data-method="' + escHtml(firstMethod(it.method_path || it.backend)) + '" data-search="' + escHtml(search) + '">';
    if (it.method_path) { html += '<div class="prev-api">' + methodBadgeHtml(it.method_path) + '</div>'; }
    if (it.trigger) { html += '<div class="prev-row">触发时机：' + escHtml(it.trigger) + '</div>'; }
    if (it.backend_link) { html += '<a class="prev-link" href="' + escHtml(it.backend_link) + '">查看后端接口实现</a>'; }
    html += '</div>';
  }
  html += '</div>';
  if (data.link) { html += '<a class="more-link" href="' + escHtml(data.link) + '">查看该页面完整详解</a>'; }
  document.getElementById('preview-body').innerHTML = html;
  if (window.__prevApply) { window.__prevApply(); }
}
function toggleFolderExtra() {
  var box = document.getElementById('folder-extra');
  var btn = document.getElementById('folder-toggle');
  if (!box || !btn) { return; }
  if (box.hasAttribute('hidden')) {
    box.removeAttribute('hidden');
    btn.textContent = '收起文件夹作用与文件作用及链路';
  } else {
    box.setAttribute('hidden', '');
    btn.textContent = '展开查看文件夹作用与文件作用及链路';
  }
}
function bindPanelFilter(inputId, bodyId, chipWrapId) {
  var input = document.getElementById(inputId);
  var body = document.getElementById(bodyId);
  if (!input || !body) { return function () {}; }
  var chips = chipWrapId ? document.querySelectorAll('#' + chipWrapId + ' .chip') : [];
  function apply() {
    var q = (input.value || '').toLowerCase();
    var method = '';
    for (var i = 0; i < chips.length; i++) {
      if (chips[i].classList.contains('active')) { method = (chips[i].getAttribute('data-method') || '').toUpperCase(); }
    }
    var items = body.querySelectorAll('[data-search]');
    for (var j = 0; j < items.length; j++) {
      var it = items[j];
      var ds = (it.getAttribute('data-search') || '').toLowerCase();
      var dm = (it.getAttribute('data-method') || '').toUpperCase();
      var okS = !q || ds.indexOf(q) >= 0;
      var okM = !method || (' ' + dm + ' ').indexOf(' ' + method + ' ') >= 0;
      it.style.display = (okS && okM) ? '' : 'none';
    }
  }
  input.addEventListener('input', apply);
  for (var k = 0; k < chips.length; k++) {
    (function (ch) {
      ch.addEventListener('click', function () {
        for (var t = 0; t < chips.length; t++) { chips[t].classList.remove('active'); }
        ch.classList.add('active');
        apply();
      });
    })(chips[k]);
  }
  apply();
  return apply;
}
document.addEventListener('DOMContentLoaded', function () {
  var keys = Object.keys(PAGE_DATA);
  if (keys.length) { previewPage(keys[0]); }
  window.__prevApply = bindPanelFilter('prev-search', 'preview-body', 'prev-chips');
  bindPanelFilter('pages-search', 'pages-body', 'pages-chips');
  bindPanelFilter('eps-search', 'eps-body', 'eps-chips');
});
(function () {
  var KEY = 'pl_overview_scroll';
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a') : null;
    if (!a) { return; }
    var href = a.getAttribute('href') || '';
    if (href.indexOf('site/') === 0) {
      try { sessionStorage.setItem(KEY, String(window.scrollY || window.pageYOffset || 0)); } catch (err) {}
    }
  });
  function restoreScroll() {
    try {
      var v = sessionStorage.getItem(KEY);
      if (v !== null) { window.scrollTo(0, parseInt(v, 10) || 0); }
    } catch (err) {}
  }
  window.addEventListener('load', restoreScroll);
  window.addEventListener('pageshow', restoreScroll);
  if ('IntersectionObserver' in window) {
    var links = document.querySelectorAll('.sidenav a');
    var map = {};
    for (var i = 0; i < links.length; i++) {
      var id = (links[i].getAttribute('href') || '').slice(1);
      var sec = document.getElementById(id);
      if (sec) { map[id] = links[i]; }
    }
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && map[en.target.id]) {
          for (var k = 0; k < links.length; k++) { links[k].classList.remove('active'); }
          map[en.target.id].classList.add('active');
        }
      });
    }, { rootMargin: '-10% 0px -75% 0px' });
    Object.keys(map).forEach(function (id) { obs.observe(document.getElementById(id)); });
  }
})();
</script>"""

HEIGHT_SCRIPT = """<script>
window.addEventListener('load', function () {
  var h = Math.max(document.documentElement.scrollHeight, document.body.scrollHeight);
  document.title = 'PL_HEIGHT=' + h;
});
</script>"""

MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
CODE_MD = re.compile(r"`([^`]+\.md)`")
WARNINGS = []


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def strip_code(s: str) -> str:
    s = (s or "").strip()
    if s.startswith("`") and s.endswith("`") and len(s) >= 2:
        s = s[1:-1]
    return s.strip()



def extract_path(cell: str) -> str:
    """Take the first backticked span as path when a cell has extra text."""
    m = re.search(r"`([^`]+)`", cell or "")
    if m:
        return m.group(1).strip()
    return strip_code(cell)

def plain(s: str) -> str:
    s = (s or "").strip()
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = s.replace("`", "").replace("**", "")
    s = re.sub(r"<br\s*/?>", "；", s)
    return s.strip()


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def md_target_to_html(target_rel: str) -> str:
    """Map a .learn-relative .md path to its output HTML path (relative to .learn)."""
    if target_rel.startswith("interfaces/"):
        target_rel = target_rel[len("interfaces/"):]
    return posixpath.join("overview", "site", target_rel[:-3] + ".html")


def make_rewrite(learn: str, src_dir_rel: str, current_html_rel: str):
    """Rewrite .md links into links to converted HTML pages under overview/site/."""
    cur_dir = posixpath.dirname(current_html_rel)

    def rewrite(url: str) -> str:
        if not url or url.startswith(("#", "http://", "https://", "mailto:", "data:")):
            return url
        path, _, anchor = url.partition("#")
        suffix = ("#" + anchor) if anchor else ""
        if not path.endswith(".md"):
            return url
        target = posixpath.normpath(posixpath.join(src_dir_rel, path))
        src_md = os.path.join(learn, *target.split("/"))
        if not os.path.isfile(src_md):
            WARNINGS.append(f"missing md target: {target} (from {current_html_rel})")
        html_rel = md_target_to_html(target)
        rel = posixpath.relpath(html_rel, cur_dir or ".")
        return rel + suffix

    return rewrite


def inline(text: str, rewrite=None) -> str:
    out = html.escape(text, quote=False)
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    out = re.sub(r"`([^`]+)`", stash, out)

    def image(m):
        alt, url = m.group(1), m.group(2)
        if rewrite:
            url = rewrite(url)
        return f'<img class="doc-img" src="{html.escape(url, quote=True)}" alt="{html.escape(alt, quote=True)}">'

    out = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", image, out)

    def link(m):
        label, url = m.group(1), m.group(2)
        if rewrite:
            url = rewrite(url)
        return f'<a href="{html.escape(url, quote=True)}">{label}</a>'

    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"&lt;br\s*/?&gt;", "<br>", out)
    out = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", out)
    return out


def split_row(line: str):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def is_table_sep(line: str) -> bool:
    return bool(re.match(r"^\s*\|[\s:|-]+\|\s*$", line))


def md_to_html(md: str, rewrite=None) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        s = raw.strip()
        if not s:
            i += 1
            continue

        if s.startswith("```"):
            lang = s[3:].strip().lower()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            if lang == "flow":
                out.append(render_flow("\n".join(buf)))
            else:
                out.append('<pre class="code"><code>' + html.escape("\n".join(buf)) + "</code></pre>")
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2), rewrite)}</h{lvl}>")
            i += 1
            continue

        if re.match(r"^(-{3,}|\*{3,})$", s):
            out.append("<hr>")
            i += 1
            continue

        if s.startswith("|") and i + 1 < n and is_table_sep(lines[i + 1]):
            headers = split_row(s)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            out.append(render_table(headers, rows, rewrite))
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append("<blockquote>" + md_to_html("\n".join(buf), rewrite) + "</blockquote>")
            continue

        if re.match(r"^\s*([-*+]|\d+\.)\s+", raw):
            ordered = bool(re.match(r"^\s*\d+\.\s+", raw))
            items = []
            while i < n and re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]):
                item = lines[i]
                cm = re.match(r"^\s*[-*+]\s+\[([ xX])\]\s+(.*)$", item)
                if cm:
                    mark = "☑ " if cm.group(1).lower() == "x" else "☐ "
                    items.append(f"<li>{mark}{inline(cm.group(2), rewrite)}</li>")
                else:
                    text = re.sub(r"^\s*([-*+]|\d+\.)\s+", "", item)
                    items.append(f"<li>{inline(text, rewrite)}</li>")
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue

        buf = [s]
        i += 1
        while i < n:
            t = lines[i].strip()
            if not t:
                break
            if re.match(r"^(#{1,6}\s|```|\||>|[-*+]\s|\d+\.\s)", t) or re.match(r"^(-{3,}|\*{3,})$", t):
                break
            buf.append(t)
            i += 1
        out.append("<p>" + inline(" ".join(buf), rewrite) + "</p>")
    return "\n".join(out)


FLOW_LINE_RE = re.compile(r"^((?:\d+-)+\d+|\d+)\s+(.+)$")


def render_flow(text: str) -> str:
    nodes = []
    for line in text.splitlines():
        t = line.strip()
        if not t:
            continue
        m = FLOW_LINE_RE.match(t)
        if m:
            num, label = m.group(1), m.group(2)
        else:
            num, label = "", t
        num_html = f'<span class="flow-num">{esc(num)}</span>' if num else ""
        nodes.append(f'<div class="flow-node">{num_html}<span class="flow-text">{inline(label)}</span></div>')
    if not nodes:
        return ""
    arrow = '<div class="flow-arrow">▼</div>'
    return '<div class="flow">' + arrow.join(nodes) + "</div>"


def split_h3(content: str):
    parts = []
    cur_title, cur = None, []
    in_code = False
    for line in content.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        if not in_code and line.startswith("### "):
            if cur_title is not None:
                parts.append((cur_title, "\n".join(cur).strip()))
            cur_title = line[4:].strip()
            cur = []
        else:
            cur.append(line)
    if cur_title is not None:
        parts.append((cur_title, "\n".join(cur).strip()))
    else:
        parts = [("", content.strip())]
    return parts


def render_folder_section(title: str, content: str, rewrite) -> str:
    parts = split_h3(content)
    if not parts:
        return ""
    out = [f'<section class="section" id="sec-folder"><h2>{esc(title)}</h2><div class="card folder-section">']
    first_title, first_body = parts[0]
    if first_title:
        out.append(f'<h3>{inline(first_title, rewrite)}</h3>')
    out.append(f'<div class="tree-first">{md_to_html(first_body, rewrite)}</div>')
    rest = parts[1:]
    if rest:
        out.append('<button type="button" class="toggle-btn" id="folder-toggle" onclick="toggleFolderExtra()">展开查看文件夹作用与文件作用及链路</button>')
        out.append('<div class="folder-extra" id="folder-extra" hidden>')
        for t, b in rest:
            if t:
                out.append(f'<h3>{inline(t, rewrite)}</h3>')
            out.append(f'<div class="tree-extra">{md_to_html(b, rewrite)}</div>')
        out.append('</div>')
    out.append('</div></section>')
    return "".join(out)


def render_table(headers, rows, rewrite=None) -> str:
    parts = ["<table><thead><tr>"]
    for h in headers:
        parts.append(f"<th>{inline(h, rewrite)}</th>")
    parts.append("</tr></thead><tbody>")
    for r in rows:
        parts.append("<tr>")
        for idx in range(len(headers)):
            cell = r[idx] if idx < len(r) else ""
            parts.append(f"<td>{inline(cell, rewrite)}</td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def split_sections(md: str):
    sections = []
    cur_title, cur = None, []
    in_code = False
    for line in md.replace("\r\n", "\n").split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        if not in_code and line.startswith("## "):
            if cur_title is not None:
                sections.append((cur_title, "\n".join(cur).strip()))
            cur_title = line[3:].strip()
            cur = []
        else:
            cur.append(line)
    if cur_title is not None:
        sections.append((cur_title, "\n".join(cur).strip()))
    return sections


def first_table(content: str):
    lines = content.split("\n")
    for idx, line in enumerate(lines):
        if line.strip().startswith("|") and idx + 1 < len(lines) and is_table_sep(lines[idx + 1]):
            headers = split_row(line)
            rows = []
            j = idx + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            return headers, rows
    return [], []


def rows_to_dicts(headers, rows):
    result = []
    for r in rows:
        r = list(r) + [""] * (len(headers) - len(r))
        result.append(dict(zip(headers, r)))
    return result


def get_col(d: dict, *names) -> str:
    for k, v in d.items():
        if any(n in k for n in names):
            return v
    return ""


def parse_detail(cell: str, rewrite):
    """Return (label, raw_md_link, rewritten_html_link)."""
    m = MD_LINK.search(cell or "")
    if m:
        label, raw = m.group(1), m.group(2)
        return label, raw, rewrite(raw)
    m = CODE_MD.search(cell or "")
    if m:
        raw = m.group(1)
        return posixpath.basename(raw)[:-3], raw, rewrite(raw)
    return None, None, None


def method_badge(method: str) -> str:
    m = (method or "ANY").strip().upper()
    cls = m if m in ("GET", "POST", "PUT", "PATCH", "DELETE") else "ANY"
    return f'<span class="m m-{cls}">{esc(m)}</span>'


DOC_NAV_JS = """<script>
(function () {
  var links = document.querySelectorAll('.doc-sidenav a');
  if ('IntersectionObserver' in window && links.length) {
    var map = {};
    for (var i = 0; i < links.length; i++) {
      var id = (links[i].getAttribute('href') || '').slice(1);
      var sec = document.getElementById(id);
      if (sec) { map[id] = links[i]; }
    }
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting && map[en.target.id]) {
          for (var k = 0; k < links.length; k++) { links[k].classList.remove('active'); }
          map[en.target.id].classList.add('active');
        }
      });
    }, { rootMargin: '-10% 0px -75% 0px' });
    Object.keys(map).forEach(function (id) { obs.observe(document.getElementById(id)); });
  }
})();
</script>"""


def doc_shell(title: str, body: str, back_href: str, nav_html: str = "") -> str:
    nav = ""
    if nav_html:
        nav = (
            '<aside class="doc-sidenav">'
            '<div class="sidenav-title">内容导航目录</div>'
            + nav_html +
            '</aside>'
        )
    nav_js = DOC_NAV_JS if nav_html else ""
    return (
        "<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{esc(title)}</title><style>{CSS}</style></head>"
        "<body>\n"
        f"<nav class=\"topbar\"><a class=\"back-btn\" href=\"{esc(back_href)}\">← 返回接口总览</a>"
        f"<span class=\"crumb\">{esc(title)}</span></nav>\n"
        f"<div class=\"doc-layout\">{nav}"
        f"<main class=\"doc\">{body}</main></div>\n"
        f"{nav_js}\n</body></html>\n"
    )


API_HEADING_RE = re.compile(r"\b(GET|POST|PUT|DELETE|PATCH)\s+(/[^\s`]*)", re.I)


def field_value(block: str, name: str) -> str:
    m = re.search(r"^\s*-\s*" + re.escape(name) + r"\s*[：:]\s*(.+)$", block, re.M)
    return m.group(1).strip() if m else ""


def parse_frontend_interfaces(learn: str, raw_link: str):
    """Parse interface subsections (e.g. '### 1. POST /api/chat — ...') of a page doc."""
    if not raw_link:
        return []
    target = posixpath.normpath(posixpath.join("overview", raw_link))
    md_path = os.path.join(learn, *target.split("/"))
    if not os.path.isfile(md_path):
        return []
    md = read_text(md_path)
    src_dir = posixpath.dirname(target)
    matches = list(re.finditer(r"^###\s+(.+)$", md, re.M))
    rows_out = []
    for idx, m in enumerate(matches):
        heading = m.group(1)
        hm = API_HEADING_RE.search(heading)
        if not hm:
            continue
        method = hm.group(1).upper()
        path = hm.group(2).rstrip("`")
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(md)
        block = md[start:end]
        fn = plain(field_value(block, "调用函数"))
        trigger = plain(field_value(block, "触发时机"))
        doc_line = field_value(block, "后端实现文档")
        link = ""
        lm = MD_LINK.search(doc_line or "")
        if lm:
            url = lm.group(2).split("#")[0]
            target_md = posixpath.normpath(posixpath.join(src_dir, url))
            if target_md.endswith(".md"):
                html_rel = md_target_to_html(target_md)
                link = posixpath.relpath(html_rel, "overview")
        rows_out.append({
            "front_name": fn,
            "method_path": method + " " + path,
            "trigger": trigger,
            "backend": method + " " + path,
            "backend_link": link,
        })
    return rows_out


def split_apis_cell(cell: str):
    parts = re.split(r"<br\s*/?>|、|;|；|\n", cell or "")
    return [plain(p) for p in parts if plain(p)]


def convert_detail_docs(learn: str):
    converted = []
    assets_src = os.path.join(learn, "interfaces", "assets")
    assets_dst = os.path.join(learn, "overview", "site", "assets")
    if os.path.isdir(assets_src):
        os.makedirs(os.path.dirname(assets_dst), exist_ok=True)
        if os.path.isdir(assets_dst):
            shutil.rmtree(assets_dst)
        shutil.copytree(assets_src, assets_dst)
    for sub in ("frontend-pages", "backend-apis"):
        src_dir = os.path.join(learn, "interfaces", sub)
        if not os.path.isdir(src_dir):
            continue
        out_root = os.path.join(learn, "overview", "site", sub)
        os.makedirs(out_root, exist_ok=True)
        for name in sorted(os.listdir(src_dir)):
            if not name.endswith(".md"):
                continue
            md = read_text(os.path.join(src_dir, name))
            out_rel = f"overview/site/{sub}/{name[:-3]}.html"
            rewrite = make_rewrite(learn, f"interfaces/{sub}", out_rel)
            body = md_to_html(md, rewrite)
            hm = re.search(r"^#\s+(.+)$", md, re.M)
            title = hm.group(1).strip() if hm else name[:-3]
            back = posixpath.relpath("overview/overview.html", posixpath.dirname(out_rel))
            nav_ids = []

            def _add_h2_id(m):
                sid = f"sec-{len(nav_ids) + 1}"
                plain_title = re.sub(r"<[^>]+>", "", m.group(1))
                nav_ids.append((sid, plain_title))
                return f'<h2 id="{sid}">{m.group(1)}</h2>'

            body = re.sub(r"<h2>(.*?)</h2>", _add_h2_id, body)
            nav_html = "".join(f'<a href="#{sid}">{esc(t)}</a>' for sid, t in nav_ids)
            with open(os.path.join(learn, *out_rel.split("/")), "w", encoding="utf-8") as f:
                f.write(doc_shell(title, body, back, nav_html))
            converted.append(out_rel)
    return converted




ALL_PAGE_JS = """<script>
function bindAllPage(cfg) {
  var input = document.getElementById(cfg.inputId);
  var list = document.getElementById(cfg.listId);
  var chipsWrap = document.getElementById(cfg.chipsId);
  var info = document.getElementById(cfg.infoId);
  var prevBtn = document.getElementById(cfg.prevId);
  var nextBtn = document.getElementById(cfg.nextId);
  var items = Array.prototype.slice.call(list.querySelectorAll('.all-item'));
  var page = 1;
  var pageSize = cfg.pageSize || 9;
  function activeTag(group) {
    var tags = chipsWrap.querySelectorAll('.chip');
    for (var i = 0; i < tags.length; i++) {
      if (tags[i].classList.contains('active') && tags[i].getAttribute('data-group') === group) {
        return tags[i].getAttribute('data-value') || '';
      }
    }
    return '';
  }
  function filtered() {
    var q = (input.value || '').toLowerCase();
    var m = activeTag('method');
    var pth = activeTag('path');
    var out = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var ds = (it.getAttribute('data-search') || '').toLowerCase();
      var dm = (it.getAttribute('data-method') || '').toUpperCase();
      var dp = (it.getAttribute('data-path') || '').toUpperCase();
      var okS = !q || ds.indexOf(q) >= 0;
      var okM = !m || (' ' + dm + ' ').indexOf(' ' + m + ' ') >= 0;
      var okP = !pth || dp === pth.toUpperCase();
      if (okS && okM && okP) { out.push(it); }
    }
    return out;
  }
  function apply() {
    var arr = filtered();
    var pages = Math.max(1, Math.ceil(arr.length / pageSize));
    if (page > pages) { page = pages; }
    if (page < 1) { page = 1; }
    for (var i = 0; i < items.length; i++) { items[i].style.display = 'none'; }
    var from = (page - 1) * pageSize;
    var to = Math.min(arr.length, from + pageSize);
    for (var j = from; j < to; j++) { arr[j].style.display = ''; }
    if (info) { info.textContent = '第 ' + page + ' / ' + pages + ' 页 · 共 ' + arr.length + ' 条'; }
    if (prevBtn) { prevBtn.disabled = page <= 1; }
    if (nextBtn) { nextBtn.disabled = page >= pages; }
  }
  input.addEventListener('input', function () { page = 1; apply(); });
  chipsWrap.addEventListener('click', function (e) {
    var ch = e.target && e.target.closest ? e.target.closest('.chip') : null;
    if (!ch) { return; }
    var group = ch.getAttribute('data-group') || '';
    var tags = chipsWrap.querySelectorAll('.chip[data-group="' + group + '"]');
    for (var i = 0; i < tags.length; i++) { tags[i].classList.remove('active'); }
    ch.classList.add('active');
    page = 1;
    apply();
  });
  if (prevBtn) { prevBtn.addEventListener('click', function () { page--; apply(); }); }
  if (nextBtn) { nextBtn.addEventListener('click', function () { page++; apply(); }); }
  apply();
}
</script>"""


def all_page_shell(project: str, page_title: str, chips_html: str, list_html: str) -> str:
    return (
        "<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{esc(project)} · {esc(page_title)}</title><style>{CSS}</style></head>"
        "<body>\n"
        f"<nav class=\"topbar\"><a class=\"back-btn\" href=\"overview.html\">← 返回接口总览</a>"
        f"<span class=\"crumb\">{esc(page_title)}</span></nav>\n"
        '<div class="wrap" style="padding-top:16px">'
        f'<section class="section" style="margin-top:6px"><h2>{esc(page_title)}</h2>'
        '<div class="card filter-card">'
        '<div class="panel-tools">'
        '<input id="all-search" class="search-input" placeholder="搜索请求方法、路径、一级地址或功能说明">'
        f'<div class="chips" id="all-chips">{chips_html}</div>'
        '</div></div>'
        f'<div id="all-list" class="all-grid all-list">{list_html}</div>'
        '<div class="pager">'
        '<button id="pager-prev" class="pager-btn" type="button">上一页</button>'
        '<span id="pager-info" class="pager-info"></span>'
        '<button id="pager-next" class="pager-btn" type="button">下一页</button>'
        '</div>'
        '</section></div>'
        + ALL_PAGE_JS +
        '<script>bindAllPage({inputId:"all-search",listId:"all-list",chipsId:"all-chips",infoId:"pager-info",prevId:"pager-prev",nextId:"pager-next",pageSize:9});</script>'

        "\n</body></html>\n"
    )


def path_prefix(path: str) -> str:
    p = strip_code(str(path or '')).split('?')[0].strip()
    if not p.startswith('/'):
        return ''
    segs = [x for x in p.split('/') if x]
    return '/' + segs[0] if segs else '/'


def path_prefixes_from_apis(apis_text: str):
    text = plain(str(apis_text or ''))
    prefixes = []
    for m in re.finditer(r'\b(GET|POST|PUT|DELETE|PATCH)\s+(/[A-Za-z0-9_{}.\-]*)', text, re.I):
        prefixes.append(path_prefix(m.group(2)))
    return prefixes


def build_all_pages(learn: str, root: str, project: str, pages, endpoints, page_data):
    outdir = os.path.join(learn, "overview")
    methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]

    def chips_block(prefixes):
        method_chips = '<span class="chip-group-label">方法</span>'
        method_chips += '<span class="chip active" data-group="method" data-value="">全部</span>'
        for m in methods:
            method_chips += f'<span class="chip" data-group="method" data-value="{m}">{m}</span>'
        path_chips = '<span class="chip-group-label">一级地址</span>'
        path_chips += '<span class="chip active" data-group="path" data-value="">全部</span>'
        for pf in prefixes:
            path_chips += f'<span class="chip" data-group="path" data-value="{esc(pf)}">{esc(pf)}</span>'
        return method_chips + path_chips

    # collect all path prefixes across the three datasets
    all_prefixes = set()
    page_prefix = {}
    for p in pages:
        pf = path_prefix(strip_code(p.get("route") or ""))
        api_pf = path_prefixes_from_apis(p.get("apis") or '')
        all_pf = [x for x in ([pf] if pf else []) + api_pf if x]
        page_prefix[p["name"]] = all_pf
        all_prefixes.update(all_pf)
    endpoint_prefix = {}
    for ep in endpoints:
        pf = path_prefix(ep.get("path") or '')
        endpoint_prefix[ep["path"]] = pf
        if pf:
            all_prefixes.add(pf)
    iface_prefix = {}
    for key, d in page_data.items():
        for it in d.get("interfaces") or []:
            pf = path_prefix(extract_path(it.get("backend") or it.get("method_path") or ''))
            iface_prefix[key] = iface_prefix.get(key, [])
            if pf:
                iface_prefix[key].append(pf)
                all_prefixes.add(pf)

    prefixes_sorted = sorted(all_prefixes, key=lambda x: (x != '/', x))
    chips_html = chips_block(prefixes_sorted)

    # --- all pages ---
    items = []
    for p in pages:
        label = f'<a href="{esc(p["link"])}">{esc(p["name"])}</a>' if p["link"] else esc(p["name"])
        search = plain(' '.join([p["name"], strip_code(p["route"]), strip_code(p["file"]), p["apis"]])).lower()
        methods_p = sorted(set(re.findall(r'GET|POST|PUT|DELETE|PATCH', (p["apis"] or '').upper())))
        paths_p = sorted(set(page_prefix.get(p["name"]) or []))
        items.append(
            f'<div class="item all-item" data-method="{" ".join(methods_p)}" data-path="{" ".join(paths_p)}" data-search="{esc(search)}">'
            f'<div class="title">{label}</div>'
            f'<div class="meta">路由：{inline(p["route"])} · 文件：{inline(p["file"])}</div>'
            f'<div class="meta">调用的后端接口：{inline(p["apis"])}</div>'
            "</div>"
        )
    list_html = "".join(items) or '<p class="hint">暂无前端页面记录</p>'
    with open(os.path.join(outdir, "all-pages.html"), "w", encoding="utf-8") as f:
        f.write(all_page_shell(project, "全部前端页面", chips_html, list_html))

    # --- all interfaces (aggregated per-page interfaces) ---
    items = []
    for key in sorted(page_data.keys(), key=lambda k: int(k) if k.isdigit() else 0):
        d = page_data[key]
        page_link = d.get("link") or ""
        for it in d.get("interfaces") or []:
            search = plain(' '.join([it.get("method_path") or "", it.get("trigger") or "", d.get("name") or ""])).lower()
            method = first_word(it.get("method_path") or it.get("backend") or "")
            mp = it.get("method_path") or it.get("backend") or ''
            mp_tokens = mp.split()
            mp_path = mp_tokens[1] if len(mp_tokens) >= 2 else ''
            pf = path_prefix(mp_path)
            api_html = method_badge(first_word(mp)) + (f'<code>{esc(mp_path)}</code>' if mp_path else '')
            page_html = f'<a href="{esc(page_link)}">{esc(d.get("name") or "")}</a>' if page_link else esc(d.get("name") or "")
            link_html = f'<a class="prev-link" href="{esc(it["backend_link"])}">查看后端接口实现</a>' if it.get("backend_link") else ""
            items.append(
                f'<div class="item all-item" data-method="{esc(method)}" data-path="{esc(pf)}" data-search="{esc(search)}">'
                f'<div class="title">{api_html}</div>'
                f'<div class="meta">所属页面：{page_html}</div>'
                f'<div class="meta">触发时机：{esc(it.get("trigger") or "暂无触发时机说明")}</div>'
                + link_html +
                "</div>"
            )
    list_html = "".join(items) or '<p class="hint">暂无接口记录</p>'
    with open(os.path.join(outdir, "all-interfaces.html"), "w", encoding="utf-8") as f:
        f.write(all_page_shell(project, "全部接口预览", chips_html, list_html))

    # --- all endpoints ---
    items = []
    for ep in endpoints:
        label = f'<a href="{esc(ep["link"])}"><code>{esc(ep["path"])}</code></a>' if ep["link"] else f'<code>{esc(ep["path"])}</code>'
        detail = f'<a href="{esc(ep["link"])}">查看接口详解</a>' if ep["link"] else "暂无详情文档"
        search = plain(' '.join([ep["method"], ep["path"], ep["func"], strip_code(ep["handler"])])).lower()
        items.append(
            f'<div class="item all-item" data-method="{esc(ep["method"])}" data-path="{esc(endpoint_prefix.get(ep["path"]) or "")}" data-search="{esc(search)}">'
            f'<div class="title">{method_badge(ep["method"])}{label}</div>'
            f'<div class="meta">功能说明：{inline(ep["func"])}</div>'
            f'<div class="meta">Handler 位置：{inline(ep["handler"])}</div>'
            f'<div class="meta">{detail}</div>'
            "</div>"
        )
    list_html = "".join(items) or '<p class="hint">暂无后端接口记录</p>'
    with open(os.path.join(outdir, "all-endpoints.html"), "w", encoding="utf-8") as f:
        f.write(all_page_shell(project, "全部后端接口", chips_html, list_html))


def first_word(text: str) -> str:
    t = str(text or '').strip().split(' ')[0] if str(text or '').strip() else ''
    return t.upper() if t else 'ANY'


def build_overview(learn: str, root: str) -> str:
    overview = read_text(os.path.join(learn, "overview", "overview.md"))
    sections = split_sections(overview)
    rewrite = make_rewrite(learn, "overview", "overview/overview.html")

    pages = []
    endpoints = []
    folder_sections = []

    for title, content in sections:
        if "前端页面" in title and "API" not in title:
            headers, rows = first_table(content)
            for d in rows_to_dicts(headers, rows):
                label, raw_link, link = parse_detail(get_col(d, "详情"), rewrite)
                name = get_col(d, "页面名称", "页面")
                if MD_LINK.search(name):
                    name = MD_LINK.search(name).group(1)
                pages.append({
                    "name": plain(name),
                    "route": get_col(d, "路由"),
                    "file": get_col(d, "页面文件"),
                    "apis": get_col(d, "调用的后端接口"),
                    "raw_link": raw_link,
                    "link": link,
                })
        elif "后端接口" in title and "总览" not in title and "调用" not in title:
            headers, rows = first_table(content)
            for d in rows_to_dicts(headers, rows):
                label, raw_link, link = parse_detail(get_col(d, "详情"), rewrite)
                raw_method = strip_code(get_col(d, "请求方法", "方法")).upper()
                method = raw_method.split()[0] if raw_method.split() else "ANY"
                endpoints.append({
                    "method": method,
                    "path": extract_path(get_col(d, "接口路径", "路径")),
                    "func": get_col(d, "功能"),
                    "handler": get_col(d, "Handler"),
                    "link": link,
                })
        elif "文件夹" in title or "文件链路" in title:
            folder_sections.append((title, content))

    # --- per-page interface list for the preview panel ---
    page_data = {}
    for i, p in enumerate(pages):
        items = parse_frontend_interfaces(learn, p["raw_link"])
        if not items:
            for part in split_apis_cell(p["apis"]):
                items.append({
                    "front_name": "",
                    "method_path": "",
                    "trigger": "",
                    "backend": part,
                    "backend_link": "",
                })
        page_data[str(i)] = {
            "name": p["name"],
            "route": strip_code(p["route"]),
            "file": strip_code(p["file"]),
            "link": p["link"] or "",
            "interfaces": items,
        }

    # --- left: page cards with "预览接口" button ---
    page_cards = []
    for i, p in enumerate(pages):
        title_html = (
            f'<a href="{esc(p["link"])}">{esc(p["name"])}</a>' if p["link"] else esc(p["name"])
        )
        meta_parts = []
        if strip_code(p["route"]):
            meta_parts.append("路由：" + inline(p["route"]))
        if strip_code(p["file"]):
            meta_parts.append("文件：" + inline(p["file"]))
        count = len(page_data[str(i)]["interfaces"])
        search_text = plain(' '.join([p["name"], strip_code(p["route"]), strip_code(p["file"]), p["apis"]])).lower()
        methods = sorted(set(re.findall(r'GET|POST|PUT|DELETE|PATCH', (p["apis"] or '').upper())))
        page_cards.append(
            f'<div class="item page-card" data-page="{i}" data-method="{" ".join(methods)}" data-search="{esc(search_text)}">'
            f'<div class="title">{title_html}</div>'
            f'<div class="meta">{" · ".join(meta_parts)}</div>'
            f'<button type="button" class="btn" onclick="previewPage({i})">预览接口（{count} 个）</button>'
            "</div>"
        )

    # --- right: endpoint cards ---
    ep_cards = []
    for ep in endpoints:
        path_html = (
            f'<a href="{esc(ep["link"])}"><code>{esc(ep["path"])}</code></a>'
            if ep["link"] else f'<code>{esc(ep["path"])}</code>'
        )
        ep_search = plain(' '.join([ep["method"], ep["path"], ep["func"], strip_code(ep["handler"])])).lower()
        ep_cards.append(
            f'<div class="item" data-method="{esc(ep["method"])}" data-search="{esc(ep_search)}">'
            f'<div class="title">{method_badge(ep["method"])}{path_html}</div>'
            f'<div class="meta">功能说明：{inline(ep["func"])}</div>'
            f'<div class="meta">Handler 位置：{inline(ep["handler"])}</div></div>'
        )

    pages_panel_body = "".join(page_cards) or '<p class="hint">暂无前端页面记录</p>'
    eps_panel_body = "".join(ep_cards) or '<p class="hint">暂无后端接口记录</p>'
    chips_html = (
        '<span class="chip active" data-method="">全部</span>'
        '<span class="chip" data-method="GET">GET</span>'
        '<span class="chip" data-method="POST">POST</span>'
        '<span class="chip" data-method="PUT">PUT</span>'
        '<span class="chip" data-method="DELETE">DELETE</span>'
        '<span class="chip" data-method="PATCH">PATCH</span>'
    )
    pages_tools = ('<div class="panel-tools">'
                   '<input id="pages-search" class="search-input" placeholder="搜索页面名称、路由、文件或调用的接口">'
                   '<div class="chips" id="pages-chips"><span class="chip active" data-method="">全部</span></div>'
                   '</div>')
    api_tools = ('<div class="panel-tools">'
                 '<input id="__ID__-search" class="search-input" placeholder="搜索请求方法、路径或功能说明">'
                 '<div class="chips" id="__ID__-chips">' + chips_html + '</div>'
                 '</div>')
    prev_tools = api_tools.replace('__ID__', 'prev')
    eps_tools = api_tools.replace('__ID__', 'eps')
    diagram = (
        '<div class="grid3">'
        '<div class="panel">'
        f'<div class="panel-head"><p class="panel-title">前端页面（{len(pages)}）</p><a class="all-btn" href="all-pages.html">全部</a></div>'
        + pages_tools +
        f'<div class="panel-body" id="pages-body">{pages_panel_body}</div>'
        '</div>'
        '<div class="panel preview-panel">'
        '<div class="panel-head"><p class="panel-title">接口预览</p><a class="all-btn" href="all-interfaces.html">全部</a></div>'
        + prev_tools +
        '<div class="panel-body" id="preview-body"><p class="hint">点击左侧页面卡片上的「预览接口」按钮，这里会列出该页面的全部接口。</p></div>'
        '</div>'
        '<div class="panel">'
        f'<div class="panel-head"><p class="panel-title">后端接口（{len(endpoints)}）</p><a class="all-btn" href="all-endpoints.html">全部</a></div>'
        + eps_tools +
        f'<div class="panel-body" id="eps-body">{eps_panel_body}</div>'
        '</div>'
        '</div>'
    )

    # --- tables ---
    page_table_rows = []
    for p in pages:
        label = f'<a href="{esc(p["link"])}">{esc(p["name"])}</a>' if p["link"] else esc(p["name"])
        detail = f'<a href="{esc(p["link"])}">查看页面详解</a>' if p["link"] else "暂无详情文档"
        page_table_rows.append(
            "<tr>"
            f"<td>{label}</td><td>{inline(p['route'])}</td><td>{inline(p['file'])}</td>"
            f"<td>{inline(p['apis'])}</td><td>{detail}</td>"
            "</tr>"
        )
    pages_table = (
        '<div class="card"><table><thead><tr><th>页面名称说明</th><th>页面路由地址</th><th>页面文件路径</th>'
        "<th>调用的后端接口</th><th>详情文档链接</th></tr></thead><tbody>"
        + ("".join(page_table_rows) or '<tr><td colspan="5">暂无前端页面记录</td></tr>')
        + "</tbody></table></div>"
    )

    ep_table_rows = []
    for ep in endpoints:
        label = f'<a href="{esc(ep["link"])}">{esc(ep["path"])}</a>' if ep["link"] else esc(ep["path"])
        detail = f'<a href="{esc(ep["link"])}">查看接口详解</a>' if ep["link"] else "暂无详情文档"
        ep_table_rows.append(
            "<tr>"
            f"<td>{method_badge(ep['method'])}</td><td><code>{label}</code></td>"
            f"<td>{inline(ep['func'])}</td><td>{inline(ep['handler'])}</td><td>{detail}</td>"
            "</tr>"
        )
    ep_table = (
        '<div class="card"><table><thead><tr><th>请求方法类型</th><th>接口路径地址</th><th>接口功能说明</th>'
        "<th>Handler 位置说明</th><th>详情文档链接</th></tr></thead><tbody>"
        + ("".join(ep_table_rows) or '<tr><td colspan="5">暂无后端接口记录</td></tr>')
        + "</tbody></table></div>"
    )

    # --- folder & file link map sections ---
    folder_html_parts = []
    for title, content in folder_sections:
        folder_html_parts.append(render_folder_section(title, content, rewrite))
    folder_html = "".join(folder_html_parts)

    # --- README (learning map + implementation chain) ---
    readme = read_text(os.path.join(learn, "README.md"))
    if readme.startswith("# "):
        readme = re.sub(r"^#\s+.*\n", "", readme, count=1)
    readme_html = md_to_html(readme, make_rewrite(learn, "", "overview/overview.html")) if readme.strip() else ""
    readme_section = (
        f'<section class="section" id="sec-readme"><h2>学习地图与实现链路</h2><div class="card">{readme_html}</div></section>'
        if readme_html else ""
    )

    # --- detail doc directory ---
    doc_links = []
    for sub, label in (("frontend-pages", "前端页面文档"), ("backend-apis", "后端接口文档")):
        d = os.path.join(learn, "overview", "site", sub)
        if not os.path.isdir(d):
            continue
        items = []
        for name in sorted(os.listdir(d)):
            if not name.endswith(".html"):
                continue
            title = name[:-5]
            items.append(f'<li><a href="site/{sub}/{esc(name)}">{esc(title)}</a></li>')
        if items:
            doc_links.append(
                f'<div class="card"><p class="col-title">{label}</p><ul>{"".join(items)}</ul></div>'
            )

    project = os.path.basename(root) or root
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    linked_pages = sum(1 for v in page_data.values() if v["interfaces"])
    page_data_json = json.dumps(page_data, ensure_ascii=False).replace("</", "<\\/")
    preview_js = PREVIEW_JS.replace("__PAGE_DATA__", page_data_json)

    body = f"""
<div class="layout">
  <aside class="sidenav">
    <div class="sidenav-title">页面导航目录</div>
    <a href="#sec-diagram">接口全景图预览</a>
    <a href="#sec-pages">前端页面总表</a>
    <a href="#sec-endpoints">后端接口总表</a>
    <a href="#sec-docs">文档目录</a>
    <a href="#sec-folder">文件夹与文件链路</a>
    <a href="#sec-readme">学习地图与实现链路</a>
  </aside>
  <div class="wrap">
    <header class="hero">
      <h1>{esc(project)} · 接口总览</h1>
      <p>按“总览实现链路、接口总览、前端页面接口详解、后端接口实现链路”顺序组织的学习地图 · 生成于 {now}</p>
      <div class="stats">
        <div class="stat"><b>{len(pages)}</b>前端页面</div>
        <div class="stat"><b>{len(endpoints)}</b>后端接口</div>
        <div class="stat"><b>{linked_pages}</b>已关联接口的页面</div>
      </div>
    </header>

    <section class="section" id="sec-diagram">
      <h2>接口全景图（点击「预览接口」查看该页面全部接口）</h2>
      <div class="card">{diagram}</div>
    </section>

    <section class="section" id="sec-pages">
      <h2>前端页面总表</h2>
      {pages_table}
    </section>

    <section class="section" id="sec-endpoints">
      <h2>后端接口总表</h2>
      {ep_table}
    </section>

    <section class="section" id="sec-docs">
      <h2>文档目录</h2>
      <div class="grid">{''.join(doc_links) or '<div class="card">暂无已生成的详情文档</div>'}</div>
    </section>

    {folder_html}

    {readme_section}
  </div>
</div>
{preview_js}
{HEIGHT_SCRIPT}
"""
    page = (
        "<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{esc(project)} · 接口总览</title><style>{CSS}</style></head>"
        f"<body>\n{body}\n</body></html>\n"
    )
    out = os.path.join(learn, "overview", "overview.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    build_all_pages(learn, root, project, pages, endpoints, page_data)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Build clickable HTML overview from .learn/")
    parser.add_argument("root", help="project root (containing .learn/)")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    learn = os.path.join(root, ".learn")
    if not os.path.isdir(learn):
        print(f"error: {learn} not found", file=sys.stderr)
        return 2
    overview_md = os.path.join(learn, "overview", "overview.md")
    if not os.path.isfile(overview_md):
        print(f"error: {overview_md} not found (write overview/overview.md first)", file=sys.stderr)
        return 2

    converted = convert_detail_docs(learn)
    out = build_overview(learn, root)

    for w in WARNINGS:
        print("warning:", w, file=sys.stderr)
    print(f"built {out} ({len(converted)} detail pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
