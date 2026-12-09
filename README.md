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

Every case meets at least one of four bounds, and each bound has a
fast exact method:

- **Everything fits** — if the usable items' total weight is within
  capacity, the answer is their total value.
- **At most 30 usable items** — meet in the middle: enumerate both
  halves' subsets (heaviest items first, so over-capacity subsets are
  pruned early), Pareto-prune one half, and binary-search the best
  partner for each subset of the other.
- **Small capacity** (`n * W <= 2,000,000`) — DP over capacities,
  written as slice comprehensions so each item is one tight pass.
  When there are far more items than capacity, items are grouped by
  weight first and only the best `W // w` values per weight survive,
  which turns a 20,000-item, capacity-60 case into a few hundred DP
  rows.
- **Small total value** (`n * total_value <= 2,000,000`) — DP over
  values, tracking the minimum weight for each achievable value.
- Anything else falls back to an exact Pareto-frontier DP.

Unusable items (heavier than the capacity, or value 0) are dropped
before choosing, and the input is parsed in one `map(int, split())`
pass. Standard library only, no network, deterministic.

## Files

- `main.py` — the whole solver.
- `.makefun/owner.json` — the payout wallet that owns this entry.
