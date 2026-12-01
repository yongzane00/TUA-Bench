"""Turn the spare-time reports (Markdown) into self-contained HTML pages, one per report, plus index.html.

Usage (Windows Python, which has the `markdown` package):
    python subset/tools/report_html.py [report folder]
Default folder: subset/results/spare-time-reports. Each <name>.md gets <name>.html next to it; links to other .md
files in the folder point to their .html. Re-run after adding or changing a report.
"""
import html
import re
import sys
from pathlib import Path

import markdown

CSS = """
:root { --bg:#ffffff; --fg:#1f2328; --muted:#59636e; --line:#d1d9e0; --head:#f6f8fa; --code:#eff2f5; --link:#0969da; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg:#0d1117; --fg:#e6edf3; --muted:#9198a1; --line:#3d444d; --head:#151b23; --code:#1f2630; --link:#4493f8; } }
:root[data-theme="dark"] { --bg:#0d1117; --fg:#e6edf3; --muted:#9198a1; --line:#3d444d; --head:#151b23; --code:#1f2630;
  --link:#4493f8; }
body { background:var(--bg); color:var(--fg); margin:0; font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif; }
main { max-width:960px; margin:0 auto; padding:24px 16px 64px; }
h1 { font-size:1.7em; border-bottom:1px solid var(--line); padding-bottom:.3em; }
h2 { font-size:1.35em; border-bottom:1px solid var(--line); padding-bottom:.2em; margin-top:1.8em; }
h3 { font-size:1.1em; margin-top:1.4em; }
a { color:var(--link); }
nav { font-size:.9em; color:var(--muted); margin-bottom:8px; }
.table-wrap { overflow-x:auto; margin:12px 0; }
table { border-collapse:collapse; font-size:.92em; }
th, td { border:1px solid var(--line); padding:6px 10px; text-align:left; vertical-align:top; }
th { background:var(--head); }
td:not(:first-child) { font-variant-numeric:tabular-nums; }
code { background:var(--code); padding:.1em .35em; border-radius:4px; font-size:.88em; }
pre { background:var(--code); padding:12px; border-radius:6px; overflow-x:auto; line-height:1.35; }
pre code { padding:0; background:none; }
"""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{css}</style></head>
<body><main><nav><a href="index.html">All reports</a></nav>
{body}
</main></body></html>
"""


def convert(md_path: Path) -> tuple[str, str]:
    text = md_path.read_text(encoding="utf-8")
    title = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), md_path.stem)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    body = re.sub(r'href="([\w.-]+)\.md"', r'href="\1.html"', body)
    body = re.sub(r"<code>([\w.-]+)\.md</code>",
                  lambda m: (f'<a href="{m[1]}.html"><code>{m[1]}.md</code></a>'
                             if (md_path.parent / f"{m[1]}.md").exists() else m[0]), body)
    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    md_path.with_suffix(".html").write_text(PAGE.format(title=html.escape(title), css=CSS, body=body),
                                            encoding="utf-8")
    return md_path.stem, title


def main() -> None:
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "subset/results/spare-time-reports")
    pages = [convert(p) for p in sorted(folder.glob("*.md"))]
    reports = [p for p in pages if not p[0].endswith("frozen-output")]
    outputs = [p for p in pages if p[0].endswith("frozen-output")]
    items = lambda ps: "\n".join(f'<li><a href="{s}.html">{html.escape(t)}</a></li>' for s, t in ps)
    body = (f"<h1>Spare-time study: reports</h1>\n<h2>Reports</h2>\n<ul>\n{items(reports)}\n</ul>\n"
            f"<h2>Frozen script outputs</h2>\n<ul>\n{items(outputs)}\n</ul>")
    (folder / "index.html").write_text(PAGE.format(title="Spare-time reports", css=CSS, body=body)
                                       .replace('<nav><a href="index.html">All reports</a></nav>\n', ""),
                                       encoding="utf-8")
    print(f"{len(pages)} pages and index.html in {folder}")


if __name__ == "__main__":
    main()
