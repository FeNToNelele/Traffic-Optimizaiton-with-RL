# Project Lampion

## HU

Jelzőlámpa-időzítő eszköz [SUMO](https://eclipse.dev/sumo/) alapon.

- OpenStreetMap-térkép importálása
- Egy-egy kereszteződés forgalmának átírása, és a következmények megnézése
- Jelzőterv-javaslat, ami megmutatja, miből és hogyan számolt
- Forgalmi adat automatikusan, két független forrásból (TomTom, HERE)

A korábbi, megerősítéses tanulásra épülő változat a `legacy-rl` ágon és az `rl-final` címkén érhető el.

## EN

Traffic signal timing tool built on [SUMO](https://eclipse.dev/sumo/).

- Import OpenStreetMap maps
- Edit traffic at an intersection and see the consequences
- Signal plan proposals that show their data and calculation method
- Traffic data collected automatically from two independent sources (TomTom, HERE)

The earlier reinforcement-learning version lives on the `legacy-rl` branch and the `rl-final` tag.

## Traffic data

Put the API keys into `.env` in the project root (never committed):

```
TOMTOM_API_KEY=...
HERE_API_KEY=...
```

Then collect once, or keep collecting every hour (26 Eger points hourly fit the free TomTom quota; every 15 minutes would not):

```
python -m lampion.traffic
python -m lampion.traffic --every 60
```

Measurement points come from the map import; readings go to `data/traffic/<date>.csv`.

## Map import

Download an area from OpenStreetMap and build the SUMO network, the list of signalised junctions and their measurement points (`south,west,north,east`):

```
python -m lampion.osm_import eger-center --bbox 47.8966,20.3627,47.9134,20.3871
```

## Layout

| Folder | Contents |
|---|---|
| `lampion/` | Application code |
| `maps/` | SUMO networks (Eger variants; old ones in `maps/_obsolete/`) |
| `flow_generator/` | Traffic flow tables (CSV) |
| `tools/` | Helper scripts, e.g. `export_ui_model.py` |
| `ui-prototype/` | Clickable UI prototype (static HTML) |
| `PRODUCT.md` | Product goals, users, principles |
