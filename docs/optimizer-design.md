# Signal optimizer: short design

**Goal:** one good general signal plan per junction that works on quiet, normal and busy days. Not the perfect plan for one day: the traffic input is an estimate (typically 25% off), so a plan tuned to it exactly would be overfitted.

**Approach (chosen 2026-12-22):** our own calculation, with SUMO only as the judge.

1. Turning traffic of every signalised junction from the routes of `lampion.demand`.
2. Green times and cycle from the average delay formula, over many traffic scenarios at once. Limits: cycle 60-120 s, minimum green, time to walk across, yellow and all-red.
   The shortest cycle within 10% of the least waiting is used, because long cycles make people on foot wait.
3. Green wave: a common cycle and start times for junctions that follow each other.
4. Judge: SUMO simulates old and new plans on scenarios the calculation has never seen. A plan that does not hold up is not proposed.
5. Every change is explained by the traffic that caused it.

**Considered and not chosen:** letting a search try timings in SUMO (slow, and it would fit the errors of the traffic estimate); starting with the user interface (nothing real to show yet).

**Known limits:** the present plans are SUMO's guesses, except where real timings are known, so "better than today" cannot be claimed yet. Pedestrian crossings are not on the map; crossing times are calculated from the number of lanes, and every road is fully stopped once per cycle so that people can walk across. Which movements get green together is otherwise taken from SUMO, not from the real junction.

**Learned while building:** turning lanes in the centre hold only one to three cars, so cars waiting to turn block the lanes behind; the calculation has to look at the lanes further back (`SHORT_LANE`). At very short roads the map itself slows the simulated traffic, so absolute seconds in the peaks are too high; only compare plans with each other. SUMO's import often lets only one lane continue where a road widens, which jams the whole road behind it (`continue_all_lanes`); on Vörösmarty utca two of four lanes only allowed a U-turn. What still jams is a few short streets in the centre that get more cars than their signal can pass, mostly Kracker János utca, Sas utca and Törvényház utca: the route choice adds waiting in proportion to street length, so a 30 m street before a signal looks almost free. `lampion.travel_times` has to show which correction is closer to reality.

**Tried and rejected:** making drivers avoid full signalised streets in the traffic estimate. On 20 towns it did not predict the official counts any better.
