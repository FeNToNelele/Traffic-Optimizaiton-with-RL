# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

delegated: browser app. Python backend drives Eclipse SUMO (via TraCI/libsumo) and serves the network and results; the browser draws the map and the controls. The first UI prototype (`ui-prototype/`) is static HTML/CSS/JS so it can be reviewed before a frontend framework is chosen.

## Users

- **Primary (now):** the developer, a solo engineer building and testing the tool. Imports a city area, edits the traffic of single intersections, changes signal timings and checks the consequences in simulation.
- **Secondary (later):** traffic engineers who receive a generated proposal (signal timing plan + expected effect + data quality) and judge whether it is sound.
- **Secondary (later):** decision makers / buyers in a sales conversation who must be convinced that the tool is real and trustworthy.

## Product Purpose

Project Lampion helps change traffic-light timings in a real city. It imports a map from OpenStreetMap, builds a SUMO simulation, lets the user edit traffic at an intersection ("what if 200 more cars come from the north?"), optimizes signal timings with established methods (Webster formula, simulation-based search, green-wave coordination) and shows the effect before/after. Success: a timing proposal an engineer would accept and that could be programmed into a real controller (fixed cycles per time of day, safe intergreen and pedestrian times).

## Positioning

Not a reinforcement-learning black box. Every proposal is explainable (why each phase got longer or shorter), respects the safety constraints real controllers need, and states openly how much of the traffic input is measured and how much is estimated.

## Operating Context

- Runs on the developer's Windows machine with SUMO installed (`SUMO_HOME`).
- Inputs: OpenStreetMap extracts; free traffic sources (Magyar Közút cross-section counts on national roads, own video counts, public-data requests to the city, speed data from TomTom/HERE for calibration); estimates where nothing is measured.
- Outputs: SUMO files, timing plan tables, a report for engineers / buyers.

## Capabilities and Constraints

- Map import from OSM (netconvert), traffic demand from counts (SUMO routeSampler), estimates as fallback.
- Per-intersection editing of traffic volumes and turning shares; per-intersection signal plan editing.
- Optimization methods: Webster, simulation search, green wave. No reinforcement learning.
- Constraints on plans: min green, yellow / intergreen, pedestrian crossing time, cycle 60–120 s.
- UI language: Hungarian first, switchable to English at runtime.
- Terminology: csomópont (intersection), jelzőterv (signal plan), fázis (phase), ciklusidő (cycle time), zöldidő, közbenső idő, forgalomnagyság (jármű/óra), kanyarodási arány.
- Undecided: frontend framework; report export format (PDF / web link).

## Brand Commitments

- Name: **Project Lampion**.

## Evidence on Hand

- Eger city-centre SUMO networks in `maps/` (hand-edited from OSM), 4 signalised intersections (J3, J5, J8, J9).
- Real current signal timings for those intersections: `maps/eger_netedit_realistic/realistic_timing.tll.xml` (e.g. J3: 25-12-3-22-3-18-3 s, 86 s cycle).
- Route/volume CSVs in `flow_generator/` (origin unknown, treat as estimates).
- **Absent:** measured traffic counts for Eger intersections, validated simulation results, customers, testimonials. Never invent these; any figure shown in the prototype is a labelled sample.

## Product Principles

1. Trust is the product: always show where a number comes from (measured, estimated, simulated) and how sure it is.
2. Explain every change in plain words; an engineer must be able to check it by hand.
3. Proposals must be deployable: real cycle-based plans within safety limits.
4. The what-if loop must be fast: edit an intersection, see the consequence.

## Accessibility & Inclusion

WCAG 2.2 AA contrast and keyboard use; colour never the only carrier of meaning (congestion uses lightness and labels, not red/green alone).
