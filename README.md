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

## The app

```
python -m lampion.app
```

Opens in the browser on this computer. Choose a Hungarian town (8,000 to 250,000 residents) on the map and ask for suggestions. The first calculation takes some minutes; then the map shows the three most useful changes (streets to coordinate, lights to retime), how much waiting they save, where waiting grows and which junctions are overloaded. Click a light to see from close by when every direction has green, before and after, or an overloaded junction for what could be rebuilt there (lane arrows, a new lane, a roundabout), and "i" for how sure all this is. The same without the browser:

```
python -m lampion.city Gyöngyös
```

The first start downloads three source files (about 340 MB) to `data/sources/`. After that no map server is asked, for any town.

The software has four parts, which only exchange files, so each can be replaced on its own:

| Part | Question | Code | Result |
|---|---|---|---|
| Map importer | What do the streets and signals look like? | `osm_import` | `maps/<name>/map.net.xml`, `junctions.json` |
| Traffic estimate | How many cars go where, and when? | `stations`, `counts`, `demand` | `maps/<name>/flows_<hour>.json` |
| Optimizer | Which timings are best, do they hold up, and what is worth changing? | `optimize`, judged by `simulate`; `suggest`; `rebuild` with `space` for overloaded junctions | `outputs/<name>/signals/` |
| App | What does the user see? | `app`, `web/`, `closeup` | |

`city` runs them in this order. The sections below are about the single parts.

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

To avoid loading the OpenStreetMap servers, use a country file from [Geofabrik](https://download.geofabrik.de/europe/hungary.html) instead (`--pbf`). The traffic estimate needs this variant, because it also keeps buildings and facilities:

```
python -m lampion.osm_import eger --bbox 47.862,20.315,47.945,20.430 --pbf hungary.osm.pbf --signals 5872190568
```

At the end it lists the mapped signals that are not simulated. Pedestrian crossings away from junctions are normal there; for a real junction, add its OpenStreetMap node id with `--signals`. If a rebuild changes street ids, check `count_edges.json`.

## Traffic estimate

Estimates the cars per hour on every street from the census, facilities, route choice and the official counts, and prints how well it predicts each count it was not shown:

```
python -m lampion.demand eger --population grid_population.xlsx --counts counts.pdf --hour morning
```

- `counts.pdf`: yearly counts from [Magyar Közút](https://internet.kozut.hu/kozerdeku-adatok/orszagos-kozuti-adatbank/forgalomszamlalas/) (needs `pdftotext`)
- `grid_population.xlsx`: 1 km census grid from [KSH](https://www.ksh.hu/inspire_population_distribution_demography?lang=en) (2011 census)
- `maps/<name>/count_edges.json`: where each counting station is on the map

The Eger file was set by hand. For any other Hungarian town this command writes it:

```
python -m lampion.stations mako --pbf hungary.osm.pbf --counts counts.pdf --population grid_population.xlsx
```

It finds the stations from kilometre stones and road junctions. On small roads about 1 in 12 lands on a wrong section, so look at the result.

These flows are for a normal busy weekday. How much busier or quieter each month and Sundays are comes from the stations that count all year ("figyelemmel kísérése, I. kötet" on the same page), as factors in `maps/<name>/day_levels.json`:

```
python -m lampion.day_levels monitor.pdf --map eger
```

## Signal plans

Calculates a general signal plan for the morning, midday and afternoon at every junction, and judges them in SUMO on traffic they have not seen (needs the traffic estimate for `morning`, `midday` and `afternoon` first; takes a few minutes):

```
python -m lampion.optimize eger
```

Results go to `outputs/<name>/signals/`: `plans.json` (timings and reasons) and `plans.add.xml` (for SUMO). They are compared with ordinary plans: every junction timed well for its own traffic at that time of day, but not coordinated. The real timings are not known. How it works: `docs/optimizer-design.md`.

To watch the simulation, open `watch_<hour>_ordinary.sumocfg` (every junction timed well, but on its own) or `watch_<hour>_new.sumocfg` from that folder in `sumo-gui`. Car colours: white average, blue calm, red hurried, yellow distracted driver, brown van, green bus, purple truck. The mix of drivers is an assumption (`DRIVERS` in `lampion/simulate.py`); the number of buses and trucks comes from the official counts.

## Rebuilding

Where a junction is overloaded even with the new plan, tries other lane arrows, a new lane or a roundabout, if the map shows room for it, and drives the traffic through each of them in SUMO (after `optimize`; takes a few minutes):

```
python -m lampion.rebuild eger
```

The result is `outputs/<name>/signals/rebuild.json`. Property lines, trees, pipes and costs are not known, so an engineer has to check every idea.

## Reality check

Compare the simulated travel times with TomTom's typical Tuesday. One request holds a whole tour of the town, so Eger needs 9 requests in total, and answers are kept in `data/traffic/travel_times/`, so nothing is asked twice. The key must be allowed to use TomTom's Routing API.

```
python -m lampion.travel_times eger
python -m lampion.travel_times eger --send 9
```

The first command only shows the plan and sends nothing.

## Layout

| Folder | Contents |
|---|---|
| `lampion/` | Application code |
| `maps/` | SUMO networks (Eger variants; old ones in `maps/_obsolete/`) |
| `flow_generator/` | Traffic flow tables (CSV) |
| `tools/` | Helper scripts, e.g. `export_ui_model.py` |
| `ui-prototype/` | Clickable UI prototype (static HTML) |
| `PRODUCT.md` | Product goals, users, principles |
