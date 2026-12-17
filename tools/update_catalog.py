#!/usr/bin/env python3
"""Actualiza los datos oficiales de certificaciones de Microsoft dentro de index.html.

Uso:   python3 update_catalog.py ../index.html
Corre una vez al mes. Solo usa la biblioteca estándar de Python.

Fuentes (públicas, de Microsoft Learn):
  - API del catálogo:  https://learn.microsoft.com/api/catalog/?type=certifications&locale=es-es
  - Guías de estudio:  https://learn.microsoft.com/es-es/credentials/certifications/resources/study-guides/<examen>
Reemplaza el bloque entre /*CATALOG:START*/ y /*CATALOG:END*/ del HTML.
No copia imágenes ni logotipos de Microsoft: solo texto, enlaces y fechas.
"""
import base64, html, json, re, sys, time, urllib.request
from datetime import date

LOCALE = "es-es"
UA = {"User-Agent": "Mozilla/5.0 (compatible; study-portal-catalog-updater)"}
# certificación (uid sin el prefijo "certification.") -> código de examen con guía de estudio
CERT_EXAM = {
    "azure-fundamentals": "az-900", "azure-administrator": "az-104",
    "security-compliance-and-identity-fundamentals": "sc-900",
    "azure-developer": "az-204", "azure-solutions-architect": "az-305",
    "azure-security-engineer": "az-500", "identity-and-access-administrator": "sc-300",
    "security-operations-analyst": "sc-200", "cybersecurity-architect-expert": "sc-100",
    "azure-network-engineer-associate": "az-700", "azure-virtual-desktop-specialty": "az-140",
    "devops-engineer": "az-400", "m365-fundamentals": "ms-900",
    "m365-administrator": "ms-102", "modern-desktop": "md-102",
    "power-platform-fundamentals": "pl-900", "azure-data-fundamentals": "dp-900",
    "azure-ai-fundamentals": "ai-900", "azure-ai-engineer": "ai-102",
    "azure-database-administrator-associate": "dp-300",
}

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(2 + i * 3)

COURSES = {"az104": "az-104t00", "az900": "az-900t00", "sc900": "sc-900t00", "sc300": "sc-300t00", "sc200": "sc-200t00", "az305": "az-305t00", "az700": "az-700t00", "az400": "az-400t00", "dp900": "dp-900t00", "pl900": "pl-900t00", "sc100": "sc-100t00", "md102": "md-102t00", "az140": "az-140t00", "dp300": "dp-300t00"}
CUSTOM = {
    "az500": {"t": "Tecnologías de seguridad de Microsoft Azure", "code": "AZ-500", "u": "https://learn.microsoft.com/es-es/credentials/certifications/resources/study-guides/az-500",
              "paths": ["learn.security.manage-identity-and-access", "learn.wwl.implement-network-security-controls-azure", "learn.wwl.secure-compute-storage-databases", "learn.wwl.secure-azure-services-workloads-defender-cloud"]},
    "ms102": {"t": "Administrador de Microsoft 365", "code": "MS-102", "u": "https://learn.microsoft.com/es-es/credentials/certifications/resources/study-guides/ms-102",
              "paths": ["learn.wwl.configure-microsoft-365-tenant", "learn.wwl.manage-your-microsoft-365-tenant", "learn.wwl.implement-identity-synchronization", "learn.wwl.implement-threat-protection-use-microsoft-365-defender", "learn.wwl.manage-security-services-microsoft-365-defender", "learn.wwl.explore-data-governance-microsoft-365", "learn.wwl.implement-compliance-microsoft-365", "learn.wwl.ms-102-manage-compliance-microsoft-365"]},
}

def get_bytes(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()

def clean(t):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return re.sub(r"\n\s*\n+", "\n", t)

def text_of(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()

def parse_guide(code):
    t = clean(get(f"https://learn.microsoft.com/{LOCALE}/credentials/certifications/resources/study-guides/{code}"))
    lines = [l.strip() for l in t.split("\n") if l.strip()]
    title = next((l for l in lines if l.lower().startswith("guía de estudio del examen")), code.upper())
    title = re.sub(r"\s*\|\s*Microsoft Learn$", "", title.replace("\xa0", " "))
    title = re.sub(r"^Guía de estudio del examen\s*", "", title)
    since = next((l for l in lines if l.lower().startswith("aptitudes medidas")), "")
    areas = []
    try:
        i = next(k for k, l in enumerate(lines) if l.lower().startswith("aptitudes de un vistazo"))
    except StopIteration:
        return {"title": title, "since": since, "areas": areas}
    for l in lines[i + 1:]:
        m = re.match(r"^(.*?)\s*\((\d+\s*[-–]\s*\d+)\s*%\)\s*$", l)
        if not m:
            if areas:
                break
            continue
        if any(a["n"] == m.group(1) for a in areas):
            break  # empezó la sección detallada
        areas.append({"n": m.group(1).replace("\xa0", " "), "w": re.sub(r"\s*[-–]\s*", "–", m.group(2)) + "%"})
    return {"title": title, "since": since, "areas": areas}

def main(path):
    certs_raw = json.loads(get(f"https://learn.microsoft.com/api/catalog/?type=certifications&locale={LOCALE}"))["certifications"]
    certs = []
    for c in certs_raw:
        key = c["uid"].replace("certification.", "")
        if c.get("certification_type") in ("mcsa", "mcsd", "mcse", "mta", "mos") or key.endswith("-erlr"):
            continue  # certificaciones retiradas o heredadas
        certs.append({
            "id": key, "t": text_of(c["title"]).replace("Certificado por Microsoft: ", "").replace("Microsoft Certificado: ", ""),
            "d": text_of(c["subtitle"])[:260], "u": c["url"].split("?")[0],
            "tp": c.get("certification_type", ""), "lv": (c.get("levels") or [""])[0],
            "ro": (c.get("roles") or [])[:3], "m": (c.get("last_modified") or "")[:10],
            "ex": CERT_EXAM.get(key, ""),
            "ic": (c.get("icon_url") or "").split("/")[-1].replace("microsoft-certified-", "").replace("-badge.svg", "") if "microsoft-certified-" in (c.get("icon_url") or "") else "",
        })
    certs.sort(key=lambda x: (not x["ex"], x["tp"] != "fundamentals", x["tp"] != "role-based", x["t"]))
    guides = {}
    for code in sorted(set(CERT_EXAM.values())):
        try:
            g = parse_guide(code)
            if g["areas"]:
                guides[code] = g
        except Exception as e:
            print("sin guía", code, e, file=sys.stderr)
        time.sleep(0.4)
    badges = {}
    for n in sorted({x["ic"] for x in certs if x["ic"]}):
        try:
            raw = get_bytes(f"https://learn.microsoft.com/{LOCALE}/media/learn/certification/badges/microsoft-certified-{n}-badge.svg")
            badges[n] = "data:image/svg+xml;base64," + base64.b64encode(raw).decode()
        except Exception as e:
            print("sin insignia", n, e, file=sys.stderr)
    courses = {}
    try:
        base = f"https://learn.microsoft.com/api/catalog/?locale={LOCALE}&type="
        cs = json.loads(get(base + "courses"))["courses"]
        lps = {x["uid"]: x for x in json.loads(get(base + "learningPaths"))["learningPaths"]}
        mods = {x["uid"]: x for x in json.loads(get(base + "modules"))["modules"]}
        for key, code in COURSES.items():
            c = next((x for x in cs if x["uid"] == "course." + code), None)
            if not c:
                continue
            paths = []
            for sg in c.get("study_guide", []):
                lp = lps.get(sg["uid"])
                if not lp:
                    continue
                try:
                    ic = "data:image/svg+xml;base64," + base64.b64encode(get_bytes(lp["icon_url"])).decode()
                except Exception:
                    ic = ""
                paths.append({"t": lp["title"], "min": lp.get("duration_in_minutes", 0), "u": lp["url"].split("?")[0], "ic": ic,
                              "mods": [{"t": mods[m]["title"], "min": mods[m].get("duration_in_minutes", 0), "u": mods[m]["url"].split("?")[0]} for m in lp.get("modules", []) if m in mods]})
            courses[key] = {"t": text_of(c["title"]), "code": c["course_number"], "u": c["url"].split("?")[0], "h": c.get("duration_in_hours", 0), "paths": paths}
        for key, cu in CUSTOM.items():
            paths = []
            for uid in cu["paths"]:
                lp = lps.get(uid)
                if not lp:
                    continue
                try:
                    ic = "data:image/svg+xml;base64," + base64.b64encode(get_bytes(lp["icon_url"])).decode()
                except Exception:
                    ic = ""
                paths.append({"t": lp["title"], "min": lp.get("duration_in_minutes", 0), "u": lp["url"].split("?")[0], "ic": ic,
                              "mods": [{"t": mods[m]["title"], "min": mods[m].get("duration_in_minutes", 0), "u": mods[m]["url"].split("?")[0]} for m in lp.get("modules", []) if m in mods]})
            courses[key] = {"t": cu["t"], "code": cu["code"], "u": cu["u"], "h": round(sum(p["min"] for p in paths) / 60), "paths": paths}
    except Exception as e:
        print("sin cursos", e, file=sys.stderr)
    data = {"courses": courses, "badges": badges, "updated": date.today().isoformat(), "source": "Microsoft Learn (API de catálogo y guías de estudio)", "certs": certs, "guides": guides}
    block = "/*CATALOG:START*/const CATALOG=" + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";/*CATALOG:END*/"
    s = open(path, encoding="utf-8").read()
    s2, n = re.subn(r"/\*CATALOG:START\*/.*?/\*CATALOG:END\*/", lambda m: block, s, count=1, flags=re.S)
    if n != 1:
        sys.exit("No se encontró el bloque /*CATALOG:START*/ ... /*CATALOG:END*/ en " + path)
    open(path, "w", encoding="utf-8").write(s2)
    print(f"Catálogo actualizado: {len(certs)} certificaciones, {len(guides)} guías de estudio ({data['updated']})")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../index.html")
