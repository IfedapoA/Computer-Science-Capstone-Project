"""Build the shippable User Guide from docs/user_guide/User_Guide.html (standard library only).

    python docs/user_guide/tools/build_guide.py

Writes docs/user_guide/DegreeTracker_User_Guide.html: one self-contained file (images embedded) that opens in any browser.
For the PDF, open that file in Edge/Chrome and Print -> Save as PDF, or headless:
    msedge --headless --no-pdf-header-footer --print-to-pdf=DegreeTracker_User_Guide.pdf DegreeTracker_User_Guide.html
Override the folder with GUIDE_OUT.
"""
import base64
import os
import re
import sys
from pathlib import Path

GUIDE = Path(os.getenv("GUIDE_OUT", Path(__file__).resolve().parents[1]))
SRC, OUT = GUIDE / "User_Guide.html", GUIDE / "DegreeTracker_User_Guide.html"


def inline(match: re.Match) -> str:
    rel = match.group(1)
    p = GUIDE / rel
    if not p.is_file():
        sys.exit(f"missing image: {rel}")
    return f'src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}"'


html = SRC.read_text(encoding="utf-8")
out, n = re.subn(r'src="(images/[^"]+\.png)"', inline, html)
OUT.write_text(out, encoding="utf-8")
print(f"{OUT.name}: {n} images embedded, {OUT.stat().st_size / 1e6:.1f} MB")
