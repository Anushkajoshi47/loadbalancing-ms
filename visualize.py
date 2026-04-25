# visualize.py
# Generates 4 publication-style graphs from report_data.json

import json
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec

# ── Load data ────────────────────────────────
with open("report_data.json", "r") as f:
    data = json.load(f)

stats          = data["stats"]
algo_log       = data["algorithm_log"]      # [[time, algo], ...]
server_loads   = data["server_loads"]       # {name: [[time, load], ...]}
response_times = data["response_times"]
drop_times     = data["drop_times"]

SIM_DURATION = 3600

# ── Color scheme ─────────────────────────────
SERVER_COLORS = {
    "Server-A": "#378ADD",
    "Server-B": "#1D9E75",
    "Server-C": "#BA7517",
    "Server-D": "#D4537E",
    "Server-E": "#7F77DD",
}
ALGO_COLORS = {
    "Round Robin"       : "#9FE1CB",
    "Least Connections" : "#FAC775",
    "Weighted Dynamic"  : "#F5C4B3",
}

plt.rcParams.update({
    "font.family"     : "DejaVu Sans",
    "font.size"       : 11,
    "axes.spines.top" : False,
    "axes.spines.right": False,
    "axes.grid"       : True,
    "grid.alpha"      : 0.3,
    "grid.linestyle"  : "--",
    "figure.facecolor": "white",
    "axes.facecolor"  : "white",
})

fig = plt.figure(figsize=(16, 12))
fig.suptitle(
    "Adaptive Cloud Server Load Balancing Simulation",
    fontsize=16, fontweight="bold", y=0.98
)
gs = GridSpec(2, 2, figure=fig, hspace=0.45, wspace=0.35)

# ─────────────────────────────────────────────
# GRAPH 1 — Server Load % Over Time
# ─────────────────────────────────────────────
ax1 = fig.add_subplot(gs[0, 0])

for name, history in server_loads.items():
    if not history:
        continue
    times = [h[0] / 60 for h in history]   # convert to minutes
    loads = [h[1] * 100 for h in history]  # fraction → %
    ax1.plot(times, loads, label=name, color=SERVER_COLORS.get(name, "gray"),
             linewidth=1.8, alpha=0.9)

# Shade algorithm periods
algo_boundaries = [(t / 60, a) for t, a in algo_log]
algo_boundaries.append((SIM_DURATION / 60, None))
for i in range(len(algo_boundaries) - 1):
    t_start, algo = algo_boundaries[i]
    t_end          = algo_boundaries[i + 1][0]
    ax1.axvspan(t_start, t_end, alpha=0.08,
                color=ALGO_COLORS.get(algo, "gray"), zorder=0)

ax1.axhline(40, color="#888780", linewidth=0.8, linestyle=":", alpha=0.7)
ax1.axhline(75, color="#D85A30", linewidth=0.8, linestyle=":", alpha=0.7)
ax1.text(61, 41, "40% threshold", fontsize=8, color="#888780")
ax1.text(61, 76, "75% threshold", fontsize=8, color="#D85A30")

ax1.set_title("Server Load % Over Time", fontsize=12, fontweight="bold", pad=10)
ax1.set_xlabel("Time (minutes)")
ax1.set_ylabel("Load (%)")
ax1.set_xlim(0, SIM_DURATION / 60)
ax1.set_ylim(0, 110)
ax1.legend(fontsize=8, loc="upper left", framealpha=0.7)

# ─────────────────────────────────────────────
# GRAPH 2 — Algorithm Usage Timeline
# ─────────────────────────────────────────────
ax2 = fig.add_subplot(gs[0, 1])

algo_names  = ["Round Robin", "Least Connections", "Weighted Dynamic"]
algo_y      = {a: i for i, a in enumerate(algo_names)}
boundaries  = [(t, a) for t, a in algo_log]
boundaries.append((SIM_DURATION, None))

for i in range(len(boundaries) - 1):
    t_start, algo = boundaries[i]
    t_end          = boundaries[i + 1][0]
    duration       = (t_end - t_start) / 60
    y              = algo_y[algo]
    ax2.barh(y, duration, left=t_start / 60, height=0.5,
             color=ALGO_COLORS[algo], edgecolor="#888780",
             linewidth=0.5, alpha=0.9)
    if duration > 3:
        ax2.text(t_start / 60 + duration / 2, y,
                 f"{duration:.0f}m", ha="center", va="center",
                 fontsize=8, fontweight="bold", color="#2C2C2A")

ax2.set_yticks(range(len(algo_names)))
ax2.set_yticklabels(algo_names, fontsize=9)
ax2.set_xlabel("Time (minutes)")
ax2.set_xlim(0, SIM_DURATION / 60)
ax2.set_title("Algorithm Usage Timeline", fontsize=12, fontweight="bold", pad=10)
patches = [mpatches.Patch(color=ALGO_COLORS[a], label=a) for a in algo_names]
ax2.legend(handles=patches, fontsize=8, loc="lower right", framealpha=0.7)

# ─────────────────────────────────────────────
# GRAPH 3 — Response Time Distribution
# ─────────────────────────────────────────────
ax3 = fig.add_subplot(gs[1, 0])

if response_times:
    clipped = [r for r in response_times if r < np.percentile(response_times, 99)]
    ax3.hist(clipped, bins=50, color="#378ADD", alpha=0.75,
             edgecolor="white", linewidth=0.4)

    avg = np.mean(response_times)
    p95 = np.percentile(response_times, 95)
    ax3.axvline(avg, color="#D85A30", linewidth=1.5, linestyle="--",
                label=f"Mean: {avg:.2f}s")
    ax3.axvline(p95, color="#7F77DD", linewidth=1.5, linestyle="--",
                label=f"P95: {p95:.2f}s")
    ax3.legend(fontsize=9)

ax3.set_title("Response Time Distribution", fontsize=12, fontweight="bold", pad=10)
ax3.set_xlabel("Response Time (seconds)")
ax3.set_ylabel("Number of Requests")

# ─────────────────────────────────────────────
# GRAPH 4 — Request Summary (Accepted vs Dropped)
# ─────────────────────────────────────────────
ax4 = fig.add_subplot(gs[1, 1])

total    = stats["total"]
accepted = stats["accepted"]
dropped  = stats["dropped"]

# Requests per minute over time (accepted)
if response_times:
    bin_size   = 120   # 2-minute buckets
    bins       = np.arange(0, SIM_DURATION + bin_size, bin_size)
    # Approximate arrival times from response times (not perfect but visual)
    # Better: use a per-minute counter logged in simulation
    # For clean graph we bucket drop_times
    drop_counts, _ = np.histogram(drop_times, bins=bins)
    bin_mins       = bins[:-1] / 60

    ax4.bar(bin_mins, drop_counts, width=1.8, color="#F09595",
            alpha=0.85, edgecolor="white", linewidth=0.4, label="Dropped requests")

total_label = f"Total: {total}  |  Accepted: {accepted}  |  Dropped: {dropped} ({100*dropped/max(total,1):.1f}%)"
ax4.set_title("Dropped Requests Over Time", fontsize=12, fontweight="bold", pad=10)
ax4.set_xlabel("Time (minutes)")
ax4.set_ylabel("Requests Dropped (per 2 min)")
ax4.legend(fontsize=9)
ax4.text(0.5, -0.18, total_label, transform=ax4.transAxes,
         ha="center", fontsize=9, color="#444441")

# ── Save ─────────────────────────────────────
plt.savefig("simulation_results.png", dpi=150, bbox_inches="tight",
            facecolor="white")
print("Graph saved → simulation_results.png")
plt.show()
