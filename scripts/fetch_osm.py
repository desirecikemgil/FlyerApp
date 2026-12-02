"""Holt Gebäude, Adressen und Einrichtungen für Hermsdorf + Waidmannslust von der Overpass API
und speichert sie verschlankt als osm.json (wird von index.html geladen)."""
import json, sys, time, urllib.parse, urllib.request

BB = "52.59606,13.27985,52.62920,13.33823"  # S,W,N,E inkl. Rand
QUERY = f'[out:json][timeout:180];(way["building"]({BB});relation["building"]["type"="multipolygon"]({BB}););out geom qt;node["addr:housenumber"]({BB});out qt;(nwr["amenity"~"^(nursing_home|social_facility|school|kindergarten)$"]({BB});nwr["healthcare"="nursing_home"]({BB});nwr["social_facility"]({BB});nwr["leisure"~"^(playground|pitch|sports_centre)$"]({BB}););out center tags qt;'
ENDPOINTS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
             "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
KEEP = {"building", "building:levels", "roof:levels", "building:flats", "amenity", "healthcare", "social_facility",
        "social_facility:for", "leisure", "name", "shop", "office", "craft"}

def slim_tags(t):
    return {k: v for k, v in (t or {}).items() if k in KEEP or k.startswith("addr:")}

def r6(p):
    return {"lat": round(p["lat"], 6), "lon": round(p["lon"], 6)}

def slim(e):
    o = {"type": e["type"], "id": e["id"]}
    if e.get("tags"): o["tags"] = slim_tags(e["tags"])
    if "lat" in e: o.update(r6(e))
    if "center" in e: o["center"] = r6(e["center"])
    if "geometry" in e: o["geometry"] = [r6(p) for p in e["geometry"] if p]
    if "members" in e:
        o["members"] = [{"type": m["type"], "role": m.get("role", ""), **({"geometry": [r6(p) for p in m["geometry"] if p]} if m.get("geometry") else {})} for m in e["members"]]
    return o

def fetch():
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    errs = []
    for attempt in range(4):
        for url in ENDPOINTS:
            try:
                req = urllib.request.Request(url, data=data, headers={"User-Agent": "FlyerRadar/1.0 (github.com/desirecikemgil/FlyerApp)"})
                with urllib.request.urlopen(req, timeout=240) as r:
                    j = json.loads(r.read())
                n = len(j.get("elements", []))
                print(f"{url}: {n} Elemente", flush=True)
                if n > 2000:
                    return j, url.split("/")[2]
                errs.append(f"{url}: nur {n} Elemente")
            except Exception as ex:
                errs.append(f"{url}: {ex}"); print(errs[-1], flush=True)
        time.sleep(60 * (attempt + 1))
    sys.exit("Overpass nicht erreichbar:\n" + "\n".join(errs))

j, src = fetch()
els = [slim(e) for e in j["elements"]]
nb = sum(1 for e in els if e.get("tags", {}).get("building") and "geometry" in e)
na = sum(1 for e in els if e["type"] == "node" and "addr:housenumber" in e.get("tags", {}))
out = {"t": int(time.time() * 1000), "src": src, "osm_base": j.get("osm3s", {}).get("timestamp_osm_base"), "elements": els}
with open("osm.json", "w") as f:
    json.dump(out, f, separators=(",", ":"), ensure_ascii=False)
print(f"osm.json: {nb} Gebäude, {na} Adresspunkte, Stand {out['osm_base']}")
