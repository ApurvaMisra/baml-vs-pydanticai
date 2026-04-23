"""Render comparison/COMPARISON.md to a standalone HTML file and open it.

Usage:
    uv run python comparison/build.py          # build + open in browser
    uv run python comparison/build.py --no-open  # build only
"""
import argparse
import re
import webbrowser
from pathlib import Path

import markdown
from pygments.formatters import HtmlFormatter

MERMAID_BLOCK = re.compile(r"```mermaid\n(.*?)\n```", re.DOTALL)


def _extract_mermaid(source: str) -> str:
    """Replace ```mermaid blocks with raw <div> so the markdown converter passes them through."""
    def repl(m: re.Match) -> str:
        return f'\n<div class="mermaid">\n{m.group(1)}\n</div>\n'
    return MERMAID_BLOCK.sub(repl, source)

HERE = Path(__file__).parent
SRC = HERE / "COMPARISON.md"
OUT = HERE / "index.html"

CSS = """
:root {
  --fg: #1a1a1a;
  --fg-soft: #555;
  --bg: #fdfdfd;
  --accent: #2a5aa8;
  --border: #e5e5e5;
  --code-bg: #f6f6f6;
  --table-stripe: #fafafa;
  --sidebar-w: 280px;
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, sans-serif;
  font-size: 15px;
  line-height: 1.6;
  color: var(--fg);
  background: var(--bg);
}

.layout {
  display: grid;
  grid-template-columns: var(--sidebar-w) minmax(0, 1fr);
  max-width: 1240px;
  margin: 0 auto;
  gap: 2rem;
  padding: 2rem 1.5rem;
}

aside {
  position: sticky;
  top: 2rem;
  align-self: start;
  max-height: calc(100vh - 4rem);
  overflow-y: auto;
  padding-right: 0.5rem;
  border-right: 1px solid var(--border);
  font-size: 13.5px;
}

aside .toc-title {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--fg-soft);
  margin-bottom: 0.5rem;
}

aside ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

aside ul ul {
  padding-left: 0.9rem;
  font-size: 13px;
}

aside a {
  display: block;
  padding: 0.25rem 0.5rem;
  color: var(--fg-soft);
  text-decoration: none;
  border-radius: 4px;
  border-left: 2px solid transparent;
}

aside a:hover {
  color: var(--accent);
  background: #f2f4f8;
}

main { min-width: 0; }

main h1 {
  font-size: 1.9rem;
  margin-top: 0;
  padding-bottom: 0.4rem;
  border-bottom: 2px solid var(--fg);
}

main h2 {
  font-size: 1.35rem;
  margin-top: 2.5rem;
  padding-bottom: 0.3rem;
  border-bottom: 1px solid var(--border);
  scroll-margin-top: 1rem;
}

main h3 {
  font-size: 1.1rem;
  margin-top: 1.8rem;
  color: var(--fg);
  scroll-margin-top: 1rem;
}

main a { color: var(--accent); }

main p, main ul, main ol { margin: 0.7rem 0; }

main code {
  font-family: "SF Mono", "JetBrains Mono", Menlo, monospace;
  font-size: 0.88em;
  background: var(--code-bg);
  padding: 0.1em 0.35em;
  border-radius: 3px;
}

main pre {
  margin: 0.9rem 0;
  padding: 0.9rem 1rem;
  background: var(--code-bg);
  border: 1px solid var(--border);
  border-radius: 5px;
  overflow-x: auto;
  font-size: 13px;
  line-height: 1.5;
}

main pre code {
  background: transparent;
  padding: 0;
  font-size: inherit;
}

main table {
  border-collapse: collapse;
  width: 100%;
  margin: 1rem 0;
  font-size: 14px;
}

main th, main td {
  text-align: left;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--border);
  vertical-align: top;
}

main th { background: #f2f4f8; font-weight: 600; }

main tbody tr:nth-child(even) { background: var(--table-stripe); }

main blockquote {
  margin: 1rem 0;
  padding: 0.1rem 1rem;
  border-left: 3px solid var(--accent);
  background: #f6f9ff;
  color: var(--fg-soft);
}

main hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: 2rem 0;
}

.mermaid {
  margin: 1.5rem auto;
  padding: 1rem;
  text-align: center;
  background: #fbfbfb;
  border: 1px solid var(--border);
  border-radius: 5px;
  overflow-x: auto;
}

.footer {
  margin-top: 3rem;
  padding-top: 1rem;
  border-top: 1px solid var(--border);
  color: var(--fg-soft);
  font-size: 12.5px;
  text-align: center;
}

@media (max-width: 900px) {
  .layout {
    grid-template-columns: 1fr;
    padding: 1rem;
  }
  aside {
    position: static;
    border-right: none;
    border-bottom: 1px solid var(--border);
    padding-bottom: 1rem;
    max-height: none;
  }
  aside ul ul { display: none; }
}
"""


def build(open_after: bool = True) -> Path:
    if not SRC.exists():
        raise SystemExit(f"Not found: {SRC}")

    source = _extract_mermaid(SRC.read_text(encoding="utf-8"))
    md = markdown.Markdown(
        extensions=["fenced_code", "codehilite", "tables", "toc"],
        extension_configs={
            "codehilite": {"guess_lang": False, "css_class": "codehilite"},
            "toc": {"permalink": False, "toc_depth": "2-3"},
        },
    )
    body_html = md.convert(source)
    toc_html = md.toc

    pygments_css = HtmlFormatter(style="friendly").get_style_defs(".codehilite")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BAML vs PydanticAI — Comparison</title>
<style>{CSS}</style>
<style>{pygments_css}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>
<script>
  document.addEventListener("DOMContentLoaded", () => {{
    if (window.mermaid) {{
      mermaid.initialize({{ startOnLoad: true, theme: "default", securityLevel: "loose" }});
    }}
  }});
</script>
</head>
<body>
<div class="layout">
<aside>
<div class="toc-title">Contents</div>
{toc_html}
</aside>
<main>
{body_html}
<div class="footer">
Built from <code>comparison/COMPARISON.md</code> — regenerate with
<code>uv run python comparison/build.py</code>.
</div>
</main>
</div>
</body>
</html>
"""
    OUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUT}")

    if open_after:
        webbrowser.open(OUT.resolve().as_uri())

    return OUT


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true", help="Build only; do not open browser.")
    args = parser.parse_args()
    build(open_after=not args.no_open)
