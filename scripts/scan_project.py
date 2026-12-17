#!/usr/bin/env python3
"""Read-only repository scanner for the project-learning skill.

Usage:
    python scan_project.py <project_root> [-o scan.json]

Outputs JSON with: language stats, top-level directory summary, entry-point
candidates, manifests, docs, tests, git hotspots and largest source files.
Standard library only; never writes inside the scanned project.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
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
MANIFEST_NAMES = {
    "package.json", "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
    "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "Cargo.toml",
    "composer.json", "Gemfile", "mix.exs", "pubspec.yaml", "CMakeLists.txt",
    "Makefile", "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
}
ENTRY_PATTERNS = [
    re.compile(p) for p in (
        r"^main\.[A-Za-z0-9]+$", r"^index\.[A-Za-z0-9]+$", r"^app\.[A-Za-z0-9]+$",
        r"^server\.[A-Za-z0-9]+$", r"^cli\.[A-Za-z0-9]+$", r"^manage\.py$",
        r"^__main__\.py$", r"^Program\.cs$", r"^Main\.java$",
        r"^Application\.(java|kt)$", r"^main\.go$", r"^lib\.rs$", r"^mod\.rs$",
    )
]
ENTRY_DIR_SEGMENTS = {"cmd", "pages", "routes", "controllers", "handlers"}
EXT_LANG = {
    ".py": "Python", ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".jsx": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".rs": "Rust",
    ".c": "C", ".h": "C/C++", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
    ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
    ".vue": "Vue", ".svelte": "Svelte", ".html": "HTML", ".css": "CSS",
    ".scss": "SCSS", ".sql": "SQL", ".sh": "Shell", ".ps1": "PowerShell",
    ".md": "Markdown", ".json": "JSON", ".yaml": "YAML", ".yml": "YAML",
    ".toml": "TOML", ".xml": "XML",
}
CODE_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".go", ".java", ".kt",
    ".rs", ".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".rb", ".php", ".swift",
    ".vue", ".svelte", ".sh", ".ps1",
}


def count_lines(path: str) -> int:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return 0
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def iter_files(root: str):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and (not d.startswith(".") or d in {".github", ".gitlab"})
        )
        for name in sorted(filenames):
            if name in SKIP_FILES:
                continue
            full = os.path.join(dirpath, name)
            try:
                if os.path.getsize(full) > 2 * 1024 * 1024:
                    continue
            except OSError:
                continue
            rel = os.path.relpath(full, root).replace("\\", "/")
            yield full, rel


def read_package_scripts(root: str) -> dict:
    pkg = os.path.join(root, "package.json")
    if not os.path.isfile(pkg):
        return {}
    try:
        with open(pkg, encoding="utf-8") as f:
            data = json.load(f)
        scripts = data.get("scripts") or {}
        return scripts if isinstance(scripts, dict) else {}
    except (OSError, ValueError):
        return {}


def git_info(root: str) -> dict:
    info = {}
    try:
        out = subprocess.run(
            ["git", "-C", root, "log", "-1", "--format=%cs %h %s"],
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=15,
        )
        if out.returncode == 0 and out.stdout.strip():
            info["last_commit"] = out.stdout.strip()
        out = subprocess.run(
            ["git", "-C", root, "log", "--name-only", "--pretty=format:", "-n", "300"],
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=30,
        )
        if out.returncode == 0:
            counter = Counter()
            for line in out.stdout.splitlines():
                line = line.strip()
                if line:
                    counter[line] += 1
            info["hot_files"] = [
                {"path": p, "commits": c} for p, c in counter.most_common(20)
            ]
    except Exception as exc:  # noqa: BLE001 - scanner must never fail on git
        info["error"] = str(exc)
    return info


def scan(root: str) -> dict:
    lang_files: Counter = Counter()
    lang_lines: Counter = Counter()
    dir_files: Counter = Counter()
    dir_lines: Counter = Counter()
    dir_langs: defaultdict = defaultdict(Counter)
    entry_candidates = []
    manifests = []
    docs = []
    test_count = 0
    test_samples = []
    largest = []
    total_files = 0
    total_lines = 0

    for full, rel in iter_files(root):
        ext = os.path.splitext(rel)[1].lower()
        lang = EXT_LANG.get(ext)
        lines = count_lines(full) if lang else 0
        total_files += 1
        total_lines += lines
        if lang:
            lang_files[lang] += 1
            lang_lines[lang] += lines
        top = rel.split("/")[0] if "/" in rel else "(root)"
        dir_files[top] += 1
        dir_lines[top] += lines
        if lang:
            dir_langs[top][lang] += lines

        base = rel.rsplit("/", 1)[-1]
        if any(p.match(base) for p in ENTRY_PATTERNS) or (
            set(rel.split("/")[:-1]) & ENTRY_DIR_SEGMENTS
        ):
            entry_candidates.append(rel)
        if base in MANIFEST_NAMES or base.endswith((".csproj", ".sln")):
            manifests.append(rel)
        if ext in (".md", ".rst") and ("/" not in rel or rel.startswith(("docs/", "doc/"))):
            docs.append(rel)

        low = rel.lower()
        parts = low.split("/")
        if (
            "test" in parts[-1] or "spec" in parts[-1]
            or "/tests/" in low or "/__tests__/" in low
            or "/test/" in low or "/spec/" in low
        ):
            test_count += 1
            if len(test_samples) < 20:
                test_samples.append(rel)
        if ext in CODE_EXTS and lines:
            largest.append((lines, rel))

    languages = []
    for name, lines in lang_lines.most_common():
        if lines <= 0:
            continue
        languages.append({
            "name": name,
            "files": lang_files[name],
            "lines": lines,
            "pct": round(lines * 100.0 / total_lines, 1) if total_lines else 0.0,
        })
    top_dirs = []
    for d, lines in dir_lines.most_common():
        top_dirs.append({
            "path": d,
            "files": dir_files[d],
            "lines": lines,
            "languages": dict(dir_langs[d].most_common(4)) if d in dir_langs else {},
        })
    largest.sort(reverse=True)

    return {
        "root": os.path.abspath(root),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_files": total_files,
        "total_lines": total_lines,
        "languages": languages[:15],
        "top_dirs": top_dirs[:30],
        "entry_candidates": sorted(entry_candidates)[:40],
        "manifests": sorted(manifests)[:30],
        "package_scripts": read_package_scripts(root),
        "docs": sorted(docs)[:40],
        "tests": {
            "count": test_count,
            "samples": test_samples,
        },
        "git": git_info(root),
        "largest_source_files": [
            {"path": p, "lines": n} for n, p in largest[:15]
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only repo scanner for project-learning")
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
        print(f"scanned {data['total_files']} files -> {out_path}")
    else:
        print(json.dumps(data, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
