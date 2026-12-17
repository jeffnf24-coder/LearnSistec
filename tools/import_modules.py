#!/usr/bin/env python3
"""Importa el contenido de los módulos de Microsoft Learn (es-es) de los cursos AZ-104, AZ-900 y SC-900.
Uso: python3 import_modules.py <carpeta_salida>   -> escribe <carpeta_salida>/content/<modulo>.json + index.json
El contenido se muestra dentro del portal con atribución y enlace a la fuente. Requiere Pillow."""
import base64, html, io, json, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from PIL import Image

LOCALE = "es-es"
UA = {"User-Agent": "Mozilla/5.0 (centro-de-estudio importador de contenido interno)"}
COURSES = {"az104": "az-104t00", "az900": "az-900t00", "sc900": "sc-900t00", "sc300": "sc-300t00", "sc200": "sc-200t00", "az305": "az-305t00", "az700": "az-700t00", "az400": "az-400t00", "dp900": "dp-900t00", "pl900": "pl-900t00", "sc100": "sc-100t00", "md102": "md-102t00", "az140": "az-140t00", "dp300": "dp-300t00"}
ALLOWED = {"h2", "h3", "h4", "p", "ul", "ol", "li", "strong", "b", "em", "i", "code", "pre", "table", "thead", "tbody", "tr", "th", "td", "blockquote", "br", "img", "a", "sup", "sub", "hr"}
VOID = {"br", "img", "hr"}
MAXW = 860
CUSTOM = {
    "az500": {"t": "Tecnologías de seguridad de Microsoft Azure", "code": "AZ-500", "u": "https://learn.microsoft.com/es-es/credentials/certifications/resources/study-guides/az-500",
              "paths": ["learn.security.manage-identity-and-access", "learn.wwl.implement-network-security-controls-azure", "learn.wwl.secure-compute-storage-databases", "learn.wwl.secure-azure-services-workloads-defender-cloud"]},
    "ms102": {"t": "Administrador de Microsoft 365", "code": "MS-102", "u": "https://learn.microsoft.com/es-es/credentials/certifications/resources/study-guides/ms-102",
              "paths": ["learn.wwl.configure-microsoft-365-tenant", "learn.wwl.manage-your-microsoft-365-tenant", "learn.wwl.implement-identity-synchronization", "learn.wwl.implement-threat-protection-use-microsoft-365-defender", "learn.wwl.manage-security-services-microsoft-365-defender", "learn.wwl.explore-data-governance-microsoft-365", "learn.wwl.implement-compliance-microsoft-365", "learn.wwl.ms-102-manage-compliance-microsoft-365"]},
}

def get(url, binary=False, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                d = r.read()
                return d if binary else d.decode("utf-8", "replace")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1 + i * 2)

def img_data(url):
    try:
        raw = get(url, True)
        im = Image.open(io.BytesIO(raw))
        if im.format == "GIF" and getattr(im, "is_animated", False):
            im.seek(0)
        im = im.convert("RGBA") if im.mode in ("P", "RGBA", "LA") else im.convert("RGB")
        if im.width > MAXW:
            im = im.resize((MAXW, int(im.height * MAXW / im.width)), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "WEBP", quality=62, method=4)
        return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception as e:
        return ""

class Clean(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.out, self.stack, self.skip, self.imgs = base, [], [], 0, []
        self.depth = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "") or ""
        if self.skip:
            if tag not in VOID: self.skip += 1
            return
        if tag in ("script", "style", "form", "button", "svg", "iframe", "video", "nav", "aside", "details") or "visually-hidden" in cls or a.get("hidden") is not None or "xp-tag" in cls or "alert-title" in cls and False:
            if tag not in VOID: self.skip = 1
            return
        if tag == "div" and "alert" in cls:
            kind = "nota"
            self.out.append('<div class="lc-note">'); self.stack.append("div"); return
        if tag == "h1":
            self.skip = 1; return
        if tag == "img":
            src = a.get("src", "")
            if src and not src.startswith("data:"):
                full = urllib.parse.urljoin(self.base, src)
                if "/media/" in full or "/training/" in full or full.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp")):
                    k = len(self.imgs); self.imgs.append(full)
                    self.out.append(f'<img alt="{html.escape(a.get("alt",""))}" data-i="{k}">')
            return
        if tag == "a":
            href = urllib.parse.urljoin(self.base, a.get("href", ""))
            self.out.append(f'<a href="{html.escape(href)}" target="_blank" rel="noopener">'); self.stack.append("a"); return
        if tag in ALLOWED:
            self.out.append(f"<{tag}>")
            if tag not in VOID: self.stack.append(tag)
        elif tag in ("div", "span", "section", "figure", "figcaption", "ul"):
            self.stack.append(None)
    def handle_endtag(self, tag):
        if self.skip:
            if tag not in VOID: self.skip -= 1
            return
        if tag in VOID: return
        if self.stack:
            t = self.stack.pop()
            if t: self.out.append(f"</{t}>")
    def handle_data(self, d):
        if not self.skip: self.out.append(html.escape(d))

def unit_urls(mod):
    base = mod["url"].split("?")[0].rstrip("/")
    try:
        page = get(base + "/")
        found = []
        for hr in re.findall(r'href="(\d+-[a-z0-9-]+)(?:/|\?|")', page):
            if hr not in found: found.append(hr)
        if found:
            return [f"{base}/{x}/" for x in found]
    except Exception:
        pass
    return [f"{base}/{i+1}-{u.split('.')[-1]}/" for i, u in enumerate(mod["units"])]

def parse_unit(url):
    try:
        h = get(url)
    except Exception:
        return None
    i = h.find('id="unit-inner-section"')
    if i < 0: return None
    seg = h[h.index(">", i) + 1:]
    j = min([k for k in (seg.find('id="next-section"'), seg.find('class="modular-content-footer'), seg.find("<footer"), seg.find('id="unit-feedback')) if k > 0] or [len(seg)])
    seg = seg[:j]
    title = re.search(r'id="module-unit-title"[^>]*>(.*?)</h1>', seg, re.S)
    title = html.unescape(re.sub("<[^>]+>", "", title.group(1))).strip() if title else ""
    p = Clean(url.rstrip("/")); p.feed(seg)
    body = "".join(p.out)
    for k, src in enumerate(p.imgs):
        d = img_data(src)
        body = body.replace(f'data-i="{k}"', f'src="{d}"' if d else 'hidden')
    body = re.sub(r"^\s*<ul>\s*<li>\d+ minutos?</li>\s*</ul>", "", body.strip())
    body = re.sub(r"<(p|li|div)>\s*</\1>", "", body)
    body = body.strip()
    if len(re.sub(r"<[^>]+>", "", body).strip()) < 20:
        return None
    return {"t": title, "u": url, "h": body}

def main(out):
    import os
    os.makedirs(out + "/content", exist_ok=True)
    b = f"https://learn.microsoft.com/api/catalog/?locale={LOCALE}&type="
    cs = json.loads(get(b + "courses"))["courses"]
    lps = {x["uid"]: x for x in json.loads(get(b + "learningPaths"))["learningPaths"]}
    mods = {x["uid"]: x for x in json.loads(get(b + "modules"))["modules"]}
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else list(COURSES)
    index = {}
    for key in only:
        sgs = [{"uid": u} for u in CUSTOM[key]["paths"]] if key in CUSTOM else next(x for x in cs if x["uid"] == "course." + COURSES[key])["study_guide"]
        for sg in sgs:
            lp = lps.get(sg["uid"])
            if not lp: print("sin ruta", sg["uid"], flush=True); continue
            for mu in lp["modules"]:
                m = mods.get(mu)
                if not m: continue
                slug = m["url"].split("?")[0].rstrip("/").split("/")[-1]
                urls = unit_urls(m)
                with ThreadPoolExecutor(4) as ex:
                    units = list(ex.map(lambda u: parse_unit(u) if True else None, urls))
                units = [u for u in units if u]
                data = {"t": m["title"], "u": m["url"].split("?")[0], "min": m.get("duration_in_minutes", 0), "units": units}
                s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
                open(f"{out}/content/{slug}.json", "w", encoding="utf-8").write(s)
                index[slug] = {"units": len(units), "kb": len(s) // 1024}
                print(key, slug, len(units), "unidades", len(s) // 1024, "KB", flush=True)
    json.dump(index, open(out + "/content/index.json", "w"))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../")
