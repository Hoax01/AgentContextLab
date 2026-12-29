"""Render a portable, offline HTML view of a saved experiment."""
import argparse
import difflib
from html import escape
import json
from pathlib import Path
from urllib.parse import quote


def esc(value):
    return escape(str(value), quote=True)


def diff(before, after):
    return "\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                           fromfile="baseline", tofile="candidate", lineterm=""))


def render(path):
    path = path.resolve()
    report = json.loads(path.read_text(encoding="utf-8"))
    rows = report["rows"]
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AgentContextLab experiment</title><style>
body{font:15px/1.5 system-ui,sans-serif;background:#101820;color:#e6edf3;margin:0 auto;max-width:1100px;padding:28px}
h1,h2{line-height:1.2} .muted{color:#a7b6c5} .cards{display:flex;gap:14px;flex-wrap:wrap}
.card,details{background:#192630;border:1px solid #344553;border-radius:10px;padding:14px;margin:8px 0}
.card{min-width:190px;flex:1}.big{font-size:26px;font-weight:700}.pass{color:#7ee2a8}.fail{color:#ffae91}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:9px;border-bottom:1px solid #344553;vertical-align:top}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0c141a;padding:12px;border-radius:6px}
a{color:#8bc8ff}summary{cursor:pointer}code{overflow-wrap:anywhere}</style><body>""",
             "<h1>AgentContextLab experiment</h1>",
             f"<p class='muted'>Status {esc(report['status'])} · {esc(path.parent.name)}</p>",
             "<div class='cards'>"]
    for condition in ("baseline", "candidate"):
        selected = [r for r in rows if r["condition"] == condition]
        parts.append(f"<div class='card'><div>{condition.title()}</div><div class='big'>"
                     f"{sum(bool(r['pass']) for r in selected)}/{len(selected)}</div>complete passes</div>")
    parts.append("</div><h2>Instruction changes</h2>")
    instructions = report.get("instructions", {})
    parts.append("<pre>" + esc(diff(instructions.get("baseline", ""), instructions.get("candidate", "")) or "No root changes") + "</pre>")
    scopes = report.get("scoped_instructions", {})
    for name, before in scopes.get("baseline", {}).items():
        after = scopes.get("candidate", {}).get(name, "")
        parts.append(f"<h3>{esc(name)}</h3><pre>{esc(diff(before, after) or 'No changes')}</pre>")
    parts.append("<h2>Paired outcomes</h2><table><thead><tr><th>Task</th><th>Trial</th><th>Outcome</th></tr></thead><tbody>")
    for pair in report.get("summary", {}).get("pairs", []):
        parts.append(f"<tr><td>{esc(pair['task'])}</td><td>{esc(pair['trial'])}</td><td>{esc(pair['outcome'])}</td></tr>")
    parts.append("</tbody></table><h2>Run evidence</h2>")
    for row in rows:
        trace_path = (path.parent / row["trace"]).resolve()
        if not trace_path.is_relative_to(path.parent) or not trace_path.is_file():
            continue
        record = json.loads(trace_path.read_text(encoding="utf-8"))
        state = "PASS" if row["pass"] else "FAIL"
        css = "pass" if row["pass"] else "fail"
        title = f"{row['task']} · trial {row['trial']} · {row['condition']}"
        parts.append(f"<details><summary><span class='{css}'>{state}</span> {esc(title)} "
                     f"<span class='muted'>({esc(row['stop'])})</span></summary>")
        grade = record.get("grade", {})
        parts.append("<pre>" + esc(json.dumps(grade, indent=2, ensure_ascii=False)) + "</pre>")
        for step in record.get("trace", []):
            detail = json.dumps(step, indent=2, ensure_ascii=False)
            parts.append(f"<h4>Step {esc(step.get('step', '?'))}</h4><pre>{esc(detail[:6000])}</pre>")
        link = quote(trace_path.relative_to(path.parent).as_posix())
        parts.append(f"<p><a href='{esc(link)}'>Full trace JSON</a></p></details>")
    parts.append("<p class='muted'>Paired failures are candidates for review. Instruction changes and model variation can both affect results.</p></body></html>")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    out = args.output or args.report.with_name("view.html")
    out.write_text(render(args.report), encoding="utf-8")
    print(out.resolve())


if __name__ == "__main__":
    main()
