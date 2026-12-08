# Model formulation (Steps 4 and 5)
Illustrative model built from public information and synthetic data. Not company internal data.

**Sets.** Plants P (4), DCs K (5), zones Z (8), months T (12, FY26), modes {road, rail}. A path is a plant to zone direct road lane, or plant to DC (road) to zone (road or rail).

**Parameters.** D(z,t) zone demand; Cap(p), Min(p) plant capacity and minimum dispatch; Fleet(p) road dispatch limit; Thr(k) DC throughput; c(p) production cost; f(a,t) freight on an arc in month t (fuel-adjusted);
h(k) handling; H = crude value x holding rate; days(path) transit days incl. 1 day dwell; F(k) annual fixed cost incl. capex annuity and safety-stock holding; W(z) service window in days.
Path cost g(path,t) = c(p) + freight arcs + handling + in-transit holding (H/365 x days) + cycle-stock holding at a DC (H/12 / (2 x 4)).

**Transportation LP (direct lanes only).** Minimise sum over t and direct paths of g x x(path,t) subject to: sum of paths into z = D(z,t); Min(p) <= sum out of p <= Cap(p); road dispatch from p <= Fleet(p);
flow into ARL from P1 and P2 >= 0.70 D(Z1,t); no path from P3 or P4 to ARL; paths only if days <= W(z); x >= 0.

**Location-allocation MILP.** Add binary open(k) and paths through DCs; minimise sum g x + 12 x sum F(k) open(k) subject to the LP constraints and sum of flows through k in month t <= Thr(k) open(k).
Path flows enforce flow balance at every DC by construction (inflow on the plant-to-DC leg equals outflow on the DC-to-zone leg); validate_m3.py re-checks this from the reported flows.
If demand cannot be met, the run is reported INFEASIBLE and is repeated with a shortfall variable u(z,t) at Rs 5,000 per bbl; the unmet quantity is reported separately.

**Solved with** PuLP 2.9 and CBC (Python). Seed 42 is set but the models are deterministic.

# Excel Solver guidance
1. Single-month transportation LP: lay out a 4 x 8 grid of flows (plants by zones) with the unit cost grid beside it (production + freight + holding from `lanes_and_distances.csv`, `freight_rates.csv`).
2. Objective cell = SUMPRODUCT(cost grid, flow grid), minimise. Changing cells = the flow grid.
3. Constraints: column sums = zone demand; row sums <= capacity and >= minimum; ARL cell sum P1 + P2 >= 0.70 x ARL demand; ARL cells for P3 and P4 = 0; flows >= 0.
4. Solver: Simplex LP, "Make unconstrained variables non-negative" ticked. Compare with `opt_lp_flows.csv` for the same month.
5. The full annual MILP with path variables is too large for the free Solver variable limit: solve it in Python, use Excel for one month and for the tiny instance in `opt_hand_validation.csv` (add a binary cell with the "bin" constraint).
