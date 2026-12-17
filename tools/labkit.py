"""Utilidades para armar laboratorios: recorta el encabezado de las capturas del portal (trae el correo del usuario) y arma content/<slug>.json."""
import base64, io, json
from PIL import Image
def img(path, top=90, masks=()):
    im = Image.open(path).convert("RGB")
    from PIL import ImageDraw
    dr = ImageDraw.Draw(im)
    for m in masks: dr.rectangle(m, fill=(24, 24, 24))
    im = im.crop((0, top, im.width, im.height))
    b = io.BytesIO(); im.save(b, "WEBP", quality=80, method=4)
    return "data:image/webp;base64," + base64.b64encode(b.getvalue()).decode()
def fig(path, alt, masks=()): return f'<img alt="{alt}" src="{img(path, masks=masks)}">'
def note(t): return f'<div class="lc-note">{t}</div>'
def write(slug, title, minutes, units, mini, out="/mnt/project-files/az104/v2/content"):
    d = {"t": title, "u": "", "min": minutes, "own": True, "mini": mini, "units": [{"t": t, "u": "", "h": h} for t, h in units]}
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":")); open(f"{out}/{slug}.json", "w").write(s); print(slug, len(s) // 1024, "KB")
