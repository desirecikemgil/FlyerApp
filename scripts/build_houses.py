"""Bereitet aus osm.json die Wohnhäuser für die App vor (houses.json).

Läuft in der GitHub Action nach fetch_osm.py. Die App muss danach nur noch
die Häuser dekodieren und mit dem Zensus-Gitter verrechnen – keine schwere
Geometrie-Arbeit mehr auf dem Handy.

Ausgabeformat (kompakt):
  b:   [[id, typ, geschosse, wohnungen, senior, [[straße, nr], ...], ring], ...]
       ring = [lon0, lat0, dlon1, dlat1, ...] in Mikrograd (1e-6), Deltas ab Punkt 2
  poi: [[art, name, lon, lat], ...]
"""
import json, math, re, sys, time
from collections import defaultdict

SRC = sys.argv[1] if len(sys.argv) > 1 else "osm.json"
OUT = sys.argv[2] if len(sys.argv) > 2 else "houses.json"

area_geom = json.load(open("data/area.geojson"))["geometry"]
AREA = [area_geom["coordinates"]] if area_geom["type"] == "Polygon" else area_geom["coordinates"]
LAT0 = 52.615
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110574.0

RES_T = {"house", "detached", "semidetached_house", "terrace", "apartments", "residential", "bungalow", "dormitory", "farm", "semi", "villa"}
NONRES_T = set("garage garages carport shed roof hut cabin greenhouse industrial commercial retail warehouse office church chapel school kindergarten public civic hospital service transformer_tower train_station ruins sports_hall toilets kiosk boathouse allotment_house bunker government supermarket parking stable barn container tent storage_tank water_tower grandstand pavilion sports_centre college university fire_station religious mosque temple gatehouse manufacture farm_auxiliary shelter bridge tower static_caravan".split())
SENIOR_RX = re.compile(r"senior|pflege|altenheim|alten-|seniorenwohn|residenz|betreut|hospiz|stift\b", re.I)


def xy(lon, lat):
    return (lon * KX, lat * KY)


def pip(x, y, ring):
    ins = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def in_area(lon, lat):
    for poly in AREA:
        if pip(lon, lat, poly[0]) and not any(pip(lon, lat, h) for h in poly[1:]):
            return True
    return False


def ring_area_centroid(pts):
    a = cx = cy = 0.0
    j = len(pts) - 1
    for i in range(len(pts)):
        f = pts[j][0] * pts[i][1] - pts[i][0] * pts[j][1]
        a += f; cx += (pts[j][0] + pts[i][0]) * f; cy += (pts[j][1] + pts[i][1]) * f
        j = i
    if abs(a) < 1e-9:
        return 0.0, (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return abs(a / 2), (cx / (3 * a), cy / (3 * a))


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l = dx * dx + dy * dy
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l)) if l else 0
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def dist_to(x, y, b):
    if pip(x, y, b["xy"]):
        return 0.0
    r = b["xy"]
    return min(seg_dist(x, y, *r[j], *r[i]) for i, j in zip(range(len(r)), [len(r) - 1] + list(range(len(r) - 1))))


def stitch(members):
    segs = [[(p["lon"], p["lat"]) for p in m["geometry"]] for m in members
            if m.get("type") == "way" and m.get("role", "") in ("outer", "") and len(m.get("geometry") or []) > 1]
    eq = lambda a, b: abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9
    rings = []
    while segs:
        r = segs.pop(0); guard = 0
        while not eq(r[0], r[-1]) and guard < 500:
            guard += 1
            k = next((i for i, s in enumerate(segs) if eq(s[0], r[-1]) or eq(s[-1], r[-1])), None)
            if k is None:
                break
            s = segs.pop(k)
            if not eq(s[0], r[-1]):
                s = s[::-1]
            r = r + s[1:]
        if len(r) > 3 and eq(r[0], r[-1]):
            rings.append(r)
    return rings


def main():
    raw = json.load(open(SRC))
    els = raw["elements"]
    bld, addr_n, pois, seen = [], [], [], set()
    for e in els:
        t = e.get("tags") or {}
        if e["type"] in ("way", "relation") and t.get("building") and ("geometry" in e or "members" in e) and "center" not in e:
            bld.append(e)
        elif e["type"] == "node" and t.get("addr:housenumber") and not (t.get("amenity") or t.get("leisure") or t.get("healthcare") or t.get("social_facility")):
            addr_n.append(e)
        if (t.get("amenity") or t.get("leisure") or t.get("healthcare") or t.get("social_facility")) and ("center" in e or e["type"] == "node"):
            k = e["type"] + str(e["id"])
            if k not in seen:
                seen.add(k); pois.append(e)

    B, grid, by_id = [], defaultdict(list), {}
    for e in bld:
        t = e["tags"]
        if e["type"] == "way":
            ring = [(p["lon"], p["lat"]) for p in e["geometry"]]
            if len(ring) < 4:
                continue
        else:
            rings = stitch(e.get("members") or [])
            if not rings:
                continue
            ring = max(rings, key=len)
        pts = [xy(*p) for p in ring]
        area, (cx, cy) = ring_area_centroid(pts)
        if area < 6:
            continue
        clon, clat = cx / KX, cy / KY
        if not in_area(clon, clat):
            continue
        typ = (t.get("building") or "yes").lower()
        b = dict(id=("w" if e["type"] == "way" else "r") + str(e["id"]), ring=ring, xy=pts, x=cx, y=cy, area=area, type=typ, tags=t,
                 addr=[(t.get("addr:street") or t.get("addr:place") or "", t["addr:housenumber"])] if t.get("addr:housenumber") else [], senior=False)
        B.append(b); by_id[b["id"]] = b
        grid[(int(cx // 60), int(cy // 60))].append(b)

    def find(x, y):
        i, j = int(x // 60), int(y // 60)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for b in grid.get((i + di, j + dj), ()):
                    if pip(x, y, b["xy"]):
                        return b
        return None

    loose = []
    for n in addr_n:
        x, y = xy(n["lon"], n["lat"])
        a = (n["tags"].get("addr:street") or n["tags"].get("addr:place") or "", n["tags"]["addr:housenumber"])
        b = find(x, y)
        if b:
            b["addr"].append(a)
        else:
            loose.append((x, y, a))
    for x, y, a in loose:
        best, bd = None, 12.0
        i, j = int(x // 60), int(y // 60)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for b in grid.get((i + di, j + dj), ()):
                    if b["addr"] or b["area"] < 40 or b["type"] in NONRES_T:
                        continue
                    d = dist_to(x, y, b)
                    if d < bd:
                        bd, best = d, b
        if best:
            best["addr"].append(a)

    poi_out = []
    for p in pois:
        t = p["tags"]
        c = p.get("center") or {"lon": p.get("lon"), "lat": p.get("lat")}
        if c["lon"] is None:
            continue
        sf = t.get("social_facility", "")
        senior = (t.get("amenity") == "nursing_home" or t.get("healthcare") == "nursing_home"
                  or re.search(r"nursing_home|assisted_living", sf) is not None
                  or re.search(r"senior|elderly", t.get("social_facility:for", "")) is not None
                  or ((t.get("amenity") == "social_facility" or sf) and SENIOR_RX.search(t.get("name", "")) is not None))
        if senior:
            own = by_id.get(("w" if p["type"] == "way" else "r") + str(p["id"])) if p["type"] != "node" else None
            b = own or find(*xy(c["lon"], c["lat"]))
            if b:
                b["senior"] = True
        kind = ("Schule" if t.get("amenity") == "school" else "Kita" if t.get("amenity") == "kindergarten"
                else "Spielplatz" if t.get("leisure") == "playground" else "Sport" if t.get("leisure") in ("pitch", "sports_centre")
                else "Senioren" if senior else None)
        if kind and in_area(c["lon"], c["lat"]):
            poi_out.append([kind, t.get("name", ""), round(c["lon"], 6), round(c["lat"], 6)])

    for b in B:
        nm = b["tags"].get("name", "")
        if SENIOR_RX.search(nm) and (b["tags"].get("amenity") or b["type"] in ("apartments", "residential") or b["tags"].get("social_facility")):
            b["senior"] = True

    def residential(b):
        if b["senior"]:
            return True
        t, tg = b["type"], b["tags"]
        if tg.get("amenity") and not re.search(r"social_facility|nursing_home", tg["amenity"]):
            return False
        if tg.get("shop") or tg.get("office") or tg.get("craft"):
            return bool(b["addr"]) and t not in ("retail", "commercial")
        if t in RES_T:
            return b["area"] >= 25
        if t in NONRES_T:
            return False
        return bool(b["addr"]) and b["area"] >= 45

    out_b = []
    for b in B:
        if not residential(b):
            continue
        tg = b["tags"]
        try:
            lv = float(tg.get("building:levels", "")) + 0.5 * float(tg.get("roof:levels", "0") or 0)
        except ValueError:
            lv = 0.0
        try:
            flats = int(float(tg.get("building:flats", "0")))
        except ValueError:
            flats = 0
        ring = b["ring"]
        enc, plon, plat = [], None, None
        for lon, lat in ring:
            ilon, ilat = round(lon * 1e6), round(lat * 1e6)
            if plon is None:
                enc += [ilon, ilat]
            else:
                enc += [ilon - plon, ilat - plat]
            plon, plat = ilon, ilat
        addrs = sorted(set(b["addr"]), key=lambda a: (a[0], int(re.match(r"\d*", a[1]).group() or 0), a[1]))
        out_b.append([b["id"], b["type"], round(lv, 1) if lv > 0 else 0, flats, 1 if b["senior"] else 0, [list(a) for a in addrs], enc])

    out = dict(v=2, t=raw.get("t") or int(time.time() * 1000), src=raw.get("src", "OpenStreetMap"), osm_base=raw.get("osm_base"),
               b=out_b, poi=poi_out)
    json.dump(out, open(OUT, "w"), separators=(",", ":"), ensure_ascii=False)
    print(f"{OUT}: {len(out_b)} Wohnhäuser ({sum(1 for b in out_b if not b[5])} ohne Adresse, {sum(b[4] for b in out_b)} Senioreneinrichtungen), {len(poi_out)} Orte")


if __name__ == "__main__":
    main()
