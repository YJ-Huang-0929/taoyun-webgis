"""把 docs/index.html 與 docs/data/*.js 合併成單一檔案 dist/taoyun_standalone.html（可離線雙擊開啟）"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


def inline(m):
    js = (ROOT / "docs" / m.group(1)).read_text(encoding="utf-8")
    return "<script>\n" + js.replace("</script", "<\\/script") + "</script>"


# 單檔版不能延後載入檔案，所以把 bio.js 也一起內嵌
html = html.replace('<script src="data/isochrones.js"></script>', '<script src="data/isochrones.js"></script>\n<script src="data/bio.js"></script>')
out = re.sub(r'<script src="(data/[\w]+\.js)"></script>', inline, html)
(ROOT / "dist").mkdir(exist_ok=True)
(ROOT / "dist" / "taoyun_standalone.html").write_text(out, encoding="utf-8")
print(f"dist/taoyun_standalone.html: {len(out.encode()) / 1e6:.1f} MB")
