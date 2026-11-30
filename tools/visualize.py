"""Standalone Matplotlib state timelines. Axis units are explicit, never seconds."""
from pathlib import Path


def plot_timeline(intervals, processes, output_prefix, origin_time, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    colors = {"USED": "#6c8ebf", "RUNNABLE": "#e6a23c", "RUNNING": "#2e8b57", "SLEEPING": "#c7cbd1"}
    fig, ax = plt.subplots(figsize=(11, max(3, 0.6 * len(processes) + 1.6)))
    fig.subplots_adjust(left=0.16, right=0.98, bottom=0.22, top=0.74)
    for index, process in enumerate(processes):
        for state, color in colors.items():
            segments = [((r["start_time"] - origin_time) / 1000000,
                         r["duration_time"] / 1000000)
                        for r in intervals if r["pid"] == process["pid"] and r["state"] == state
                        and r["duration_time"] > 0]
            ax.broken_barh(segments, (index - 0.35, 0.7), facecolors=color)
    ax.set_yticks(range(len(processes)), [f"PID {p['pid']} ({p['role']})" for p in processes])
    ax.invert_yaxis()
    ax.set_xlabel("Time CSR offset / 1,000,000 (raw counter units; not seconds)")
    ax.set_title(title + " — controller excluded", pad=38)
    ax.grid(axis="x", alpha=0.2)
    ax.set_xlim(left=0)
    ax.legend(handles=[Patch(color=c, label=s) for s, c in colors.items()],
              loc="lower center", bbox_to_anchor=(0.5, 1.01), ncols=4)
    prefix = Path(output_prefix)
    for suffix in (".png", ".svg"):
        fig.savefig(prefix.with_suffix(suffix), dpi=160, bbox_inches="tight")
    plt.close(fig)
