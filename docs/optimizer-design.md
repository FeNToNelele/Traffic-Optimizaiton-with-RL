# Signal optimizer: short design

**Goal:** one good general signal plan per junction that works on quiet, normal and busy days. Not the perfect plan for one day: the traffic input is an estimate (typically 25% off), so a plan tuned to it exactly would be overfitted.

**Approach (chosen 2026-12-22):** our own calculation, with SUMO only as the judge.

1. Turning traffic of every signalised junction from the routes of `lampion.demand`.
2. Which directions get green together (`stages.py`, since 2026-12-24). All safe combinations are tried by calculation, and SUMO's guess is replaced only if the new stages save at least 10% of the waiting.
   Safe means: crossing directions are green together only where SUMO's own stages allow it, all cars of a lane get green at the same time, and every road is stopped once per cycle.
   Quiet left turns may lose their own green arrow and give way to oncoming traffic instead (`lost_arrows` in plans.json). Busy ones keep it: above 50,000 turning x oncoming cars per hour and oncoming lane (`ARROW`, a usual rule in the USA). A traffic engineer has to check every new stage.
   Test days, lost time against ordinary plans (morning/midday/afternoon): with this rule Gyöngyös +3/-17/-13%, Szolnok -14/-15/0%, Eger -6/+3/-14%; without any rule -18/-26/-35%, -19/-11/-2%, -6/+1/-14%; if every arrow stays -5/-12/-1%, -6/-3/-3%, -7/+8/-15%. The rule does not reduce the number of cars that get stuck in Szolnok.
3. Green times and cycle from the average delay formula, over many traffic scenarios at once. Limits: cycle 60-120 s, minimum green, time to walk across, yellow and all-red.
   The cycle with the least total waiting is used. (Until 2026-12-24 the shortest within 10% of it, for people on foot; but one overloaded junction makes that 10% so large that it hides jams at all the others.)
4. Green wave: a common cycle and start times for junctions that follow each other. A small junction may run at half that cycle.
   There is one plan each for the morning, midday and afternoon, like in real signals. One plan for the whole day was 9 to 13% worse in Gyöngyös: peaks need long cycles, quiet hours short ones.
5. Judge: SUMO simulates old and new plans on scenarios the calculation has never seen. A plan that does not hold up is not proposed.
   Every car of the measured hour counts, also those still queueing at the edge of the map. Until 2026-12-24 these were left out, which made a jammed plan look better than it was (Szolnok in the morning: 14% instead of 8% gained).
   The verdict is per time of day: better, worse, or the same (less than 2% apart, which is chance).
6. Every change is explained by the traffic that caused it.
7. Suggestions (`suggest.py`): the simulation measures the time lost at every junction with both plans; the difference ranks what is worth changing.
8. Rebuilding (`rebuild.py`, since 2026-12-24), where a junction is overloaded even with the new plan: more than 90% of a green is used (`FULL`).
   Ideas: other lane arrows (paint only), one more lane before the junction (and behind it, if needed), a roundabout with one or two lanes. The delay formula picks the best few of about a hundred lane layouts. Each is built into the road network, all lights get new plans for it, and SUMO drives the judge's traffic through.
   Suggested is only what saves at least 15% of the waiting there (`HELPS`) and makes the town faster over the whole day. If the jam only moves on at some hour, the app says so. The cheaper idea comes first if it saves at least 80% of what the best one does.
   Room (`space.py`) is measured on the map every 2 m: a 3.25 m lane must fit and 2 m of pavement stay on both sides, before houses, bridges, water, railways, walls and parallel roads. Roundabouts are 34 or 54 m across (usual: 27-55 m with one lane, from 46 m with two, FHWA).
   Two warnings: "road" if the estimate has more cars than the road leading there can carry even without a signal, "estimate" if the overload is gone with 25% fewer cars.
   Not known: property lines, trees, pipes, costs, people on foot and bicycles. An engineer has to check every idea.

**Considered and not chosen:** letting a search try timings in SUMO (slow, and it would fit the errors of the traffic estimate); starting with the user interface (nothing real to show yet).

**The opponent:** ordinary plans, where every junction is timed well for its own traffic at that time of day, but nobody is coordinated, with the stages that SUMO guesses. Until 2026-12-24 it was SUMO's default plans, but these jam streets that flow in reality (13-17 km/h in the peaks, TomTom says 33), so beating them proved little.

**Known limits:** the real timings are not known, so "better than today" cannot be claimed yet. Pedestrian crossings are not on the map; crossing times are calculated from the number of lanes, and every road is fully stopped once per cycle so that people can walk across. Today's real stages are not known either: where they are already good, new stages gain less than the simulation says.

**Learned while building:** turning lanes in the centre hold only one to three cars, so cars waiting to turn block the lanes behind; the calculation has to look at the lanes further back (`SHORT_LANE`). If the cars in such a lane get green at different times, only a few pass per green, however long it is (`most` in `Junction.load`); until 2026-12-24 such a lane was forgotten, and 921 cars an hour in Szolnok got only the shortest green. At very short roads the map itself slows the simulated traffic, so absolute seconds in the peaks are too high; only compare plans with each other. SUMO's import often lets only one lane continue where a road widens, which jams the whole road behind it (`continue_all_lanes`). It also builds some big junctions as several small ones with 5 to 8 greens in turn (10 of 497 signals in 20 towns); one of these at a bridge jammed half of Szolnok, so they are joined (`join_split_junctions`), keeping only the turns that people could really drive before. On Vörösmarty utca two of four lanes only allowed a U-turn. What still jams is a few short streets in the centre that get more cars than their signal can pass, mostly Kracker János utca, Sas utca and Törvényház utca: the route choice adds waiting in proportion to street length, so a 30 m street before a signal looks almost free.

**Checked against TomTom (2026-12-24, typical Tuesday, 9 requests):** with normal-day traffic and our plans, the simulated main roads are about as fast as the real ones in the peaks, and 17% too fast at midday; a single stretch of about 400 m is typically 15% off. Two streets stay far too slow. Szvorényi utca (5 instead of 28 km/h): on a street with one lane, SUMO's left-turning drivers wait at the stop line and block everybody behind them, so only 1 to 4 cars pass per green, about half of what the calculation expects. Drivers who take smaller gaps the longer they wait (`IMPATIENCE`, an assumption) raise it to 15 km/h. Sas utca in the afternoon (14 instead of 28 km/h): the estimate sends about 700 cars an hour to one lane that can pass 475.

**Tried and rejected:** making drivers avoid full signalised streets in the traffic estimate. On 20 towns it did not predict the official counts any better, and in Eger the simulated speeds did not get closer to TomTom's either.
