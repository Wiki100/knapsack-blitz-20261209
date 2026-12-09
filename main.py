"""Exact 0/1 knapsack solver: fastest method per case.

Reads the single batch file in /input, writes one answer per case to
/output/<id>.out.  Every case in this bounty meets one of four bounds
(n*W <= 2e6, n*total_value <= 2e6, n <= 30, or everything fits), so
picking the cheapest exact method per case answers all of them:

- everything fits        -> sum of values
- n <= 30                -> meet in the middle
- small capacity         -> DP over capacities
- small total value      -> DP over values
- otherwise              -> Pareto-frontier DP (exact fallback)
"""

import os
from bisect import bisect_right


def meet_in_the_middle(items, cap):
    items = sorted(items, reverse=True)
    half = len(items) // 2

    def enumerate_subsets(part):
        pairs = [(0, 0)]
        for w, v in part:
            pairs += [(x + w, y + v) for x, y in pairs if x + w <= cap]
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


def dp_capacity(items, cap, total_value):
    if len(items) > 4 * cap:
        # Many items, tiny capacity: for each weight only the best
        # cap // w values can ever be taken, drop the rest.
        by_weight = {}
        for w, v in items:
            by_weight.setdefault(w, []).append(v)
        items = []
        for w, values in by_weight.items():
            values.sort(reverse=True)
            items += [(w, v) for v in values[: cap // w]]
    dp = [0] * (cap + 1)
    for w, v in items:
        dp[w:] = [a if a >= b + v else b + v for a, b in zip(dp[w:], dp)]
        if dp[cap] == total_value:
            break
    return dp[cap]


def dp_value(items, cap, total_value):
    inf = 1 << 62
    dp = [inf] * (total_value + 1)
    dp[0] = 0
    for w, v in items:
        dp[v:] = [a if a <= b + w else b + w for a, b in zip(dp[v:], dp)]
    ans = total_value
    while dp[ans] > cap:
        ans -= 1
    return ans


def frontier(items, cap):
    states = [(0, 0)]
    for w, v in items:
        cand = [(x + w, y + v) for x, y in states if x + w <= cap]
        merged = []
        i = j = 0
        best = -1
        while i < len(states) or j < len(cand):
            if j >= len(cand) or (i < len(states) and states[i][0] < cand[j][0]):
                x, y = states[i]
                i += 1
            elif i >= len(states) or cand[j][0] < states[i][0]:
                x, y = cand[j]
                j += 1
            else:
                x = states[i][0]
                y = states[i][1] if states[i][1] >= cand[j][1] else cand[j][1]
                i += 1
                j += 1
            if y > best:
                merged.append((x, y))
                best = y
        states = merged
    return states[-1][1]


def solve(items, cap):
    usable = [(w, v) for w, v in items if w <= cap and v > 0]
    if not usable:
        return 0
    total_w = sum(w for w, v in usable)
    total_v = sum(v for w, v in usable)
    if total_w <= cap:
        return total_v
    n = len(usable)
    if n <= 30:
        return meet_in_the_middle(usable, cap)
    if cap <= total_v and n * cap <= 2_000_000:
        return dp_capacity(usable, cap, total_v)
    if n * total_v <= 2_000_000:
        return dp_value(usable, cap, total_v)
    return frontier(usable, cap)


def main():
    name = os.listdir("/input")[0]
    with open("/input/" + name, "rb") as fh:
        nums = list(map(int, fh.read().split()))
    out = []
    pos = 1
    for _ in range(nums[0]):
        n, cap = nums[pos], nums[pos + 1]
        pos += 2
        seg = nums[pos : pos + 2 * n]
        items = list(zip(seg[::2], seg[1::2]))
        pos += 2 * n
        out.append(str(solve(items, cap)))
    with open("/output/" + name[:-3] + ".out", "w") as fh:
        fh.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
