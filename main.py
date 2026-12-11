"""Exact 0/1 knapsack solver, fastest exact method per case.

Reads the single batch file in /input, writes one answer per case to
/output/<id>.out.  Every case in this bounty meets one of four bounds
(n*W <= 2e6, n*total_value <= 2e6, n <= 30, or everything fits), and
the solver picks per case whichever exact method is cheapest:

- everything fits -> sum of values (checked from slice sums, before
  building any item list);
- branch and bound over items sorted by value/weight, with the
  fractional-knapsack bound from prefix sums, when the efficiency
  spread around the fractional break item says the bound will prune
  hard -- with a node budget, so a hard case falls back instead of
  exploding;
- a packed DP over capacities or over values: the whole DP row lives
  in one big integer, one fixed-width field per capacity (or value),
  so each item is a shift, an add and a field-wise max/min done by
  the big-int code in C (SWAR).  Field width is just wide enough for
  the largest field value plus one guard bit, which is what makes
  the field-wise compare work without borrows between fields;
- meet in the middle as the fallback for n <= 30 when neither DP
  fits and branch and bound runs over budget;
- grouping by weight (keeping only the best W//w values per weight)
  before the capacity DP when there are far more items than capacity.

Standard library only, no network, deterministic.
"""

import os
from bisect import bisect_right
from itertools import accumulate

_patterns = {}


def _row_patterns(size, width):
    """(ones, full, guard) for a packed row of size+1 fields.

    ones has a 1 at the base of every field, full is all field bits
    set, guard has the top bit of every field set.
    """
    key = (size, width)
    pat = _patterns.get(key)
    if pat is None:
        full = (1 << (width * (size + 1))) - 1
        ones = full // ((1 << width) - 1)
        pat = (ones, full, ones << (width - 1))
        _patterns[key] = pat
    return pat


def _packed_capacity(items, cap, total_value):
    # Field values are DP entries and candidates dp[c-w]+v, all at
    # most total_value < 2**(width-1), so no field ever carries into
    # its neighbour and the guard bit compares fields cleanly:
    # P + guard - C has the guard bit set exactly where P >= C.
    width = total_value.bit_length() + 1
    ones, full, guard = _row_patterns(cap, width)
    mask = (1 << width) - 1
    shift = width - 1
    row = 0
    for w, v in items:
        cand = ((row + v * ones) << (w * width)) & full
        keep = (((row + guard - cand) >> shift) & ones) * mask
        row = cand ^ ((row ^ cand) & keep)
    return (row >> (cap * width)) & mask


def _packed_value(items, cap, total_value):
    # Row field x is the least weight achieving value x, capped at
    # cap+1 (unreachable / too heavy).  Candidates are at most
    # cap+1+max_weight < 2**(width-1); same guard-bit compare, here
    # keeping the smaller field.
    inf = cap + 1
    width = (inf + max(w for w, v in items)).bit_length() + 1
    ones, full, guard = _row_patterns(total_value, width)
    mask = (1 << width) - 1
    shift = width - 1
    row = inf * ones - inf
    # Shifting the candidate up by v fields leaves the low v fields
    # zero, and a min would wrongly keep those zeros; fill them with
    # inf instead (cached per distinct v, of which there are few
    # when a value DP is the cheap method).
    low_fill = {}
    for w, v in items:
        fill = low_fill.get(v)
        if fill is None:
            fill = inf * (ones & ((1 << (v * width)) - 1))
            low_fill[v] = fill
        cand = (((row + w * ones) << (v * width)) | fill) & full
        keep = (((cand + guard - row) >> shift) & ones) * mask
        row = cand ^ ((row ^ cand) & keep)
    data = row.to_bytes((width * (total_value + 1) + 7) // 8, "little")
    ans = total_value
    while ans > 0:
        bit = ans * width
        byte = bit >> 3
        field = int.from_bytes(data[byte:byte + 9], "little") >> (bit & 7)
        if field & mask <= cap:
            break
        ans -= 1
    return ans


def _group_by_weight(items, cap):
    """Drop items that can never be taken: per weight w only the
    best cap//w values can appear in any feasible set."""
    buckets = [[] for _ in range(cap + 1)]
    for w, v in items:
        buckets[w].append(v)
    selected = []
    for w in range(1, cap + 1):
        values = buckets[w]
        if values:
            values.sort(reverse=True)
            selected += [(w, v) for v in values[:cap // w]]
    return selected


def _meet_in_the_middle(items, cap):
    items = sorted(items, reverse=True)
    half = len(items) // 2

    def enumerate_subsets(part):
        pairs = [(0, 0)]
        for w, v in part:
            pairs += [(s, y + v) for x, y in pairs if (s := x + w) <= cap]
        return pairs

    left = enumerate_subsets(items[:half])
    right = enumerate_subsets(items[half:])
    right.sort()
    weights = []
    values = []
    best = -1
    for x, y in right:
        if y > best:
            weights.append(x)
            values.append(y)
            best = y
    ans = 0
    for x, y in left:
        i = bisect_right(weights, cap - x) - 1
        if i >= 0:
            s = y + values[i]
            if s > ans:
                ans = s
    return ans


def _branch_and_bound(weights, values, pref_w, pref_v, cap, best, budget):
    """DFS in efficiency order; fractional bound via prefix sums.

    Returns the optimum, or None if the node budget runs out (the
    caller then falls back to an exact DP / meet in the middle).
    The bound is a float but the true fractional bound is computed
    to well under 0.01 absolute (all quantities < 2**45), and a
    branch is pruned only when bound < best + 0.95, i.e. the true
    bound is < best + 1, so no integer answer beating best is lost.
    """
    n = len(weights)
    stack = [(0, cap, 0)]
    nodes = 0
    while stack:
        i, room, val = stack.pop()
        nodes += 1
        if nodes > budget:
            return None
        if val > best:
            best = val
        if i >= n:
            continue
        j = bisect_right(pref_w, pref_w[i] + room, i, n + 1) - 1
        bound = val + pref_v[j] - pref_v[i]
        if j < n:
            bound += (room - pref_w[j] + pref_w[i]) * values[j] / weights[j]
            if bound < best + 0.95:
                continue
        else:
            # Everything left fits.
            if bound > best:
                best = bound
            continue
        w = weights[i]
        stack.append((i + 1, room, val))
        if w <= room:
            stack.append((i + 1, room - w, val + values[i]))
    return best


def _solve_usable(items, cap, total_value):
    n = len(items)
    # Packed-DP cost is roughly items * row_bits; estimate both rows.
    cap_cost = n * cap * (total_value.bit_length() + 1)
    val_cost = n * total_value * (cap.bit_length() + 2)
    packed_cost = cap_cost if cap_cost <= val_cost else val_cost
    packed_feasible = packed_cost <= 150_000_000

    if cap <= 300 and n > 10 * cap:
        items = _group_by_weight(items, cap)
        return _packed_capacity(items, cap, sum(v for w, v in items))
    if cap <= 100 and n <= 32:
        return _packed_capacity(items, cap, total_value)

    # Efficiency order for branch and bound.  Float keys can swap
    # near-equal efficiencies, which would invalidate the fractional
    # bound, so verify the order exactly and re-sort exactly if the
    # float order is wrong anywhere.
    ordered = sorted(items, key=lambda x: x[1] / x[0], reverse=True)
    weights = [w for w, v in ordered]
    values = [v for w, v in ordered]
    for i in range(n - 1):
        if values[i] * weights[i + 1] < values[i + 1] * weights[i]:
            from functools import cmp_to_key
            ordered.sort(key=cmp_to_key(
                lambda a, b: (b[1] * a[0] > a[1] * b[0])
                - (b[1] * a[0] < a[1] * b[0])))
            weights = [w for w, v in ordered]
            values = [v for w, v in ordered]
            break
    pref_w = [0] + list(accumulate(weights))
    pref_v = [0] + list(accumulate(values))

    # Greedy incumbent and the fractional bound at the root.
    room = cap
    best = 0
    for w, v in ordered:
        if w <= room:
            room -= w
            best += v
    brk = bisect_right(pref_w, cap) - 1
    if brk < n:
        bound = pref_v[brk] + (cap - pref_w[brk]) * values[brk] / weights[brk]
        if bound < best + 0.95:
            return best
    # Efficiency spread around the break item predicts pruning: a
    # wide spread means the bound bites; a narrow one (values nearly
    # proportional to weights) means branch and bound explodes and
    # the packed DP is the right tool.  When no DP fits (the
    # meet-in-the-middle bound), branch and bound gets a big budget
    # with meet in the middle behind it.
    lo = brk - 10 if brk > 10 else 0
    hi = brk + 10 if brk + 10 < n else n - 1
    spread = (values[lo] * weights[hi]) / (values[hi] * weights[lo])
    if spread >= 2.0 or not packed_feasible:
        if packed_feasible:
            # Budget ~0.7x the packed DP's estimated time in nodes
            # (a node is about a microsecond; packed_cost units run
            # about 0.45 ns each), so a failed attempt costs less
            # than the fallback it delays.
            budget = int(packed_cost * 0.0000003)
            if budget < 3000:
                budget = 3000
        else:
            budget = 150000
        result = _branch_and_bound(weights, values, pref_w, pref_v,
                                   cap, best, budget)
        if result is not None:
            return result
        if not packed_feasible and n <= 32:
            return _meet_in_the_middle(items, cap)

    if cap_cost <= val_cost:
        if n > 4 * cap:
            items = _group_by_weight(items, cap)
            total_value = sum(v for w, v in items)
        return _packed_capacity(items, cap, total_value)
    return _packed_value(items, cap, total_value)


def solve_case(nums, pos, n, cap):
    if n == 0 or cap == 0:
        return 0
    if n <= 32:
        # Small case: one pass building usable items and totals
        # beats slice sums plus a filter pass.
        items = []
        total_w = 0
        total_v = 0
        for i in range(pos, pos + 2 * n, 2):
            w = nums[i]
            v = nums[i + 1]
            if w <= cap and v:
                items.append((w, v))
                total_w += w
                total_v += v
        if total_w <= cap:
            return total_v
        return _solve_usable(items, cap, total_v)
    weights = nums[pos:pos + 2 * n:2]
    values = nums[pos + 1:pos + 2 * n:2]
    if cap <= 300 and n > 10 * cap:
        # Far more items than capacity: group by weight in the same
        # pass that filters, then packed DP over the survivors.
        buckets = [[] for _ in range(cap + 1)]
        for w, v in zip(weights, values):
            if v and w <= cap:
                buckets[w].append(v)
        selected = []
        for w in range(1, cap + 1):
            bucket = buckets[w]
            if bucket:
                bucket.sort(reverse=True)
                selected += [(w, v) for v in bucket[:cap // w]]
        return _packed_capacity(selected, cap,
                                 sum(v for w, v in selected))
    if sum(weights) <= cap:
        return sum(values)
    items = [(w, v) for w, v in zip(weights, values) if w <= cap and v]
    if not items:
        return 0
    total_w = sum(w for w, v in items)
    total_v = sum(v for w, v in items)
    if total_w <= cap:
        return total_v
    return _solve_usable(items, cap, total_v)


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as fh:
        nums = list(map(int, fh.read().split()))
    out = []
    pos = 1
    for _ in range(nums[0]):
        n, cap = nums[pos], nums[pos + 1]
        pos += 2
        out.append(str(solve_case(nums, pos, n, cap)))
        pos += 2 * n
    with open("/output/" + name[:-3] + ".out", "w") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
