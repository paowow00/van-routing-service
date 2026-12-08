# Results so far

Stops are random. In the first two tests they sit at intersections; in the
third they are real building locations snapped to the nearest road.
The U-turn penalty is a tunable assumption (500 m by default, doubled on busy roads).

## 1. Four-way comparison (intersection stops, 30 trips, 8 stops each)

| Version | Avg distance | U-turns | Trips with a U-turn that could be avoided |
|---|---|---|---|
| 1. Baseline, random order | 15,821 m | 3.20 | 30 of 30 |
| 2. Baseline, distance-ordered | 8,488 m | 1.87 | 24 of 30 |
| 3. Van-aware, random order | 16,005 m | 0.53 | 1 of 30 |
| 4. Van-aware, van-ordered | 8,596 m | 0.50 | 0 of 30 |

## 2. Penalty sensitivity (intersection stops, 45 trips, 8 stops each)

| Penalty | Avg distance | Avoidable U-turns |
|---|---|---|
| Baseline | 15,041 m | 3.33 |
| 100 | 15,085 m | 0.27 |
| 250 | 15,129 m | 0.07 |
| 500 | 15,146 m | 0.02 |
| 1,000 | 15,146 m | 0.02 |

## 3. 75 building stops per trip (20 trips)

Every trip starts and ends at one depot.

| Planner | Avg distance | U-turns per trip |
|---|---|---|
| A. Normal (shortest-distance order, plain shortest paths) | 21,579 m | 24.40 |
| C. Van-aware (van-aware order and routing) | 25,654 m | 1.65 |

Change: +18.9% distance, -93% U-turns.

## 4. Penalty sensitivity with 75 building stops (10 trips)

The same 10 trips were planned once with the normal planner and once per penalty
with the van-aware planner. Penalty is the base U-turn cost in metres; U-turns on
busy roads cost double.

| Planner | Avg distance | Extra distance | U-turns per trip | U-turns removed |
|---|---|---|---|---|
| Normal | 21,450 m | | 24.90 | |
| Van-aware, penalty 50 | 21,466 m | 0.1% | 21.60 | 13% |
| Van-aware, penalty 100 | 21,828 m | 1.8% | 17.90 | 28% |
| Van-aware, penalty 250 | 23,862 m | 11.2% | 6.80 | 73% |
| Van-aware, penalty 500 | 25,441 m | 18.6% | 1.80 | 93% |
| Van-aware, penalty 1000 | 25,609 m | 19.4% | 1.70 | 93% |

Results level off at 500: doubling the penalty to 1,000 removes no more U-turns,
so 500 is the default. About 1.7 U-turns per trip remain at any penalty
(probably unavoidable reversals such as dead ends, not yet verified).

## Limitations
- One seed and one neighbourhood.
- The normal planner is a simple baseline I built, not a commercial product.
- U-turn penalties are guessed values, not measured driver preferences.
- In test 3 the "avoidable U-turn" count is unreliable (dead-end streets are not
  fully detected), so only total U-turns are reported.