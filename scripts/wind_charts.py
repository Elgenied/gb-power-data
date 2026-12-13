"""Two-panel GB versions of Figures 3 and 4. Inputs are the exported point tables."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, StrMethodFormatter

NAVY, TEAL, RED = "#143f6a", "#007968", "#bf4431"
INK, GREY = "#132e45", "#465f70"


def plot_effects(data, folder, number):
    annual = number == 3
    x = data["year" if annual else "mean_wind"].to_numpy()
    title = "Balancing costs by year" if annual else "Balancing costs at different wind levels"
    fig = plt.figure(figsize=(9, 8.2), facecolor="white")
    fig.text(.107, .956, f"FIGURE {number}     /     GREAT BRITAIN     •     APR 2018 – DEC 2025",
             fontsize=10, color=TEAL, weight="bold")
    fig.text(.105, .902, title, fontsize=21, color=INK, weight="bold")
    ax1 = fig.add_axes([.108, .555, .84, .213])
    ax2 = fig.add_axes([.108, .199, .84, .242])
    for ax, metric, name in [(ax1, "adjusted", "A    Average cost  ·  £/MWh of demand"),
                             (ax2, "slope", "B    Marginal change  ·  £/MWh of demand per GWh of forecast wind")]:
        ax.set_title(name, loc="left", color=INK, weight="bold", fontsize=11.4, pad=10)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce5e9", linewidth=.7)
        for edge in ax.spines.values():
            edge.set_visible(False)
        ax.tick_params(length=0, pad=7, labelsize=10, colors=GREY)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        ax.set_xticks(x)
        if annual:
            ax.set_xticklabels([f"{int(year)}" + ("*" if months < 12 else "") for year, months in zip(x, data.months)])
        else:
            ax.set_xticklabels([f"{v:.2f}" for v in x])
        if ax is ax1:
            ax.tick_params(labelbottom=False)
            observed, = ax.plot(x, data.observed, "s--", color=TEAL, lw=1.9, ms=5, label="Observed mean")
            if not annual:
                cumulative, = ax.plot(x, data.cumulative, "^-.", color=RED, lw=1.8, ms=5,
                                      label="Cumulative wind term")
        fitted = ax.errorbar(x, data[metric], yerr=1.96*data[metric+"_se"], color=NAVY,
                             lw=2.1, marker="o", markersize=6.5, markeredgecolor="white",
                             elinewidth=1.3, capsize=4.5, zorder=4, label="Adjusted cost")
        if ax is ax1:
            handles = [fitted, observed] if annual else [fitted, observed, cumulative]
        ax.margins(x=.062, y=.106)
        if ax.get_ylim()[0] > 0:
            ax.set_ylim(bottom=0)
        ax.axhline(0, color="#96a8b3", linewidth=.9)
    fig.legend(handles=handles, loc="center left", bbox_to_anchor=(.099,.855),
               ncol=len(handles), frameon=False, fontsize=10.5, labelcolor=INK,
               handlelength=2.6, borderaxespad=0)
    ax2.set_xlabel("Delivery year" if annual else "Mean forecast wind in each quintile (GWh)",
                   color=INK, labelpad=10, fontsize=11)
    note = ("* 2018 covers April–December. Adjusted costs use the same mix of hours for every year."
            if annual else "Lines connect quintile means. The cumulative wind term uses an extrapolated zero-wind reference.")
    fig.text(.107,.084,note,fontsize=9.2,color=GREY)
    fig.text(.107,.059,f"Bars show approximate 95% intervals clustered by month.  {data.hours.sum():,} hours  •  NESO cost subtotal.",
             fontsize=9.2,color=GREY)
    for extension in ["png","pdf"]:
        fig.savefig(folder / f"figure_{number}.{extension}", dpi=165)
    plt.close(fig)
