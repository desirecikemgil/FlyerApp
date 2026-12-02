# Flyer-Radar Hermsdorf · Waidmannslust

Web-App zum Flyer-Verteilen für den FCK Frohnau: Karte mit Live-Standort, Häuser eingefärbt nach geschätztem Anteil junger Bewohner.

**App:** https://desirecikemgil.github.io/FlyerApp/

## Aufbau
- `index.html` – die komplette App (MapLibre GL JS 4.7.1 eingebettet, BSD-3-Clause) inkl. Zensus-Gitter.
- `houses.json` – vorberechnete Wohnhäuser (Grundriss, Adressen, Geschosse, Senioreneinrichtungen). Wird jeden Montag automatisch erneuert.
- `scripts/fetch_osm.py` – holt Gebäude/Adressen über die Overpass API (OpenStreetMap).
- `scripts/build_houses.py` – erkennt Wohnhäuser, ordnet Adressen zu, kodiert kompakt.
- `.github/workflows/osm.yml` – führt beides aus (Montag früh, bei Änderungen an den Skripten, oder manuell unter „Actions“).
- `sw.js`, `manifest.json` – Offline-Cache und Installierbarkeit („Zum Startbildschirm hinzufügen“).

## Daten
Zensus 2022 (100-m-Gitter, dl-de/by-2-0), Einwohnerregister Berlin 30.06.2026 (AfS Berlin-Brandenburg, CC BY 3.0 DE),
LOR-Planungsräume 2021 (CC0), OpenStreetMap-Mitwirkende (ODbL). Werte pro Haus sind Schätzungen aus dem 100-m-Umfeld.
