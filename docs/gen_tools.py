"""Regenerate docs/tools.md from server.TOOLS."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server as s

lines = ["# Tool reference", "", "Generated from `server.TOOLS` (regenerate: `python -I docs/gen_tools.py`).", ""]
for t in s.TOOLS:
    lines += [f"## `{t['name']}`", "", t["description"], ""]
    props = t.get("inputSchema", {}).get("properties", {})
    req = set(t.get("inputSchema", {}).get("required", []))
    if props:
        lines += ["| parameter | type | default | notes |", "|---|---|---|---|"]
        for k, v in props.items():
            typ = v.get("type", "")
            typ = "/".join(typ) if isinstance(typ, list) else typ
            d = v.get("default", "")
            lines.append(f"| `{k}`{' *(required)*' if k in req else ''} | {typ} | {json.dumps(d) if d != '' else ''} | "
                         f"{v.get('description', '').replace('|', '/')} |")
        lines.append("")
open(os.path.join(ROOT, "docs", "tools.md"), "w", encoding="utf-8").write("\n".join(lines))
print(len(s.TOOLS), "tools ->", os.path.join(ROOT, "docs", "tools.md"))
