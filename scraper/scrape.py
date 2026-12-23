"""Scrapes Transport Canada's drone flight school table and records what's new."""
import json, re, sys, datetime, pathlib, random, time

URL = "https://tc.canada.ca/en/aviation/drone-safety/find-drone-flight-school"
URL_FR = "https://tc.canada.ca/fr/aviation/securite-drones/trouver-ecole-pilotage-drone"
HOME = "https://tc.canada.ca/en/aviation/drone-safety"
DATA = pathlib.Path("docs/schools.json")
NEW_MD = pathlib.Path("new_schools.md")
CHANGES = pathlib.Path("changes.json")
SCHEMA = 2

JS_API = """() => {
  const clean = h => { const d = document.createElement('div'); d.innerHTML = String(h ?? ''); return d.textContent.replace(/\\s+/g,' ').trim(); };
  if (!(window.jQuery && jQuery.fn.dataTable)) return null;
  for (const t of jQuery('table').toArray()) {
    if (!jQuery.fn.dataTable.isDataTable(t)) continue;
    const rows = jQuery(t).DataTable().rows().data().toArray();
    if (rows.length) return rows.map(r => (Array.isArray(r) ? r : Object.values(r)).map(clean));
  }
  return null;
}"""

JS_DOM = """() => {
  const clean = h => h.textContent.replace(/\\s+/g,' ').trim();
  const sel = document.querySelector('select[name$="_length"]');
  if (sel) { sel.value = sel.options[sel.options.length-1].value; sel.dispatchEvent(new Event('change', {bubbles:true})); }
  return [...document.querySelectorAll('table tbody tr')].map(tr => [...tr.querySelectorAll('td')].map(clean)).filter(r => r.length);
}"""

def norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()

def parse_row(r):
    """Row layout: [name+address+contact run together, street, street, city (EN), city (FR), '',
    email, phone, website, areas (EN), areas (FR)]."""
    big = r[0]
    if len(r) < 9:
        return {"name": big, "areas": ", ".join(r[1:]).strip()}
    street = r[1]
    name = big
    if street:
        i = big.find(street, 1)
        if i > 0:
            name = big[:i]
    city = re.sub(r"\s*Canada\s*$", "", r[3]).strip()
    areas = r[-2].strip()
    where = " · ".join(x for x in (city, "Serves: " + areas if areas else "") if x)
    return {"name": name.strip(), "areas": where,
            "email": r[-5], "phone": r[-4], "website": r[-3]}

STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
Object.defineProperty(navigator, 'languages', {get: () => ['en-CA','en','fr-CA','fr']});
Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
window.chrome = window.chrome || {runtime: {}};
const origQuery = window.navigator.permissions.query;
window.navigator.permissions.query = (p) => p.name === 'notifications'
  ? Promise.resolve({state: Notification.permission}) : origQuery(p);
"""

def _try_page(ctx, url):
    page = ctx.new_page()
    try:
        # Warm up on the parent section first, like a human navigating in.
        try:
            page.goto(HOME, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(random.randint(1500, 3500))
            page.mouse.move(random.randint(200, 900), random.randint(150, 600), steps=12)
            page.mouse.wheel(0, random.randint(200, 600))
            page.wait_for_timeout(random.randint(800, 2000))
        except Exception as e:
            print("warm-up failed:", e)
        resp = page.goto(url, wait_until="domcontentloaded", timeout=90000)
        print("HTTP status:", resp.status if resp else None, url)
        # Poll up to ~2 minutes for the table; security checks often clear
        # after a JS challenge. Reload once halfway through.
        rows = None
        for i in range(24):
            page.wait_for_timeout(5000)
            title = page.title()
            try:
                rows = page.evaluate(JS_API) or page.evaluate(JS_DOM)
            except Exception:
                rows = None
            if rows:
                break
            if i == 11:
                print("No table yet (title:", title, "); reloading once")
                try:
                    page.reload(wait_until="domcontentloaded", timeout=90000)
                except Exception as e:
                    print("reload failed:", e)
        pathlib.Path("debug.html").write_text(page.content(), encoding="utf-8")
        return rows
    finally:
        page.close()

def fetch_rows():
    from playwright.sync_api import sync_playwright
    last_err = None
    for attempt in range(3):
        if attempt:
            wait = 20 * attempt + random.randint(0, 10)
            print(f"Retry {attempt}: waiting {wait}s")
            time.sleep(wait)
        try:
            with sync_playwright() as p:
                b = p.chromium.launch(args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-first-run", "--no-default-browser-check"])
                ctx = b.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    locale="en-CA", timezone_id="America/Vancouver",
                    viewport={"width": 1366, "height": 900},
                    extra_http_headers={
                        "Accept-Language": "en-CA,en;q=0.9,fr-CA;q=0.8,fr;q=0.7",
                        "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                        "sec-ch-ua-mobile": "?0",
                        "sec-ch-ua-platform": '"Windows"',
                        "Upgrade-Insecure-Requests": "1",
                    })
                ctx.add_init_script(STEALTH)
                rows = _try_page(ctx, URL)
                if not rows:
                    print("English page gave no rows; trying French page")
                    rows = _try_page(ctx, URL_FR)
                b.close()
            if rows:
                return [parse_row(r) for r in rows if r and r[0]]
            print(f"Attempt {attempt + 1}: no rows")
        except Exception as e:
            last_err = e
            print(f"Attempt {attempt + 1} failed:", e)
    if last_err:
        print("Last error:", last_err)
    return []

def merge(prev, rows, today, now):
    old = {norm(s["name"]): s for s in prev.get("schools", [])}
    first = not old
    seen, schools, added = set(), [], []
    for r in rows:
        k = norm(r["name"])
        if k in seen:
            continue
        seen.add(k)
        if k in old:
            s = old[k]; s.update({a: b for a, b in r.items() if b})
        else:
            s = dict(r); s["firstSeen"] = None if first else today
            if not first: added.append(s)
        s["lastSeen"] = today
        schools.append(s)
    gone = [dict(name=s["name"], areas=s.get("areas", ""), email=s.get("email", ""),
                 phone=s.get("phone", ""), website=s.get("website", ""), removedOn=today)
            for k, s in old.items() if k not in seen]
    removed = (gone + prev.get("removed", []))[:50]
    schools.sort(key=lambda s: s["name"].lower())
    out = {"v": SCHEMA, "lastChecked": now, "lastChanged": today if (added or gone) else prev.get("lastChanged"),
           "count": len(schools), "baseline": first or (prev.get("baseline", False) and not added),
           "schools": schools, "removed": removed}
    return out, added, gone

def main():
    rows = fetch_rows()
    if not rows:
        print("No rows found; leaving data untouched."); sys.exit(1)
    prev = json.loads(DATA.read_text()) if DATA.exists() else {}
    if prev.get("v") != SCHEMA:
        prev = {}   # older, messier format: start a fresh baseline
    if prev.get("count") and len(rows) < prev["count"] * 0.5:
        print(f"Only {len(rows)} rows vs {prev['count']} before; looks like a scrape problem."); sys.exit(1)
    now = datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
    out, added, gone = merge(prev, rows, now[:10], now)
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} schools, {len(added)} new, {len(gone)} removed")
    if added:
        NEW_MD.write_text("New drone flight schools on Transport Canada’s list:\n\n" +
            "\n".join(f"- **{s['name']}** — {s.get('areas') or 'no area listed'}" for s in added) + f"\n\n[Full list]({URL})\n", encoding="utf-8")
    if added or gone:
        # Consumed by scraper/send_alert.py in the workflow email step.
        CHANGES.write_text(json.dumps(
            {"date": now[:10], "total": out["count"], "added": added, "removed": gone},
            indent=1, ensure_ascii=False), encoding="utf-8")

if __name__ == "__main__":
    main()
