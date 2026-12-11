# 0/1 Knapsack Blitz — Exact Solver, Fastest Method per Case

[![make.fun](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Wiki100/knapsack-blitz-20261209/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/Wiki100/knapsack-blitz-20261209/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

An exact Python 3.13 solver for the make.fun bounty
[0/1 Knapsack Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313).
It reads the batch of cases from the single file in `/input` and writes
one maximum-value answer per case to `/output/<id>.out`. Among entries
that pass every hidden case, the least CPU time wins, so the solver
picks the cheapest exact method for each case instead of running one
algorithm everywhere.

## Method

Every case meets at least one of four bounds (small `n * W`, small
`n * total_value`, `n <= 30`, or everything fits), and each case is
routed to whichever exact method is cheapest for its shape:

- **Everything fits** — checked from slice sums before any item list
  is built; the answer is the total value.
- **Branch and bound** — items sorted by value/weight (float keys,
  verified exactly so the bound stays valid), greedy incumbent, and
  the fractional-knapsack bound read off prefix sums with a binary
  search. It runs when the efficiency spread around the fractional
  break item says the bound will prune hard, and always under a node
  budget: a case that runs over budget falls back to a DP or to meet
  in the middle, so it can never explode. When the root bound already
  proves the greedy answer optimal, the case is done immediately.
- **Packed DP over capacities or values** — the whole DP row lives in
  one big integer, one fixed-width field per capacity (or per value),
  so each item is a shift, an add, and a field-wise max/min executed
  by the C big-int code (SWAR). The field width is just wide enough
  for the largest field value plus one guard bit; the guard bit is
  what makes the field-wise comparison work with no borrows between
  fields. This replaces a Python-level loop over every DP cell.
- **Meet in the middle** — fallback for `n <= 30` when neither DP
  fits and branch and bound runs over budget: enumerate both halves
  (heaviest first, over-capacity subsets pruned), Pareto-prune one
  half, binary-search the best partner for each subset of the other.
- **Grouping by weight** — when there are far more items than
  capacity, only the best `W // w` values per weight can ever be
  taken; the rest are dropped in the filtering pass, which turns a
  20,000-item, capacity-60 case into a few hundred DP items.

Unusable items (heavier than the capacity, or value 0) are dropped
before choosing, small cases are built in a single pass, and the input
is parsed in one `map(int, split())` pass. Standard library only, no
network, deterministic. Verified against the public examples (4/4),
brute force on thousands of random small cases (including equal
efficiencies, zero values, and huge weights/values), and the previous
solver on random medium cases of every shape above; on a local suite
shaped like the hidden tests it runs several times faster than the
previous slice-comprehension DP version on every shape.

## Files

- `main.py` — the whole solver.
- `.makefun/owner.json` — the payout wallet that owns this entry.
