#!/usr/bin/env python3
"""Build lorcana.ics: Disney Lorcana events from the Ravensburger Play Hub within a radius of a town,
plus every Challenge and CCQ the Play Hub lists, plus the hand-picked events in extra_events.json."""
import datetime as dt, hashlib, json, math, re, sys, time, urllib.parse, urllib.request

API = "https://api.cloudflare.ravensburgerplay.com/hydraproxy/api/v2/events/"
HERE = __file__.rsplit("/", 1)[0] if "/" in __file__ else "."
cfg = json.load(open(f"{HERE}/config.json", encoding="utf-8"))

def get(q):
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={
        "Referer": "https://tcg.ravensburgerplay.com/", "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (lorcana-calendar)"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 3: raise
            time.sleep(5 * (attempt + 1))

def fetch(miles):
    today = dt.date.today()
    q = {"game_slug": "disney-lorcana", "latitude": cfg["latitude"], "longitude": cfg["longitude"],
         "num_miles": miles, "display_statuses": "upcoming", "page_size": 100,
         "start_date_after": f"{today}T00:00:00Z",
         "start_date_before": f"{today + dt.timedelta(days=cfg['days_ahead'])}T23:59:59Z"}
    out, page = [], 1
    while page and page < 80:
        q["page"] = page
        d = get(q)
        out += d.get("results") or []
        page = d.get("next_page_number")
        time.sleep(0.4)
    return out

def kind(e):
    tpl = e.get("event_configuration_template") or ""
    tpl = tpl.get("name", "") if isinstance(tpl, dict) else str(tpl)
    t = f"{e.get('name','')} {tpl}".lower()
    if re.search(r"challenge championship qualifier|\bccq\b", t): return "ccq"
    if re.search(r"disney lorcana challenge(?! championship)", t): return "dlc"
    if re.search(r"set champ", t): return "setchamp"
    if re.search(r"league|ligue|liga|weekly|locals|casual|learn|play night|soir[eé]e|initiation|beginner|d[eé]butant|illumineer.?s quest", t): return "league"
    return "store"

def km(a, b, c, d):
    r = math.pi / 180
    x = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))

def esc(t): return str(t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")
def fold(line):
    b = line.encode("utf-8"); out = []
    while len(b) > 73:
        cut = 73
        while (b[cut] & 0xC0) == 0x80: cut -= 1
        out.append(b[:cut].decode()); b = b" " + b[cut:]
    out.append(b.decode()); return "\r\n".join(out)
def utc(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc)

def main():
    miles = max(250, math.ceil(cfg["radius_km"] / 1.609) + 5)
    raw = fetch(miles)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//lorcana-calendar//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:" + esc(cfg["calendar_name"]), "X-WR-TIMEZONE:Europe/Zurich",
             "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H"]
    seen, n, nxt = set(), 0, []
    for e in sorted(raw, key=lambda x: x.get("start_datetime") or ""):
        if e.get("id") in seen or not e.get("start_datetime") or e.get("event_is_online"): continue
        seen.add(e.get("id"))
        k = kind(e); st = e.get("store") or {}
        la = e.get("latitude") or st.get("latitude"); lo = e.get("longitude") or st.get("longitude")
        dist = km(cfg["latitude"], cfg["longitude"], la, lo) if la is not None and lo is not None else None
        if k not in ("ccq", "dlc"):
            if dist is None or dist > cfg["radius_km"]: continue
            if k == "league" and not cfg["include_league_nights"]: continue
        a = utc(e["start_datetime"])
        b = utc(e["end_datetime"]) if e.get("end_datetime") else a + dt.timedelta(hours=5)
        if b <= a: b = a + dt.timedelta(hours=5)
        url = f"https://tcg.ravensburgerplay.com/events/{e['id']}"
        gf = (e.get("gameplay_format") or {}).get("name") or ""
        cost = e.get("cost_in_cents"); cur = e.get("currency") or ""
        info = [f"Play Hub: {url}", gf,
                ("Free" if cost == 0 else f"{cost/100:g} {cur}") if cost is not None else "",
                f"{e.get('registered_user_count') or 0} of {e['capacity']} places taken" if e.get("capacity") else "",
                f"{round(dist)} km from {cfg['center_name']}" if dist is not None else ""]
        place = ", ".join(x for x in [st.get("name"), (e.get("full_address") or "").replace("\n", ", ")] if x)
        nxt.append({"id": f"rph-{e['id']}", "name": (e.get("name") or "Lorcana event").strip(), "start": a.isoformat().replace("+00:00", "Z"),
                    "end": b.isoformat().replace("+00:00", "Z"), "allDay": False, "store": st.get("name") or "", "city": st.get("city") or "",
                    "km": round(dist) if dist is not None else None, "kind": k, "url": url, "cost": cost, "currency": cur,
                    "capacity": e.get("capacity") or None, "registered": e.get("registered_user_count") or 0})
        lines += ["BEGIN:VEVENT", f"UID:rph-{e['id']}@lorcana-calendar", "DTSTAMP:" + now,
                  "DTSTART:" + a.strftime("%Y%m%dT%H%M%SZ"), "DTEND:" + b.strftime("%Y%m%dT%H%M%SZ"),
                  "SUMMARY:" + esc((e.get("name") or "Lorcana event").strip()), "LOCATION:" + esc(place),
                  "DESCRIPTION:" + esc("\n".join(x for x in info if x)), "URL:" + url, "END:VEVENT"]
        n += 1
    today = dt.date.today().isoformat()
    for x in json.load(open(f"{HERE}/extra_events.json", encoding="utf-8")):
        if (x.get("end") or x["start"]) < today: continue
        end = dt.date.fromisoformat(x.get("end") or x["start"]) + dt.timedelta(days=1)
        lines += ["BEGIN:VEVENT", f"UID:{x['id']}@lorcana-calendar", "DTSTAMP:" + now,
                  "DTSTART;VALUE=DATE:" + x["start"].replace("-", ""), "DTEND;VALUE=DATE:" + end.strftime("%Y%m%d"),
                  "SUMMARY:" + esc(x["name"]), "LOCATION:" + esc(x.get("place")),
                  "DESCRIPTION:" + esc("\n".join(v for v in [("Event page: " + x["url"]) if x.get("url") else "", x.get("note", "")] if v))]
        nxt.append({"id": x["id"], "name": x["name"], "start": x["start"], "end": x.get("end") or x["start"], "allDay": True,
                    "store": x.get("place") or "", "city": x.get("city") or "", "km": None, "kind": x.get("kind") or "big", "url": x.get("url") or "",
                    "cost": None, "currency": "", "capacity": None, "registered": 0})
        if x.get("url"): lines.append("URL:" + x["url"])
        lines.append("END:VEVENT"); n += 1
    lines.append("END:VCALENDAR")
    body = "\r\n".join(fold(l) for l in lines) + "\r\n"
    open(f"{HERE}/lorcana.ics", "w", encoding="utf-8", newline="").write(body)
    nxt.sort(key=lambda v: v["start"])
    json.dump({"updated": now, "center": cfg["center_name"], "radius_km": cfg["radius_km"], "events": nxt},
              open(f"{HERE}/next.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{n} events written to lorcana.ics ({len(raw)} fetched)")
    if n == 0: sys.exit("No events: not overwriting with an empty calendar is safer, so failing.")

if __name__ == "__main__":
    main()
