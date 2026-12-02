# Flyer-Radar Hermsdorf · Waidmannslust

Web-App zum Flyer-Verteilen: Karte mit Live-Standort, Häuser eingefärbt nach geschätztem Anteil junger Bewohner.

- Daten: Zensus 2022 (100-m-Gitter), Einwohnerregister Berlin 30.06.2026 (LOR-Planungsräume), OpenStreetMap (Gebäude, live geladen)
- Alles steckt in `index.html` (MapLibre GL JS 4.7.1 eingebettet, BSD-3-Clause).
- Läuft nur über https (z. B. GitHub Pages), weil Standort und Datenabruf sonst gesperrt sind.
