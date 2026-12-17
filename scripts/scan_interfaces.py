#!/usr/bin/env python3
"""Heuristic interface scanner for the project-learning skill.

Usage:
    python scan_interfaces.py <project_root> [-o interfaces.json]

Read-only. Extracts candidate:
  - backend HTTP routes (FastAPI/Flask, Express/Koa, Go, Spring, NestJS,
    Django, ASP.NET, Rust)
  - frontend API calls (axios/request/http/fetch/ky, url literals, /api/ literals)
  - frontend pages (vue-router / react-router definitions, pages/views conventions)

Results are candidates from regex heuristics. The agent MUST verify them in code
(route prefixes, dynamic paths, baseURL, framework specifics) before writing docs.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

SKIP_DIRS = {
    ".git", ".hg", ".svn", ".learn", "node_modules", "bower_components", "vendor",
    "dist", "build", "out", "target", "bin", "obj", "coverage",
    ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", ".idea", ".vscode", ".next", ".nuxt", ".svelte-kit", ".gradle",
}
SKIP_FILES = {
    ".DS_Store", "Thumbs.db", "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Cargo.lock", "composer.lock", "Gemfile.lock",
}
CODE_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
    ".go", ".java", ".kt", ".cs", ".rs", ".rb", ".php",
}
FRONTEND_EXTS = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"}
MAX_FILE_BYTES = 2 * 1024 * 1024

BACKEND_PATTERNS = [
    ("fastapi/flask", {".py"}, re.compile(
        r"""@(?:app|router|bp|blueprint|api|\w+_router|\w+_bp)\.(?P<method>get|post|put|delete|patch|route)\(\s*(?P<q>['"])(?P<path>[^'"]+)(?P=q)""",
        re.I)),
    ("express/koa", FRONTEND_EXTS, re.compile(
        r"""\b(?:app|router|server|api)\.(?P<method>get|post|put|delete|patch|all)\(\s*(?P<q>['"`])(?P<path>[^'"`]+)(?P=q)""",
        re.I)),
    ("go", {".go"}, re.compile(
        r"""\.(?P<method>GET|POST|PUT|DELETE|PATCH|Any)\(\s*(?P<q>["`])(?P<path>[^"`]+)(?P=q)""")),
    ("spring", {".java", ".kt"}, re.compile(
        r"""@(?P<method>Get|Post|Put|Delete|Patch)Mapping\(\s*(?:value\s*=\s*)?(?P<q>["'])(?P<path>[^"']+)(?P=q)""")),
    ("nestjs", {".ts"}, re.compile(
        r"""@(?P<method>Get|Post|Put|Delete|Patch)\(\s*(?P<q>['"`])(?P<path>[^'"`]*)(?P=q)\s*\)""")),
    ("django", {".py"}, re.compile(
        r"""\b(?:path|re_path|url)\(\s*(?P<q>['"])(?P<path>[^'"]+)(?P=q)""")),
    ("aspnet", {".cs"}, re.compile(
        r"""\[\s*(?P<method>HttpGet|HttpPost|HttpPut|HttpDelete|HttpPatch)(?:\s*\(\s*(?P<q>["'])(?P<path>[^"']*)(?P=q)\s*\))?\s*\]""")),
    ("rust", {".rs"}, re.compile(
        r"""\.route\(\s*(?P<q>")(?P<path>[^"]+)(?P=q)\s*,\s*(?P<method>get|post|put|delete|patch)\(""")),
]

FRONTEND_PATTERNS = [
    ("call", FRONTEND_EXTS, re.compile(
        r"""\b(?:axios|request|http|api|client|service|ky)\.(?P<method>get|post|put|delete|patch)\(\s*(?P<q>['"`])(?P<path>[^'"`]+)(?P=q)""",
        re.I)),
    ("fetch", FRONTEND_EXTS, re.compile(
        r"""\bfetch\(\s*(?P<q>['"`])(?P<path>[^'"`]+)(?P=q)""")),
    ("url-option", FRONTEND_EXTS, re.compile(
        r"""\burl\s*:\s*(?P<q>['"`])(?P<path>/[^'"`]+)(?P=q)""")),
    ("api-literal", FRONTEND_EXTS, re.compile(
        r"""(?P<q>['"`])(?P<path>/api/[^'"`]+)(?P=q)""")),
]

PAGE_CONVENTIONS = [
    ("next/nuxt-pages", re.compile(r"^(?:[^/]+/)*(?:src/)?pages/(?P<name>.+?)\.(?:vue|jsx|tsx|js|ts)$")),
    ("views", re.compile(r"^(?:[^/]+/)*(?:src/)?views/(?P<name>.+?)\.(?:vue|jsx|tsx|js|ts)$")),
    ("next-app", re.compile(r"^(?:[^/]+/)*(?:src/)?app/(?P<name>.+?)/page\.(?:jsx|tsx|js|ts)$")),
    ("sveltekit", re.compile(r"^(?:[^/]+/)*(?:src/)?routes/(?P<name>.+?)/\+page\.(?:svelte|vue|jsx|tsx|js|ts)$")),
]

ROUTE_DEF_PATTERNS = [
    re.compile(r"""\bpath\s*:\s*(?P<q>['"])(?P<path>[^'"]+)(?P=q)"""),
    re.compile(r"""<Route\b[^>]*\bpath\s*=\s*(?P<q>["'])(?P<path>[^"']+)(?P=q)"""),
]

CALL_PRIORITY = {"call": 0, "fetch": 1, "url-option": 2, "api-literal": 3}


def iter_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and (not d.startswith(".") or d in {".github", ".gitlab"})
        )
        for name in sorted(filenames):
            if name in SKIP_FILES:
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext not in CODE_EXTS:
                continue
            full = os.path.join(dirpath, name)
            try:
                if os.path.getsize(full) > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            rel = os.path.relpath(full, root).replace("\\", "/")
            yield full, rel, ext


def read_text(full: str) -> str:
    try:
        with open(full, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def norm_method(m):
    if not m:
        return "ANY"
    m = m.upper()
    if m.startswith("HTTP"):
        m = m[4:]
    if m in ("ROUTE", "ALL", "ANY"):
        return "ANY"
    return m


def norm_path(p: str) -> str:
    p = p.split("?", 1)[0].split("#", 1)[0]
    p = re.sub(r"\$\{[^}]+\}", "{}", p)
    p = re.sub(r"\{[^}]+\}", "{}", p)
    p = re.sub(r":[A-Za-z_][A-Za-z0-9_]*", "{}", p)
    p = re.sub(r"<[^>]+>", "{}", p)
    p = re.sub(r"/+", "/", p)
    if len(p) > 1:
        p = p.rstrip("/")
    return p


def suffix_match(full: str, short: str) -> bool:
    if not full.endswith(short):
        return False
    if short.startswith("/"):
        return True
    return len(full) == len(short) or full[-len(short) - 1] == "/"


def match_paths(front: str, back: str):
    """Return 2 for exact, 1 for suffix (e.g. baseURL /api prefix), 0 otherwise."""
    if front == back:
        return 2
    if suffix_match(front, back) or suffix_match(back, front):
        return 1
    return 0


def method_ok(front_m: str, back_m: str) -> bool:
    if front_m in ("?", "ANY") or back_m == "ANY":
        return True
    if front_m == "GET*":
        return back_m in ("GET", "ANY")
    return front_m == back_m


def convention_page_path(name: str) -> str:
    name = name.strip("/")
    if name.endswith("/index"):
        name = name[: -len("/index")]
    if name == "index":
        name = ""
    name = re.sub(r"\[[^\]]+\]", "{}", name)
    return "/" + name


def scan(root: str) -> dict:
    backend = []
    backend_seen = set()
    frontend_best = {}  # (file, line, normalized) -> entry
    pages = []
    page_seen = set()

    for full, rel, ext in iter_files(root):
        text = read_text(full)
        if not text:
            continue

        # --- backend routes ---
        for framework, exts, pattern in BACKEND_PATTERNS:
            if ext not in exts:
                continue
            if framework == "django" and os.path.basename(rel) != "urls.py" and "urlpatterns" not in text:
                continue
            for m in pattern.finditer(text):
                path = (m.groupdict().get("path") or "").strip()
                if not path:
                    continue
                method = norm_method(m.groupdict().get("method"))
                line = line_of(text, m.start())
                key = (method, path, rel, line)
                if key in backend_seen:
                    continue
                backend_seen.add(key)
                backend.append({
                    "method": method,
                    "path": path,
                    "normalized": norm_path(path),
                    "file": rel,
                    "line": line,
                    "framework": framework,
                })

        # --- frontend calls ---
        if ext in FRONTEND_EXTS:
            for kind, exts, pattern in FRONTEND_PATTERNS:
                if ext not in exts:
                    continue
                for m in pattern.finditer(text):
                    gd = m.groupdict()
                    raw_path = (gd.get("path") or "").strip()
                    if not raw_path:
                        continue
                    method = gd.get("method")
                    method = method.upper() if method else ("GET*" if kind == "fetch" else "?")
                    line = line_of(text, m.start())
                    norm = norm_path(raw_path)
                    key = (rel, line, norm)
                    entry = {
                        "kind": kind,
                        "method": method,
                        "path": raw_path,
                        "normalized": norm,
                        "file": rel,
                        "line": line,
                    }
                    old = frontend_best.get(key)
                    if old is None or CALL_PRIORITY[kind] < CALL_PRIORITY[old["kind"]]:
                        frontend_best[key] = entry

            # --- frontend pages: router definitions ---
            is_router_file = any(h in rel.lower() for h in ("router", "routes", "routing"))
            has_router_code = any(t in text for t in (
                "createRouter", "createBrowserRouter", "BrowserRouter",
                "<Route", "Routes", "routes:", "routes =",
            ))
            if is_router_file or has_router_code:
                for pattern in ROUTE_DEF_PATTERNS:
                    for m in pattern.finditer(text):
                        path = (m.group("path") or "").strip()
                        if not path.startswith("/"):
                            continue
                        line = line_of(text, m.start())
                        key = ("router", path, rel, line)
                        if key in page_seen:
                            continue
                        page_seen.add(key)
                        pages.append({
                            "path": path,
                            "file": rel,
                            "line": line,
                            "source": "router",
                        })

        # --- frontend pages: file conventions ---
        for source, pattern in PAGE_CONVENTIONS:
            m = pattern.match(rel)
            if not m:
                continue
            name = m.group("name")
            if name.startswith("_") or name.startswith("api/") or "/api/" in name:
                continue
            page_path = convention_page_path(name)
            key = ("convention", page_path, rel)
            if key in page_seen:
                continue
            page_seen.add(key)
            pages.append({
                "path": page_path,
                "file": rel,
                "line": 1,
                "source": source,
            })

    # --- match frontend calls to backend endpoints ---
    frontend_calls = sorted(
        frontend_best.values(), key=lambda c: (c["file"], c["line"], c["normalized"])
    )
    for call in frontend_calls:
        matches = []
        for ep in backend:
            score = match_paths(call["normalized"], ep["normalized"])
            if not score:
                continue
            ok = method_ok(call["method"], ep["method"])
            total = score * (2 if ok else 1)
            matches.append((total, ok, ep))
        matches.sort(key=lambda x: (-x[0], x[2]["file"], x[2]["line"]))
        call["matches"] = [
            {
                "method": ep["method"],
                "path": ep["path"],
                "file": ep["file"],
                "line": ep["line"],
                "method_match": ok,
            }
            for _, ok, ep in matches[:3]
        ]

    frontend_calls.sort(key=lambda c: (c["file"], c["line"]))
    pages.sort(key=lambda p: (p["path"], p["file"]))

    matched_calls = sum(1 for c in frontend_calls if c["matches"])
    return {
        "root": os.path.abspath(root),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Regex heuristics only. Verify route prefixes, dynamic paths and framework specifics in code.",
        "summary": {
            "backend_endpoints": len(backend),
            "frontend_calls": len(frontend_calls),
            "frontend_pages": len(pages),
            "matched_calls": matched_calls,
            "frameworks": dict(Counter(e["framework"] for e in backend)),
        },
        "backend_endpoints": sorted(backend, key=lambda e: (e["normalized"], e["method"], e["file"], e["line"])),
        "frontend_calls": frontend_calls,
        "frontend_pages": pages,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Heuristic interface scanner for project-learning")
    parser.add_argument("root", help="project root directory")
    parser.add_argument("-o", "--output", help="write JSON to this file (default: stdout)")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2

    data = scan(root)
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.output:
        out_path = os.path.abspath(args.output)
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        s = data["summary"]
        print(
            f"backend={s['backend_endpoints']} frontend_calls={s['frontend_calls']} "
            f"matched={s['matched_calls']} pages={s['frontend_pages']} -> {out_path}"
        )
    else:
        print(json.dumps(data, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
