"""Embed assets/sprites/*.png into index.html as WebP data URIs.

index.html stays a single self-contained file. Re-run after changing a sprite:
    python3 tools/embed_assets.py
"""
import base64, io, re
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / 'index.html'
BEGIN, END = '/*@@SPRITES:BEGIN@@*/', '/*@@SPRITES:END@@*/'

lines = []
for f in sorted((ROOT / 'assets/sprites').glob('*.png')):
    buf = io.BytesIO()
    Image.open(f).save(buf, 'WEBP', quality=86, method=6)
    b64 = base64.b64encode(buf.getvalue()).decode()
    lines.append(f'  {f.stem}: "data:image/webp;base64,{b64}",')
block = BEGIN + '\nwindow.SPRITES = {\n' + '\n'.join(lines) + '\n};\n' + END

html = HTML.read_text(encoding='utf-8')
pat = re.compile(re.escape(BEGIN) + r'.*?' + re.escape(END), re.S)
assert pat.search(html), 'sprite markers not found in index.html'
HTML.write_text(pat.sub(lambda m: block, html), encoding='utf-8')
print(f'embedded {len(lines)} sprites, index.html = {HTML.stat().st_size // 1024} KB')
