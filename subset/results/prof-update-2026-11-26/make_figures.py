"""Figures for the 2026-11-26 progress report to Prof. Bo An.

Every number is copied from subset/results/deployment-plan-progress.md (finished runs, frozen analysis plan).
Run: python make_figures.py  (writes fig*.png next to this file)
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
HID, SHOW, WRAP, INK, MUTED, GRID = "#8a8f98", "#2458c6", "#c8701a", "#1f2328", "#59636e", "#e3e6ea"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True})


def save(fig, name):
    fig.savefig(os.path.join(HERE, name), dpi=200, bbox_inches="tight")
    plt.close(fig)


# Fig 1: every shown - hidden comparison, gap as a share of the trials per arm
rows = [  # label, gap, lo, hi, trials per arm, held-out?
    ("TUA 40 dev, 1200 s (terminus-2)", 12, -2, 27, 200, False),
    ("TUA 40 dev, 1800 s", 6, -4, 16, 200, False),
    ("TUA 40 dev, 2400 s", 12, 0, 24, 200, False),
    ("TUA 40 dev, 3600 s", 17, 5, 31, 200, False),
    ("TUA 40 dev, 2400 s, batch 1 (I3 vs I0)", 3, -4, 10, 120, False),
    ("TUA 80 held-out, 2400 s, batch 6", 11, -1, 24, 240, True),
    ("TUA all 120 pooled (batch 1 + 6)", 14, 0, 28, 360, True),
    ("Code repair 20 dev, 900 s (terminus-2)", 4, -1, 10, 60, False),
    ("Code repair 20 dev, Claude Code", 9, 2, 17, 60, False),
    ("Code repair 20 dev, Claude Code, no web tools", 9, 4, 15, 60, False),
    ("Code repair 40 held-out, Claude Code, batch 5", 15, 6, 24, 120, True),
]
fig, ax = plt.subplots(figsize=(7.6, 4.6))
for i, (label, g, lo, hi, n, held) in enumerate(rows):
    y = len(rows) - 1 - i
    ax.plot([lo / n, hi / n], [y, y], color=SHOW, lw=2, solid_capstyle="round")
    ax.plot(g / n, y, "s" if held else "o", ms=7, color=SHOW, mfc=SHOW if held else "white", mew=2)
    ax.text(0.335, y, f"{g:+d} of {n}  ({lo:+d} to {hi:+d})", va="center", fontsize=8.5, color=INK)
ax.axvline(0, color=INK, lw=1)
ax.set_yticks(range(len(rows)), [r[0] for r in rows][::-1], fontsize=8.5)
ax.set_xlim(-0.06, 0.32)
ax.set_xlabel("Solved trials, shown minus hidden, divided by trials per arm (95% CI, paired bootstrap over tasks)")
ax.grid(axis="y", visible=False)
ax.plot([], [], "o", color=SHOW, mfc="white", mew=2, label="dev tasks")
ax.plot([], [], "s", color=SHOW, label="held-out tasks (used once)")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=8, frameon=False)
save(fig, "fig1-all-gaps.png")

# Fig 2: TUA budget sweep (terminus-2, qwen3.8, 40 tasks x 5 attempts)
b = [1200, 1800, 2400, 3600]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 3.0))
a1.plot(b, [69, 85, 87, 87], "o-", color=HID, lw=2, label="hidden (H0)")
a1.plot(b, [81, 91, 99, 104], "o-", color=SHOW, lw=2, label="shown (H7)")
a1.plot([12000], [95], "D", color=HID, ms=7)
a1.text(12000, 91, "hidden,\n12000 s", ha="center", va="top", fontsize=7.5, color=MUTED)
a1.set_xscale("log")
a1.set_xticks([1200, 1800, 2400, 3600, 12000], ["1200", "1800", "2400", "3600", "12000"], fontsize=7.5)
a1.minorticks_off()
a1.set_xlabel("Time budget (s)")
a1.set_ylabel("Solved, of 200")
a1.set_ylim(60, 110)
a1.legend(fontsize=8, frameon=False, loc="upper left")
a2.plot(b, [0.0552, 0.0666, 0.0756, 0.1225], "o-", color=HID, lw=2)
a2.plot(b, [0.0453, 0.0506, 0.0638, 0.0874], "o-", color=SHOW, lw=2)
a2.set_xlabel("Time budget (s)")
a2.set_ylabel("$ per solved trial (API-equivalent)")
a2.set_xticks(b)
fig.tight_layout()
save(fig, "fig2-budget-sweep.png")

# Fig 3: batch 1 ablation, I0..I3
arms = ["I0\nhidden", "I1\nonce", "I2\nclock", "I3\nfull meter"]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 2.8))
cols = [HID, SHOW, SHOW, SHOW]
for ax, vals, title in ((a1, [46, 52, 51, 49], "Solved, of 120"), (a2, [37, 41, 28, 26], "Ended by the time limit, of 120")):
    bars = ax.bar(arms, vals, color=cols, width=0.6)
    for bar, v in zip(bars, vals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1, str(v), ha="center", fontsize=8.5, color=INK)
    ax.set_title(title, fontsize=9.5, color=INK)
    ax.set_ylim(0, max(vals) * 1.25)
    ax.grid(axis="x", visible=False)
fig.tight_layout()
save(fig, "fig3-ablation.png")

# Fig 4: when the agent declares "done" (2400 s, 200 trials per arm)
t = [300, 600, 900, 1200, 1800, 2400]
fig, ax = plt.subplots(figsize=(5.6, 2.9))
ax.plot(t, [58, 100, 121, 127, 137, 141], "o-", color=HID, lw=2, label="hidden")
ax.plot(t, [55, 88, 105, 113, 138, 160], "o-", color=SHOW, lw=2, label="shown")
ax.set_xlabel("Agent time (s)")
ax.set_ylabel("Trials that declared done, of 200")
ax.set_xticks(t)
ax.legend(fontsize=8, frameon=False)
save(fig, "fig4-declarations.png")

# Fig 5: how attempts end (code repair, 60 trials per arm)
groups = [("Claude Code\nhidden", 25, 1, 11, 23, 0), ("Claude Code\nshown", 35, 2, 10, 13, 0),
          ("terminus-2\nhidden", 34, 6, 7, 12, 1), ("terminus-2\nshown", 40, 11, 5, 4, 0)]
parts = [("finished, solved", "#2458c6"), ("finished, not solved", "#9db6e8"), ("cut at deadline, solved", "#c8701a"),
         ("cut at deadline, not solved", "#efc79c"), ("setup error", "#c4c8ce")]
fig, ax = plt.subplots(figsize=(7.0, 2.9))
for i, g in enumerate(groups):
    left = 0
    for j, (name, col) in enumerate(parts):
        v = g[1 + j]
        if v:
            ax.barh(i, v, left=left, color=col, edgecolor="white", lw=1.5, height=0.62, label=name if i == 0 or j == 4 else None)
            if v >= 4:
                ax.text(left + v / 2, i, str(v), ha="center", va="center", fontsize=8.5, color="white" if j in (0, 2) else INK)
        left += v
ax.set_yticks(range(len(groups)), [g[0] for g in groups])
ax.invert_yaxis()
ax.set_xlim(0, 60)
ax.set_xlabel("Trials, of 60")
ax.grid(axis="y", visible=False)
h, l = ax.get_legend_handles_labels()
seen = {}
for hh, ll in zip(h, l):
    seen.setdefault(ll, hh)
ax.legend(seen.values(), seen.keys(), fontsize=7.5, frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.45, -0.22))
save(fig, "fig5-endings.png")

# Fig 6: latency intervention (terminus-2, code repair, 60 trials per arm)
d = ["+0 s", "+5 s", "+20 s"]
x = range(3)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 2.8))
for ax, hv, sv, title in ((a1, [41, 37, 40], [45, 41, 38], "Solved, of 60"),
                          (a2, [19, 22, 25], [9, 20, 26], "Ended by the time limit, of 60")):
    ax.bar([i - 0.18 for i in x], hv, 0.34, color=HID, label="hidden")
    ax.bar([i + 0.18 for i in x], sv, 0.34, color=SHOW, label="shown")
    for i in x:
        ax.text(i - 0.18, hv[i] + 0.8, str(hv[i]), ha="center", fontsize=8, color=INK)
        ax.text(i + 0.18, sv[i] + 0.8, str(sv[i]), ha="center", fontsize=8, color=INK)
    ax.set_xticks(list(x), d)
    ax.set_xlabel("Extra wait added after every model reply")
    ax.set_title(title, fontsize=9.5, color=INK)
    ax.set_ylim(0, max(hv + sv) * 1.25)
    ax.grid(axis="x", visible=False)
a1.legend(fontsize=8, frameon=False, loc="lower left")
fig.tight_layout()
save(fig, "fig6-latency.png")

# Fig 7: stop lateness in the worst case (self-test: stop during a 26-worker test run, 3 trials per version)
vers = [("v23: Ctrl-C, check, kill\n(separate container calls)", 10.0, 13.2), ("v24: one container call", 7.7, 10.1),
        ("v25: timer inside the container", 3.7, 4.5)]
fig, ax = plt.subplots(figsize=(6.4, 2.2))
for i, (name, lo, hi) in enumerate(vers):
    ax.plot([lo, hi], [i, i], color=SHOW if hi <= 5 else HID, lw=8, solid_capstyle="butt")
    ax.text(max(hi, 5) + 0.3, i, f"{lo} to {hi} s", va="center", fontsize=8.5, color=INK)
ax.axvline(5, color=WRAP, lw=1.5, ls="--")
ax.text(5.1, 2.45, "plan target: 5 s", color=WRAP, fontsize=8)
ax.set_yticks(range(3), [v[0] for v in vers], fontsize=8.5)
ax.invert_yaxis()
ax.set_xlim(0, 16)
ax.set_ylim(2.7, -0.5)
ax.set_xlabel("Deliverable final, seconds after the deadline")
ax.grid(axis="y", visible=False)
save(fig, "fig7-lateness.png")
print("ok")
