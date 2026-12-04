#!/usr/bin/env python3
"""Solved trials (x of 200) vs total cost_usd per run, hidden (H0 + stop) vs shown (H7 clock), one model -> one SVG.

    python3 plot_solved_cost.py <out.svg> [qwen38|qwen36] [--score] [--zero]     (default qwen38)

--score puts the mean reward (harbor Mean: reward over all the run's trials, partial credit included) on the y axis
instead of solved trials; everything else is the same. --zero starts the y axis at 0 (top at least 0.6 / 120, as in
the means plots) instead of zooming to the points.

Uses every finished run of jobs/<model>/harness{0,7}-time<B>-attempt5/ (same discovery as plot_budget_curve.py).
Solved = trials with reward 1, counted over the run's trials. Total cost = harbor's `cost_usd` summed over the run's
trials (no cache discount). One point per run, each arm joined in budget order, labelled "budget · solved · cost"
(--score: "budget · mean reward · cost"); hover a point for all its numbers.
"""
import glob
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_attempts import COLOR, MODEL_NAME  # noqa: E402
from plot_budget_curve import runs  # noqa: E402

ARM_NAME = {"shown": "H7 · time-aware-v0.6.3-terminus-2", "hidden": "H0 · base-v0.6.3-terminus-2 (same stop)"}
WRITEUP = {"qwen38": "subset/results/qwen38-h0-vs-h7.md"}


def stats(run):
    n = solved = 0
    cost = rsum = 0.0
    for p in glob.glob(f"{run}/*__*/result.json"):
        r = json.load(open(p))
        rw = ((r.get("verifier_result") or {}).get("rewards") or {}).get("reward", 0) or 0
        n += 1; solved += rw >= 1; rsum += rw
        cost += (r.get("agent_result") or {}).get("cost_usd") or 0
    return dict(n=n, solved=solved, cost=cost, score=rsum / n)


def svg(mk, pts, score=False, zero=False):
    """Report layout: title, subtitle, arm key, axes, a "budget · solved · cost" label per point and a footnote."""
    W, Ht, ml, mr, mt, mb = 900, 560, 86, 36, 104, 76
    FS, LS, R = 16, 13, 7  # tick font size, point-label font size, mark radius
    top, foot = 22, 24  # room for the subtitle and the footnote; the plot area keeps its size
    Ht, mt, mb = Ht + top + foot, mt + top, mb + foot
    yv = lambda v: v["score"] if score else v["solved"]
    step, pad = (0.05, 0.04) if score else (10, 8)  # y grid step, and room above / below the points
    if zero:
        step = 0.1 if score else 20
    costs = [v["cost"] for v in pts.values()]; sol = [yv(v) for v in pts.values()]
    x0, x1 = math.log10(min(costs) / 1.25), math.log10(max(costs) * 1.25)
    klo, khi = math.floor((min(sol) - pad) / step), math.ceil((max(sol) + pad) / step)
    if zero:  # from 0; top at least 0.6 (score) or 120 (solved)
        klo, khi = 0, max(khi, 6)
    ylo, yhi = klo * step, khi * step
    X = lambda c: ml + (math.log10(c) - x0) / (x1 - x0) * (W - ml - mr)
    Y = lambda s: Ht - mb - (s - ylo) / (yhi - ylo) * (Ht - mt - mb)
    n = max(v["n"] for v in pts.values())
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Ht}" width="{W}" height="{Ht}" '
         'font-family="system-ui, -apple-system, \'Segoe UI\', sans-serif">', "<style>",
         ":root{--bg:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#6f6e69;--grid:#e1e0d9;--axis:#c3c2b7;--ring:rgba(11,11,11,.10)"
         f";--h0:{COLOR['H0'][0]};--h7:{COLOR['H7'][0]}}}",
         "@media (prefers-color-scheme: dark){:root{--bg:#1a1a19;--ink:#ffffff;--ink2:#c3c2b7;--muted:#a3a29b;--grid:#2c2c2a;--axis:#383835;"
         f"--ring:rgba(255,255,255,.10);--h0:{COLOR['H0'][1]};--h7:{COLOR['H7'][1]}}}}}",
         ".t1{fill:var(--ink)}.t2{fill:var(--ink2)}.tm{fill:var(--muted)}.hidden{stroke:var(--h0);fill:var(--h0)}"
         ".shown{stroke:var(--h7);fill:var(--h7)}.line{fill:none;stroke-width:2.5}.mark{stroke:var(--bg);stroke-width:2}", "</style>",
         f'<rect width="{W}" height="{Ht}" style="fill:var(--bg)"/>',
         f'<text x="28" y="38" class="t1" font-size="22" font-weight="600">{"Mean reward" if score else "Solved trials"} vs total cost — {MODEL_NAME[mk]}</text>',
         f'<text x="28" y="62" class="t2" font-size="13">one point per run of {n} trials ({n // 5} tasks × 5) · label = time budget · '
         f'{"mean reward" if score else "solved"} · cost (harbor <tspan font-family="ui-monospace, Consolas, monospace">cost_usd</tspan>'
         ' summed over the run, no cache discount)</text>']
    lx = 28
    for arm in ("shown", "hidden"):
        o.append(f'<line x1="{lx}" x2="{lx + 28}" y1="92" y2="92" class="line {arm}"/><circle cx="{lx + 14}" cy="92" r="{R - 1}" class="mark {arm}"/>'
                 f'<text x="{lx + 38}" y="97" class="t2" font-size="15">{ARM_NAME[arm]}</text>')
        lx += 38 + 7 * len(ARM_NAME[arm]) + 50
    for k in range(klo, khi + 1):
        s = k * step
        o.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Y(s):.1f}" y2="{Y(s):.1f}" style="stroke:var(--grid)"/>'
                 f'<text x="{ml - 10}" y="{Y(s) + 5:.1f}" class="tm" font-size="{FS}" text-anchor="end">{f"{s:.{1 if zero else 2}f}" if score else s}</text>')
    for c in (2, 3, 5, 7, 10, 15, 20, 30, 40, 50, 70, 100):
        if x0 <= math.log10(c) <= x1:
            o.append(f'<line x1="{X(c):.1f}" x2="{X(c):.1f}" y1="{mt}" y2="{Ht - mb}" style="stroke:var(--grid)"/>'
                     f'<text x="{X(c):.1f}" y="{Ht - mb + 24}" class="tm" font-size="{FS}" text-anchor="middle">${c}</text>')
    o.append(f'<line x1="{ml}" x2="{W - mr}" y1="{Ht - mb}" y2="{Ht - mb}" style="stroke:var(--axis)"/>'
             f'<text x="{(ml + W - mr) / 2}" y="{Ht - foot - 14}" class="tm" font-size="17" text-anchor="middle">Total cost_usd for the run (log scale)</text>')
    note = ("Mean reward = harbor Mean, partial credit included." if score else "Solved = reward 1.") + \
        " Up and to the left is better. Hover a point for its numbers." + (f" Write-up: {WRITEUP[mk]}." if mk in WRITEUP else "")
    o.append(f'<text x="28" y="{Ht - 12}" class="tm" font-size="12">{note}</text>')
    cy = (mt + Ht - mb) / 2
    o.append(f'<text x="24" y="{cy}" class="tm" font-size="17" text-anchor="middle" transform="rotate(-90 24 {cy})">'
             f'{"Mean reward" if score else f"Solved trials (of {n})"}</text>')
    marks = [(X(v["cost"]), Y(yv(v))) for v in pts.values()]
    segs = []  # the two lines' segments ((x, y), (x, y))
    dots = lambda ln, n=20: [(ln[0] + (ln[2] - ln[0]) * t / n, ln[1] + (ln[3] - ln[1]) * t / n) for t in range(n + 1)]
    hit = lambda bx, px, py, pad: bx[0] - pad < px < bx[2] + pad and bx[1] - pad < py < bx[3] + pad

    def spots(x, y, text, prefer_above):
        """Candidate spots for a point's label as (cost, dx, dy, box, leader). Rows move away from the point on its own side
        of the lines (shown above, hidden below): row 0 touches the point, each further row is one label height away and
        gets a leader line; each row is centred, shifted right and shifted left, and row 0 also tries either side of the
        point. The same rows on the other side cost more. Spots off the plot or on a point are left out."""
        w = LS * sum(.56 if ch.isdigit() or ch == "$" else .28 if ch in " ·." else .45 for ch in text) + 4  # text width
        up, down, side, step = -(R + 7), R + 6 + round(0.75 * LS), round(0.35 * LS), LS + 6  # baseline offsets
        own, other = (up, -step) if prefer_above else (down, step), (down, step) if prefer_above else (up, -step)
        out = []
        for extra, (base, sgn) in ((0, own), (15, other)):
            for k in range(6):
                row = [(0, 0), (w / 2 + 3, .5), (-w / 2 - 3, .5)]
                row += [(-R - 6 - w / 2, 1), (R + 6 + w / 2, 1)] if k == 0 and not extra else []
                for dx, c in row:
                    dy = side if c == 1 else base + k * sgn
                    bx = (x + dx - w / 2, y + dy - 0.75 * LS - 2, x + dx + w / 2, y + dy + 4)
                    if not (ml - 40 < bx[0] and bx[2] < W - 4 and mt - 8 < bx[1] and bx[3] < Ht - mb - 2) or \
                            any(hit(bx, mx, my, R) for mx, my in marks):  # off the plot area / key / x labels, or on a point
                        continue
                    leader = None
                    if k:  # from the mark's edge to the label box's nearest edge
                        ex, ey = min(max(x, bx[0]), bx[2]), min(max(y, bx[1] - 1), bx[3] + 1)
                        d = math.hypot(ex - x, ey - y)
                        leader = (x + (ex - x) * (R + 2) / d, y + (ey - y) * (R + 2) / d, ex, ey)
                        if any(math.hypot(px - mx, py - my) < R + 1 for px, py in dots(leader) for mx, my in marks):
                            continue  # the leader would run over another point
                    on = [(px, py) for (x1, y1), (x2, y2) in segs for px, py in dots((x1, y1, x2, y2), 40) if hit(bx, px, py, 2)]
                    crossed = 12 if any(hit(bx, px, py, -3) for px, py in on) else 3 if on else 0  # through the text / grazing it
                    out.append((extra + 3 * k + c + crossed, dx, dy, bx, leader))
        if not out:  # nowhere free: just above / below the point
            out.append((99, 0, own[0], (x - w / 2, y + own[0] - 0.75 * LS - 2, x + w / 2, y + own[0] + 4), None))
        return sorted(out, key=lambda s: s[0])

    def clash(a, b):  # cost of two labels' spots together: overlapping labels or a leader through a label rule a pair out
        (_, _, _, ba, la), (_, _, _, bb, lb) = a, b
        if not (ba[2] + 2 < bb[0] or bb[2] + 2 < ba[0] or ba[3] + 2 < bb[1] or bb[3] + 2 < ba[1]):
            return 1000
        if la and any(hit(bb, px, py, 2) for px, py in dots(la)) or lb and any(hit(ba, px, py, 2) for px, py in dots(lb)):
            return 1000
        if la and lb:  # leaders crossing each other
            ccw = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            p1, p2, q1, q2 = la[:2], la[2:], lb[:2], lb[2:]
            if ccw(p1, p2, q1) * ccw(p1, p2, q2) < 0 and ccw(q1, q2, p1) * ccw(q1, q2, p2) < 0:
                return 30
        return 0

    def layout(cands):
        """One spot per label, cheapest in total (spot costs plus clashes). A quick local search (each label in turn moves
        to its best spot given the others, several label orders) gives a first answer; an exact branch-and-bound search
        over the labels in x order then improves on it, capped at 300,000 steps."""
        n, memo = len(cands), {}
        pair = lambda i, a, j, b: memo[(i, a, j, b)] if (i, a, j, b) in memo else memo.setdefault((i, a, j, b), clash(cands[i][a], cands[j][b]))
        total = lambda p: sum(cands[i][p[i]][0] for i in range(n)) + sum(pair(i, p[i], j, p[j]) for i in range(n) for j in range(i + 1, n))
        best = None
        for order in [list(range(n)), list(range(n))[::-1]] + [random.Random(s).sample(range(n), n) for s in range(10)]:
            p = [0] * n
            for _ in range(30):
                moved = False
                for i in order:
                    cost = lambda a: cands[i][a][0] + sum(pair(i, a, j, p[j]) for j in range(n) if j != i)
                    a = min(range(len(cands[i])), key=cost)
                    if cost(a) < cost(p[i]):
                        p[i], moved = a, True
                if not moved:
                    break
            if best is None or total(p) < total(best):
                best = p
        order = sorted(range(n), key=lambda i: cands[i][0][3][0])  # left to right, so neighbours meet early
        rest = [sum(cands[i][0][0] for i in order[k:]) for k in range(n + 1)]  # cheapest possible cost of the labels left
        bound, pick, steps = [total(best), best[:]], [0] * n, [0]

        def dfs(k, cost):
            steps[0] += 1
            if k == n:
                bound[:] = [cost, pick[:]]
                return
            i = order[k]
            for a, c in enumerate(cands[i]):  # spots in cost order
                if cost + c[0] + rest[k + 1] >= bound[0] or steps[0] > 300000:
                    break
                add = c[0] + sum(pair(i, a, j, pick[j]) for j in order[:k])
                if cost + add + rest[k + 1] < bound[0]:
                    pick[i] = a
                    dfs(k + 1, cost + add)
        dfs(0, 0)
        best = bound[1]
        return [cands[i][a] for i, a in enumerate(best)]

    for arm in ("hidden", "shown"):
        seq = sorted((b, v) for (a, b), v in pts.items() if a == arm)
        xy = [(X(v["cost"]), Y(yv(v))) for b, v in seq]
        segs += zip(xy, xy[1:])
        if len(seq) > 1:
            o.append('<path class="line ' + arm + '" d="' + " ".join(f'{"M" if i == 0 else "L"}{px:.1f},{py:.1f}'
                                                              for i, (px, py) in enumerate(xy)) + '"/>')
    labels = []  # (x, y, text, spots)
    for arm in ("hidden", "shown"):  # marks on top of both lines
        for b, v in sorted((b, v) for (a, b), v in pts.items() if a == arm):
            x, y = X(v["cost"]), Y(yv(v))
            o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{R}" class="mark {arm}"><title>{arm} {b} s: score {v["score"]:.3f} · '
                     f'{v["solved"]} of {v["n"]} solved · total cost_usd ${v["cost"]:.2f} (${v["cost"] / v["n"]:.4f} per trial)</title></circle>')
            val = f'{v["score"]:.3f}' if score else v["solved"]
            text = f'{b} s · {val} · ${v["cost"]:.2f}'
            labels.append((x, y, text, spots(x, y, text, arm == "shown")))
    for (x, y, text, _), (_, dx, dy, _, leader) in zip(labels, layout([s for *_, s in labels])):
        if leader:
            o.append('<line x1="{:.1f}" y1="{:.1f}" x2="{:.1f}" y2="{:.1f}" style="stroke:var(--muted);stroke-width:1"/>'.format(*leader))
        o.append(f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" class="t2" font-size="{LS}" text-anchor="middle">{text}</text>')
    o.append("</svg>")
    return "\n".join(o)


def main():
    out, args = sys.argv[1], sys.argv[2:]
    mk, score, zero = next((a for a in args if not a.startswith("--")), "qwen38"), "--score" in args, "--zero" in args
    pts = {}
    for (m, arm, b), run in sorted(runs().items()):
        if m == mk:
            pts[(arm, b)] = v = stats(run)
            print(f"{arm:6} {b:5}: score {v['score']:.3f}, {v['solved']} of {v['n']} solved, total cost_usd ${v['cost']:.2f}")
    open(out, "w", encoding="utf-8").write(svg(mk, pts, score, zero))
    print("wrote", out)


if __name__ == "__main__":
    main()
