#!/usr/bin/env python3
"""Export ```flow fenced blocks from .learn markdown to standalone SVG flowcharts,
and replace each flow block in the Markdown with an image reference.

Usage:
    python export_flowcharts.py <project_root>

Reads:   <project_root>/.learn/**/*.md (except overview/site)
Writes:  <project_root>/.learn/interfaces/assets/flowcharts/<name>.svg
Updates: the source .md file replaces the ```flow block with ![alt](relative.svg)

Two flow formats are supported inside the ```flow fence:

1) Standard flowchart (JSON) -- use this for real flowcharts with decisions/branches:

```flow
{
  "nodes": [
    {"id": "s", "type": "start", "text": "开始"},
    {"id": "1-1", "type": "process", "label": "1-1", "text": "校验请求参数"},
    {"id": "d1", "type": "decision", "label": "1-2", "text": "参数是否合法"},
    {"id": "ok", "type": "process", "label": "2-1", "text": "继续业务处理"},
    {"id": "bad", "type": "process", "label": "2-2", "text": "返回参数错误"},
    {"id": "e", "type": "end", "text": "结束"}
  ],
  "edges": [
    {"from": "s", "to": "1-1"},
    {"from": "1-1", "to": "d1"},
    {"from": "d1", "to": "ok", "label": "合法"},
    {"from": "d1", "to": "bad", "label": "不合法"},
    {"from": "ok", "to": "e"},
    {"from": "bad", "to": "e"}
  ]
}
```

   Node types: start / end (red pills), process (white box, dark-red border),
   decision (dark-red diamond, branches get labels). Edges may point backwards (loops).

2) Legacy linear lines (kept for backwards compatibility):

```flow
1-1 确定请求契约
1-2 设计返回模型
```

Style follows references/flowchart-style.md. Standard library only. Run this BEFORE build_overview.py.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import unicodedata

FLOW_RE = re.compile(r"```flow[ \t]*\n(.*?)```", re.S)
FLOW_LINE_RE = re.compile(r"^((?:\d+-)+\d+|\d+)\s+(.+)$")
FONT = "-apple-system, 'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif"

RED = "#a61b1b"
RED_DARK = "#7f1414"
PANEL = "#f2f2f2"
BORDER = "#c62828"
INK = "#1f1f1f"
ARROW = "#333333"


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def text_em(ch: str) -> float:
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 1.0
    if ch == " ":
        return 0.35
    return 0.58


def wrap_label(text: str, max_em: float = 34.0):
    lines = []
    cur = ""
    w = 0.0
    for ch in text:
        cw = text_em(ch)
        if w + cw > max_em and cur:
            lines.append(cur)
            cur = ch
            w = cw
        else:
            cur += ch
            w += cw
    if cur:
        lines.append(cur)
    return lines or [""]


def parse_nodes(flow_text: str):
    """Legacy line format: '1-1 节点文字' -> (label, text)."""
    nodes = []
    for line in flow_text.splitlines():
        t = line.strip()
        if not t:
            continue
        m = FLOW_LINE_RE.match(t)
        if m:
            nodes.append((m.group(1), m.group(2)))
        else:
            nodes.append(("", t))
    return nodes


def linear_graph(flow_text: str) -> dict:
    nodes = [{"id": "start", "type": "start", "text": "开始"}]
    edges = []
    prev = "start"
    for i, (label, text) in enumerate(parse_nodes(flow_text), 1):
        nid = f"n{i}"
        nodes.append({"id": nid, "type": "process", "label": label, "text": text})
        edges.append({"from": prev, "to": nid})
        prev = nid
    nodes.append({"id": "end", "type": "end", "text": "结束"})
    edges.append({"from": prev, "to": "end"})
    return {"nodes": nodes, "edges": edges}


def parse_flow_block(flow_text: str) -> dict:
    t = flow_text.strip()
    if t.startswith("{"):
        data = json.loads(t)
        return data
    return linear_graph(t)


# --------------------------------------------------------------------------- layout

def _wrap_node_text(n: dict, max_em: float):
    return wrap_label(n.get("text") or "", max_em)


def _node_size(n: dict, max_em_proc=17.5, max_em_dec=11.5):
    typ = n.get("type", "process")
    if typ in ("start", "end"):
        return 96, 36, [n.get("text") or ("开始" if typ == "start" else "结束")]
    if typ == "decision":
        label = n.get("label") or ""
        text = n.get("text") or ""
        full = (label + " " + text).strip() if label else text
        lines = wrap_label(full, max_em_dec)
        h = max(96, 34 + len(lines) * 18)
        return 250, h, lines
    label = n.get("label") or ""
    lines = wrap_label(n.get("text") or "", max_em_proc)
    h = max(50, 24 + len(lines) * 20)
    return 310, h, lines


def _layout_graph(nodes, edges, start_id):
    ids = [n["id"] for n in nodes]
    nid2 = {n["id"]: n for n in nodes}
    succ = {i: [] for i in ids}
    pred = {i: [] for i in ids}
    for e in edges:
        succ.setdefault(e["from"], []).append(e)
        pred.setdefault(e["to"], []).append(e)

    # classify back edges by DFS from start
    color = {}
    back = set()

    def dfs(u):
        color[u] = 1
        for e in succ.get(u, []):
            v = e["to"]
            if v not in nid2:
                continue
            if color.get(v) == 1:
                back.add(id(e))
            elif color.get(v) is None:
                dfs(v)
        color[u] = 2

    if start_id in nid2:
        dfs(start_id)
    for i in ids:
        if color.get(i) is None:
            dfs(i)

    # rank = longest path (ignore back edges)
    NEG = -10 ** 6
    rank = {i: NEG for i in ids}
    rank[start_id] = 0
    for _ in range(len(ids) + 2):
        changed = False
        for e in edges:
            if id(e) in back:
                continue
            a, b = e["from"], e["to"]
            if a in rank and b in rank and rank[a] > NEG and rank[b] < rank[a] + 1:
                rank[b] = rank[a] + 1
                changed = True
        if not changed:
            break
    # unreachable nodes: give them ranks from 0
    for i in ids:
        if rank[i] == NEG:
            rank[i] = 0
    for e in edges:
        if id(e) in back:
            continue
        a, b = e["from"], e["to"]
        if a in rank and b in rank and rank[b] < rank[a] + 1:
            rank[b] = rank[a] + 1

    ranks = sorted(set(rank.values()))
    orders = {r: [i for i in ids if rank[i] == r] for r in ranks}

    # barycenter passes
    for _ in range(4):
        for k in range(1, len(ranks)):
            r, pr = ranks[k], ranks[k - 1]
            prev_pos = {i: idx for idx, i in enumerate(orders[pr])}
            orders[r].sort(key=lambda i: (sum(prev_pos.get(e["from"], -1) for e in pred.get(i, [])) /
                                           max(1, len(pred.get(i, [])))) if pred.get(i) else 999)
        for k in range(len(ranks) - 2, -1, -1):
            r, nr = ranks[k], ranks[k + 1]
            next_pos = {i: idx for idx, i in enumerate(orders[nr])}
            orders[r].sort(key=lambda i: (sum(next_pos.get(e["to"], -1) for e in succ.get(i, [])) /
                                           max(1, len(succ.get(i, [])))) if succ.get(i) else 999)

    sizes = {n["id"]: _node_size(n) for n in nodes}
    widths = {i: sizes[i][0] for i in ids}
    heights = {i: sizes[i][1] for i in ids}
    hgap = 56

    max_row_w = 0
    for r in ranks:
        row = orders[r]
        total = sum(widths[i] for i in row) + hgap * max(0, len(row) - 1)
        max_row_w = max(max_row_w, total)
    width = max(920, int(max_row_w + 170))
    center = width / 2

    # y layout
    panel_y = 56
    top_start = panel_y + 86
    gap_y = 62
    row_top = {}
    yc = top_start
    for r in ranks:
        rh = max(heights[i] for i in orders[r])
        row_top[r] = yc
        yc += rh + gap_y
    content_bottom = yc - gap_y

    pos = {}
    for r in ranks:
        row = orders[r]
        total = sum(widths[i] for i in row) + hgap * max(0, len(row) - 1)
        x = center - total / 2
        rh = max(heights[i] for i in orders[r])
        for i in row:
            w, h = widths[i], heights[i]
            y = row_top[r] + (rh - h) / 2
            pos[i] = {"x": x, "y": y, "w": w, "h": h, "cx": x + w / 2, "cy": y + h / 2}
            x += w + hgap

    total_h = int(content_bottom + 34)
    return width, total_h, panel_y, pos, sizes, back, succ, pred, rank


def _edge_arrow(points, label, is_back, width):
    pass


def render_graph_svg(doc_title: str, panel_title: str, graph: dict):
    nodes_in = list(graph.get("nodes") or [])
    edges = [e for e in (graph.get("edges") or []) if e.get("from") is not None and e.get("to") is not None]
    nodes = []
    for n in nodes_in:
        typ = str(n.get("type") or "process").lower()
        if typ not in ("start", "end", "process", "decision"):
            typ = "process"
        nodes.append({
            "id": str(n["id"]),
            "type": typ,
            "label": str(n.get("label") or ""),
            "text": str(n.get("text") or ""),
        })
    if not nodes:
        return "", 0
    ids = [n["id"] for n in nodes]
    # auto add start / end when missing
    if not any(n["type"] == "start" for n in nodes):
        nodes.insert(0, {"id": "__start", "type": "start", "label": "", "text": "开始"})
        firsts = [n["id"] for n in nodes[1:] if not any(e["to"] == n["id"] for e in edges)]
        for f in firsts[:1]:
            edges.append({"from": "__start", "to": f})
    if not any(n["type"] == "end" for n in nodes):
        nodes.append({"id": "__end", "type": "end", "label": "", "text": "结束"})
        outs = set(e["from"] for e in edges)
        for n in nodes:
            if n["id"] in outs or n["id"] == "__end":
                continue
            edges.append({"from": n["id"], "to": "__end"})
    ids = [n["id"] for n in nodes]
    # drop edges referencing unknown ids
    edges = [e for e in edges if e["from"] in ids and e["to"] in ids]
    for e in edges:
        e["from"] = str(e["from"])
        e["to"] = str(e["to"])
        e["label"] = str(e.get("label") or "")

    start_id = next((n["id"] for n in nodes if n["type"] == "start"), ids[0])
    width, total_h, panel_y, pos, sizes, back, succ, pred, rank = _layout_graph(nodes, edges, start_id)
    nid2 = {n["id"]: n for n in nodes}
    panel_x = 26
    panel_w = width - 52

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" role="img">',
        f'<rect width="{width}" height="{total_h}" fill="#ffffff"/>',
    ]
    if doc_title:
        parts.append(
            f'<text x="24" y="36" font-family="{FONT}" font-size="23" font-weight="700" fill="{RED_DARK}">{esc(doc_title)}</text>'
        )
    parts.append(
        f'<rect x="{panel_x}" y="{panel_y}" width="{panel_w}" height="{total_h - panel_y - 14}" rx="18" fill="{PANEL}" stroke="#dcdcdc" stroke-width="1"/>'
    )
    if panel_title:
        parts.append(
            f'<text x="{width / 2:.1f}" y="{panel_y + 36}" text-anchor="middle" font-family="{FONT}" font-size="19" font-weight="700" fill="#333333">{esc(panel_title)}</text>'
        )

    # incoming offsets for merging edges into the same target top
    incoming = {}
    for e in edges:
        if id(e) in back:
            continue
        incoming.setdefault(e["to"], []).append(e)
    target_offsets = {}
    for tid, es in incoming.items():
        es_sorted = sorted(es, key=lambda e: pos[e["from"]]["cx"])
        n = len(es_sorted)
        for idx, e in enumerate(es_sorted):
            target_offsets[id(e)] = (idx - (n - 1) / 2.0) * 26 if n > 1 else 0.0

    # ---------- edges ----------
    for e in edges:
        s = pos[e["from"]]
        t = pos[e["to"]]
        label = e.get("label") or ""
        is_back = id(e) in back or (t["y"] + t["h"] / 2) <= (s["y"] + s["h"] / 2)
        if is_back:
            x_out = width - 38
            sy = s["y"] + s["h"] / 2
            ty = t["y"] + t["h"] / 2
            sx = s["x"] + s["w"]
            tx = t["x"] + t["w"]
            parts.append(
                f'<path d="M {sx:.1f} {sy:.1f} L {x_out:.1f} {sy:.1f} L {x_out:.1f} {ty:.1f} L {tx + 9:.1f} {ty:.1f}" fill="none" stroke="{ARROW}" stroke-width="1.8"/>'
            )
            parts.append(
                f'<polygon points="{tx + 9:.1f},{ty - 5:.1f} {tx + 9:.1f},{ty + 5:.1f} {tx:.1f},{ty:.1f}" fill="{ARROW}"/>'
            )
            if label:
                lx, ly = x_out - 8, (sy + ty) / 2
                parts.append(
                    f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="end" font-family="{FONT}" font-size="13" font-weight="600" fill="{ARROW}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(label)}</text>'
                )
            continue

        # long forward edge (skips ranks): route around left or right margin to avoid crossing nodes
        if rank.get(e["to"], 0) - rank.get(e["from"], 0) > 1:
            if s["cx"] <= width / 2:
                x_out = 40
                sy0 = s["y"] + s["h"] / 2
                ty0 = t["y"] + t["h"] / 2
                sx0 = s["x"]
                parts.append(
                    f'<path d="M {sx0:.1f} {sy0:.1f} L {x_out:.1f} {sy0:.1f} L {x_out:.1f} {ty0:.1f} L {t["x"] - 9:.1f} {ty0:.1f}" fill="none" stroke="{ARROW}" stroke-width="1.8"/>'
                )
                parts.append(
                    f'<polygon points="{t["x"] - 9:.1f},{ty0 - 5:.1f} {t["x"] - 9:.1f},{ty0 + 5:.1f} {t["x"]:.1f},{ty0:.1f}" fill="{ARROW}"/>'
                )
                if label:
                    parts.append(
                        f'<text x="{x_out + 8:.1f}" y="{(sy0 + ty0) / 2:.1f}" text-anchor="start" font-family="{FONT}" font-size="13" font-weight="600" fill="{ARROW}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(label)}</text>'
                    )
            else:
                x_out = width - 42
                sy0 = s["y"] + s["h"] / 2
                ty0 = t["y"] + t["h"] / 2
                sx0 = s["x"] + s["w"]
                tx1 = t["x"] + t["w"]
                parts.append(
                    f'<path d="M {sx0:.1f} {sy0:.1f} L {x_out:.1f} {sy0:.1f} L {x_out:.1f} {ty0:.1f} L {tx1 + 9:.1f} {ty0:.1f}" fill="none" stroke="{ARROW}" stroke-width="1.8"/>'
                )
                parts.append(
                    f'<polygon points="{tx1 + 9:.1f},{ty0 - 5:.1f} {tx1 + 9:.1f},{ty0 + 5:.1f} {tx1:.1f},{ty0:.1f}" fill="{ARROW}"/>'
                )
                if label:
                    parts.append(
                        f'<text x="{x_out - 8:.1f}" y="{(sy0 + ty0) / 2:.1f}" text-anchor="end" font-family="{FONT}" font-size="13" font-weight="600" fill="{ARROW}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(label)}</text>'
                    )
            continue

        sx = s["cx"]
        sy = s["y"] + s["h"]
        tx = t["cx"] + target_offsets.get(id(e), 0.0)
        ty = t["y"]
        if abs(sx - tx) < 0.5:
            parts.append(
                f'<path d="M {sx:.1f} {sy:.1f} L {tx:.1f} {ty - 9:.1f}" fill="none" stroke="{ARROW}" stroke-width="1.8"/>'
            )
            mid_x, mid_y = sx, (sy + ty) / 2
        else:
            mid_y = sy + max(22.0, (ty - sy) * 0.45)
            parts.append(
                f'<path d="M {sx:.1f} {sy:.1f} L {sx:.1f} {mid_y:.1f} L {tx:.1f} {mid_y:.1f} L {tx:.1f} {ty - 9:.1f}" fill="none" stroke="{ARROW}" stroke-width="1.8"/>'
            )
            mid_x, mid_y = (sx + tx) / 2, mid_y
        parts.append(
            f'<polygon points="{tx - 5:.1f},{ty - 9:.1f} {tx + 5:.1f},{ty - 9:.1f} {tx:.1f},{ty:.1f}" fill="{ARROW}"/>'
        )
        if label:
            if abs(sx - tx) < 0.5:
                lx, ly, anchor = sx + 12, sy + 20, "start"
            elif tx > sx:
                lx, ly, anchor = sx + 14, sy + 20, "start"
            else:
                lx, ly, anchor = sx - 14, sy + 20, "end"
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-family="{FONT}" font-size="13" font-weight="600" fill="{ARROW}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(label)}</text>'
            )

    # ---------- nodes ----------
    for n in nodes:
        nid = n["id"]
        p = pos[nid]
        x, y, w, h, cx, cy = p["x"], p["y"], p["w"], p["h"], p["cx"], p["cy"]
        typ = n["type"]
        if typ in ("start", "end"):
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h / 2:.1f}" fill="{RED}"/>'
            )
            parts.append(
                f'<text x="{cx:.1f}" y="{y + 23:.1f}" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#ffffff">{esc(n["text"] or ("开始" if typ == "start" else "结束"))}</text>'
            )
        elif typ == "decision":
            pts = f"{cx:.1f},{y:.1f} {x + w:.1f},{cy:.1f} {cx:.1f},{y + h:.1f} {x:.1f},{cy:.1f}"
            parts.append(f'<polygon points="{pts}" fill="{RED}" stroke="{BORDER}" stroke-width="1.8"/>')
            lines = sizes[nid][2]
            total = len(lines) * 18
            ty = cy - total / 2 + 15
            for li, line in enumerate(lines):
                parts.append(
                    f'<text x="{cx:.1f}" y="{ty + li * 18:.1f}" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="#ffffff">{esc(line)}</text>'
                )
        else:
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="10" fill="#ffffff" stroke="{BORDER}" stroke-width="1.8"/>'
            )
            tx = x + 16
            label = n.get("label") or ""
            if label:
                bw = max(40, len(label) * 10 + 16)
                bh = 24
                by = y + (h - bh) / 2
                parts.append(f'<rect x="{tx:.1f}" y="{by:.1f}" width="{bw}" height="{bh}" rx="6" fill="{RED}"/>')
                parts.append(
                    f'<text x="{tx + bw / 2:.1f}" y="{by + 17:.1f}" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="#ffffff">{esc(label)}</text>'
                )
                tx += bw + 14
            lines = sizes[nid][2]
            ty = y + (h - len(lines) * 20) / 2 + 16
            for li, line in enumerate(lines):
                parts.append(
                    f'<text x="{tx:.1f}" y="{ty + li * 20:.1f}" font-family="{FONT}" font-size="14" fill="{INK}">{esc(line)}</text>'
                )
    parts.append("</svg>")
    return "\n".join(parts) + "\n", total_h


# --------------------------------------------------------------------------- markdown

def section_title(md: str, pos: int) -> str:
    prefix = md[:pos]
    titles = re.findall(r"^##\s+(.+)$", prefix, re.M)
    if not titles:
        return "流程图"
    t = re.sub(r"（.*?）", "", titles[-1]).strip()
    return t or "流程图"


def clean_doc_title(md: str, stem: str) -> str:
    m = re.search(r"^#\s+(.+)$", md, re.M)
    title = m.group(1) if m else stem
    title = title.replace("`", "").replace("**", "").strip()
    title = re.sub(r"^后端接口[：:]\s*", "", title)
    if "—" in title:
        left, right = title.split("—", 1)
        right = re.split(r"[：:（(]", right.strip())[0].strip()
        title = (left.strip() + " · " + right) if right else left.strip()
    if len(title) > 44:
        title = title[:44] + "…"
    return title


def process_markdown(md_path: str, assets_dir: str, learn: str):
    md = open(md_path, encoding="utf-8").read()
    matches = list(FLOW_RE.finditer(md))
    if not matches:
        return 0, []
    rel_path = os.path.relpath(md_path, learn).replace(os.sep, "/")
    parts_rel = rel_path.split("/")
    parent = parts_rel[-2] if len(parts_rel) >= 2 else "root"
    stem = os.path.splitext(parts_rel[-1])[0]
    doc_title = clean_doc_title(md, stem)
    out_parts = []
    last = 0
    generated = []
    for idx, m in enumerate(matches, 1):
        panel_title = section_title(md, m.start())
        try:
            graph = parse_flow_block(m.group(1))
        except Exception as exc:  # noqa: BLE001
            print(f"warning: invalid flow block in {md_path} #{idx}: {exc}", file=sys.stderr)
            continue
        fname = f"{parent}-{stem}-{idx}.svg"
        svg_path = os.path.join(assets_dir, fname)
        svg, _ = render_graph_svg(doc_title, panel_title, graph)
        if not svg:
            continue
        with open(svg_path, "w", encoding="utf-8") as f:
            f.write(svg)
        rel = os.path.relpath(svg_path, os.path.dirname(md_path)).replace(os.sep, "/")
        alt = panel_title + "流程图"
        out_parts.append(md[last:m.start()])
        out_parts.append(f"![{alt}]({rel})")
        last = m.end()
        generated.append(fname)
    if generated:
        out_parts.append(md[last:])
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("".join(out_parts))
    return len(generated), generated


def main() -> int:
    parser = argparse.ArgumentParser(description="Export flow blocks to SVG and embed in markdown")
    parser.add_argument("root", help="project root (containing .learn/)")
    args = parser.parse_args()
    root = os.path.abspath(args.root)
    learn = os.path.join(root, ".learn")
    if not os.path.isdir(learn):
        print(f"error: {learn} not found", file=sys.stderr)
        return 2
    assets_dir = os.path.join(learn, "interfaces", "assets", "flowcharts")
    os.makedirs(assets_dir, exist_ok=True)

    total = 0
    for dp, dirnames, filenames in os.walk(learn):
        rel = os.path.relpath(dp, learn).replace(os.sep, "/")
        if rel.startswith("overview/site"):
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            if not fn.endswith(".md"):
                continue
            n, names = process_markdown(os.path.join(dp, fn), assets_dir, learn)
            if n:
                total += n
                print(f"{os.path.join(dp, fn)}: {n} -> {', '.join(names)}")

    if total == 0:
        print("no flow blocks found (already exported or none)")
    else:
        print(f"exported {total} SVG flowcharts to {assets_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
