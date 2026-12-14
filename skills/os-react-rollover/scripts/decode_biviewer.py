r"""Read-only: decode the DevExpress layout a BI Viewer component stores as Base64 in its <report>.

Prints, per component file: ActionNameValuePairs, every layout item that has a data source
(type, component name, caption, data source), the object data sources, and the measure and
dimension bindings. Lens v0 does not decode <report>.

Usage: python decode_biviewer.py <BI Viewer component .xml> [<.xml> ...]
Long Windows paths: pass them with the \\?\ prefix. Standard library only.
"""
import base64
import re
import sys
from pathlib import Path

ITEM = re.compile(r'<(\w+)\s+ComponentName="([^"]+)"\s+Name="([^"]+)"[^>]*DataSource="([^"]+)"')
SOURCE = re.compile(r'<ObjectDataSource\s+Name="([^"]+)"\s+ComponentName="([^"]+)"')
BINDING = re.compile(r'<(Measure|Dimension)\s+DataMember="([^"]+)"(?:[^>]*?Name="([^"]+)")?')


def decode_layout(text: str) -> str:
    raw = re.search(r"<report>(.*?)</report>", text, re.S)
    if raw is None:
        return ""
    body = re.sub(r"<!\[CDATA\[|\]\]>|\]\]\]\]><!\[CDATA\[>", "", raw.group(1))
    body = re.sub(r"[^A-Za-z0-9+/=]", "", body)
    return base64.b64decode(body).decode("utf-8-sig") if body else ""


def decode_file(path: Path) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    pairs = re.search(r"ActionNameValuePairs>([^<]*)<", text)
    print("==", path.stem, "ActionNameValuePairs=", pairs.group(1) if pairs else None)
    layout = decode_layout(text)
    if not layout:
        print("  no <report> layout")
        return
    for item in ITEM.finditer(layout):
        print("  item", item.group(1), item.group(2), repr(item.group(3)), item.group(4))
    for source in SOURCE.finditer(layout):
        print("  ds", source.group(1), source.group(2))
    for binding in BINDING.finditer(layout):
        print("   ", binding.group(1), binding.group(2), binding.group(3))


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for arg in sys.argv[1:]:
        decode_file(Path(arg))


if __name__ == "__main__":
    main()
