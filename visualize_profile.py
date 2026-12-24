"""Visualize profiler outputs as a terminal summary and standalone HTML report.

Uses only the Python standard library (no matplotlib or third-party packages required).
"""
import argparse
import csv
import html
from pathlib import Path


def read_tsv(path: Path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file, delimiter="\t"))


def build_context_tree(path_rows):
    """Build a nested dict representing the calling context tree from root-to-leaf paths."""
    tree = {}
    for row in path_rows:
        parts = [p.strip() for p in row["Path"].split(" calls ")]
        freq = int(row["Frequency"])
        node = tree
        for part in parts:
            entry = node.setdefault(part, {"count": 0, "children": {}})
            entry["count"] += freq
            node = entry["children"]
    return tree


def format_ascii_tree(tree, prefix="", is_root=True):
    lines = []
    items = sorted(tree.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    for idx, (name, info) in enumerate(items):
        last = idx == len(items) - 1
        connector = "" if is_root else ("`-- " if last else "|-- ")
        suffix = " (leaf calls)" if not info["children"] else " (subtree leaf calls)"
        lines.append(f"{prefix}{connector}{name}: {info['count']:,}{suffix}")
        child_prefix = "" if is_root else (prefix + ("    " if last else "|   "))
        lines.extend(format_ascii_tree(info["children"], child_prefix, is_root=False))
    return lines


def render_html_tree(tree):
    if not tree:
        return ""
    items = sorted(tree.items(), key=lambda kv: (-kv[1]["count"], kv[0]))
    parts = ["<ul class=\"tree\">"]
    for name, info in items:
        badge = "leaf" if not info["children"] else "node"
        parts.append(
            f"<li><span class=\"tree-label\">{html.escape(name)}</span> "
            f"<span class=\"badge {badge}\">{info['count']:,}</span>"
            f"{render_html_tree(info['children'])}</li>"
        )
    parts.append("</ul>")
    return "".join(parts)


def svg_horizontal_bars(items, color="#2563eb", unit=""):
    """Render a simple responsive SVG horizontal bar chart from [(label, value), ...]."""
    if not items:
        return "<p class=\"muted\">No data available.</p>"
    max_val = max(v for _, v in items) or 1
    row_h = 34
    label_w = 240
    bar_max_w = 420
    value_w = 110
    width = label_w + bar_max_w + value_w
    height = len(items) * row_h + 16
    bars = []
    for i, (label, value) in enumerate(items):
        y = 8 + i * row_h
        bar_w = max(2, (value / max_val) * bar_max_w) if value > 0 else 0
        bars.append(
            f'<text x="{label_w - 10}" y="{y + 18}" text-anchor="end" class="svg-label">'
            f"{html.escape(label)}</text>"
            f'<rect x="{label_w}" y="{y + 4}" width="{bar_max_w}" height="20" rx="4" fill="#e5e7eb"/>'
            f'<rect x="{label_w}" y="{y + 4}" width="{bar_w:.1f}" height="20" rx="4" fill="{color}"/>'
            f'<text x="{label_w + bar_max_w + 10}" y="{y + 18}" class="svg-value">'
            f"{value:,}{html.escape(unit)}</text>"
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">'
        + "".join(bars)
        + "</svg>"
    )


def svg_grouped_timing_bars(timing_rows):
    """Render inclusive vs exclusive nanosecond bar chart."""
    if not timing_rows:
        return "<p class=\"muted\">No timing data available.</p>"
    sorted_rows = sorted(timing_rows, key=lambda r: -int(r["Inclusive_ns"]))
    max_val = max(int(r["Inclusive_ns"]) for r in sorted_rows) or 1
    row_h = 48
    label_w = 130
    bar_max_w = 500
    value_w = 140
    width = label_w + bar_max_w + value_w
    height = len(sorted_rows) * row_h + 36
    parts = [
        f'<rect x="{label_w}" y="4" width="12" height="12" rx="2" fill="#2563eb"/>',
        f'<text x="{label_w + 18}" y="14" class="svg-legend">Inclusive (ns)</text>',
        f'<rect x="{label_w + 130}" y="4" width="12" height="12" rx="2" fill="#10b981"/>',
        f'<text x="{label_w + 148}" y="14" class="svg-legend">Exclusive (ns)</text>',
    ]
    for i, row in enumerate(sorted_rows):
        fn = row["Function"]
        inc = int(row["Inclusive_ns"])
        exc = int(row["Exclusive_ns"])
        calls = int(row["Calls"])
        y = 28 + i * row_h
        inc_w = max(2, (inc / max_val) * bar_max_w) if inc > 0 else 0
        exc_w = max(2, (exc / max_val) * bar_max_w) if exc > 0 else 0
        parts.append(
            f'<text x="{label_w - 10}" y="{y + 20}" text-anchor="end" class="svg-label">'
            f"{html.escape(fn)} ({calls:,})</text>"
            f'<rect x="{label_w}" y="{y + 2}" width="{bar_max_w}" height="14" rx="3" fill="#e5e7eb"/>'
            f'<rect x="{label_w}" y="{y + 2}" width="{inc_w:.1f}" height="14" rx="3" fill="#2563eb"/>'
            f'<text x="{label_w + bar_max_w + 8}" y="{y + 13}" class="svg-value">{inc:,} ns</text>'
            f'<rect x="{label_w}" y="{y + 20}" width="{bar_max_w}" height="14" rx="3" fill="#e5e7eb"/>'
            f'<rect x="{label_w}" y="{y + 20}" width="{exc_w:.1f}" height="14" rx="3" fill="#10b981"/>'
            f'<text x="{label_w + bar_max_w + 8}" y="{y + 31}" class="svg-value">{exc:,} ns</text>'
        )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">'
        + "".join(parts)
        + "</svg>"
    )


def generate_html(output_dir: Path, path_rows, edge_rows, timing_rows, event_count):
    total_leaf_calls = sum(int(r["Frequency"]) for r in path_rows)
    total_calls = sum(int(r["Calls"]) for r in timing_rows)
    main_row = next((r for r in timing_rows if r["Function"] == "main"), None)
    main_inc = int(main_row["Inclusive_ns"]) if main_row else 0

    path_items = sorted(
        [(r["Path"], int(r["Frequency"])) for r in path_rows],
        key=lambda x: (-x[1], x[0]),
    )
    edge_items = sorted(
        [(f'{r["Caller"]} -> {r["Callee"]}', int(r["Frequency"])) for r in edge_rows],
        key=lambda x: (-x[1], x[0]),
    )
    tree = build_context_tree(path_rows)

    edge_table_rows = "".join(
        f"<tr><td>{html.escape(r['Caller'])}</td><td>{html.escape(r['Callee'])}</td>"
        f"<td class=\"num\">{int(r['Frequency']):,}</td></tr>"
        for r in sorted(edge_rows, key=lambda r: (r["Caller"], -int(r["Frequency"]), r["Callee"]))
    )

    timing_table_rows = "".join(
        f"<tr><td>{html.escape(r['Function'])}</td>"
        f"<td class=\"num\">{int(r['Calls']):,}</td>"
        f"<td class=\"num\">{int(r['Inclusive_ns']):,}</td>"
        f"<td class=\"num\">{int(r['Exclusive_ns']):,}</td>"
        f"<td class=\"num\">{(int(r['Exclusive_ns']) / main_inc * 100.0) if main_inc else 0.0:.1f}%</td></tr>"
        for r in sorted(timing_rows, key=lambda r: -int(r["Exclusive_ns"]))
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Performance Profiler Report</title>
<style>
  body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
  main {{ max-width: 960px; margin: 0 auto; padding: 24px 20px 48px; }}
  h1 {{ margin: 0 0 6px; font-size: 1.75rem; }}
  h2 {{ margin: 0 0 12px; font-size: 1.15rem; color: #1e293b; }}
  .subtitle {{ color: #64748b; margin: 0 0 20px; font-size: 0.95rem; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin-bottom: 20px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .card .label {{ font-size: 0.8rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.03em; }}
  .card .val {{ font-size: 1.45rem; font-weight: 700; margin-top: 4px; color: #0f172a; }}
  section {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 18px 20px; margin-bottom: 18px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #e2e8f0; }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .svg-label {{ font-size: 12px; fill: #334155; }}
  .svg-value {{ font-size: 12px; fill: #0f172a; font-variant-numeric: tabular-nums; }}
  .svg-legend {{ font-size: 12px; fill: #334155; }}
  .tree {{ list-style: none; padding-left: 20px; margin: 6px 0; border-left: 2px solid #e2e8f0; }}
  main > section > .tree {{ border-left: none; padding-left: 0; }}
  .tree li {{ margin: 6px 0; }}
  .tree-label {{ font-weight: 600; }}
  .badge {{ font-size: 0.8rem; padding: 2px 8px; border-radius: 999px; margin-left: 6px; font-variant-numeric: tabular-nums; }}
  .badge.node {{ background: #e0f2fe; color: #0369a1; }}
  .badge.leaf {{ background: #dcfce7; color: #166534; }}
  .muted {{ color: #64748b; }}
</style>
</head>
<body>
<main>
  <h1>Performance Profiler Summary</h1>
  <p class="subtitle">Source directory: <code>{html.escape(str(output_dir))}</code></p>

  <div class="cards">
    <div class="card"><div class="label">Unique Paths</div><div class="val">{len(path_rows):,}</div></div>
    <div class="card"><div class="label">Leaf Calls</div><div class="val">{total_leaf_calls:,}</div></div>
    <div class="card"><div class="label">Total Calls</div><div class="val">{total_calls:,}</div></div>
    <div class="card"><div class="label">Events Logged</div><div class="val">{event_count:,}</div></div>
    <div class="card"><div class="label">Main Inclusive</div><div class="val">{main_inc:,} ns</div></div>
  </div>

  <section>
    <h2>Root-to-Leaf Path Frequencies</h2>
    {svg_horizontal_bars(path_items, color="#2563eb")}
  </section>

  <section>
    <h2>Inclusive vs. Exclusive Execution Time (ns)</h2>
    {svg_grouped_timing_bars(timing_rows)}
  </section>

  <section>
    <h2>Calling Context Tree</h2>
    {render_html_tree(tree)}
  </section>

  <section>
    <h2>Direct Caller-Callee Frequencies</h2>
    {svg_horizontal_bars(edge_items, color="#7c3aed")}
    <table style="margin-top: 12px;">
      <thead><tr><th>Caller</th><th>Callee</th><th class="num">Frequency</th></tr></thead>
      <tbody>{edge_table_rows}</tbody>
    </table>
  </section>

  <section>
    <h2>Function Timing Breakdown</h2>
    <table>
      <thead><tr><th>Function</th><th class="num">Calls</th><th class="num">Inclusive (ns)</th><th class="num">Exclusive (ns)</th><th class="num">% of Main</th></tr></thead>
      <tbody>{timing_table_rows}</tbody>
    </table>
  </section>
</main>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        nargs="?",
        default=Path("."),
        type=Path,
        help="Directory containing the profiler output files (default: current directory)",
    )
    parser.add_argument(
        "--out",
        default=Path("profile_report.html"),
        type=Path,
        help="Destination path for the standalone HTML report (default: profile_report.html)",
    )
    args = parser.parse_args()

    path_rows = read_tsv(args.output / "path_profiles.txt")
    edge_rows = read_tsv(args.output / "call_counts.txt")
    timing_rows = read_tsv(args.output / "timings.txt")
    event_log = args.output / "event_log.txt"
    event_count = 0
    if event_log.exists():
        with event_log.open(encoding="utf-8") as f:
            event_count = max(0, sum(1 for _ in f) - 1)

    print("=== Path Profiles ===")
    for row in sorted(path_rows, key=lambda r: -int(r["Frequency"])):
        print(f"  {row['Path']:32s} {int(row['Frequency']):>6,}")

    print("\n=== Calling Context Tree ===")
    for line in format_ascii_tree(build_context_tree(path_rows)):
        print("  " + line)

    print("\n=== Function Timings (ns) ===")
    print(f"  {'Function':10s} {'Calls':>7s} {'Inclusive':>12s} {'Exclusive':>12s}")
    for row in sorted(timing_rows, key=lambda r: -int(r["Exclusive_ns"])):
        print(
            f"  {row['Function']:10s} {int(row['Calls']):>7,} "
            f"{int(row['Inclusive_ns']):>12,} {int(row['Exclusive_ns']):>12,}"
        )

    report_html = generate_html(args.output, path_rows, edge_rows, timing_rows, event_count)
    args.out.write_text(report_html, encoding="utf-8")
    print(f"\nSaved HTML report to {args.out}")


if __name__ == "__main__":
    main()
