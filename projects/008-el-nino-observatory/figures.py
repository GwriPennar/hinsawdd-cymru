"""Render dark publication-standard forecast charts from an existing run."""
import json
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def render(root):
    d=json.loads((root/"latest.json").read_text())
    dates=[x[5:] for x in d["days"]]
    bg="#080c16"; panel="#0f172a"; bright="#f8fafc"; muted="#94a3b8"
    colors=["#22d3ee","#60a5fa","#f59e0b","#fb7185","#a5b4fc","#f8fafc"]
    for suffix,shape in [("",(16,9)),("_square",(10.8,10.8))]:
        plt.rcParams.update({"font.size":12,"text.color":bright,"axes.labelcolor":bright,
            "xtick.color":muted,"ytick.color":muted,"svg.fonttype":"none"})
        fig,axes=plt.subplots(2,1,figsize=shape,dpi=100,facecolor=bg,sharex=True)
        fig.subplots_adjust(left=.12,right=.96,top=.80,bottom=.12,hspace=.22)
        for ax in axes:
            ax.set_facecolor(panel); ax.grid(color="#334155",alpha=.65)
            for sp in ax.spines.values(): sp.set_color("#334155")
        for color,site in zip(colors,d["sites"][:6]):
            name=site["name"].split(" / ")[0].replace(" (summit proxy)"," (proxy)")
            axes[0].plot(dates,[x["gfs"]["temperature_2m"] for x in site["days"]],marker="o",label=name,color=color,linewidth=2)
            axes[1].plot(dates,[x["gfs"]["precipitation"] for x in site["days"]],marker="o",color=color,linewidth=2)
        axes[0].axhline(0,color=muted,linestyle="--",linewidth=1)
        axes[0].set_ylabel("Daily mean air temp (°C)"); axes[1].set_ylabel("Daily precipitation (mm)")
        axes[1].set_xlabel("Forecast date (UTC)")
        handles,labels=axes[0].get_legend_handles_labels()
        fig.legend(handles,labels,loc="upper center",bbox_to_anchor=(.53,.88),ncol=3,frameon=False,fontsize=10)
        fig.text(.12,.955,"Rhagolwg Cymru / Wales outlook",fontsize=23,weight="bold")
        fig.text(.12,.917,f"{d['days'][0]} → {d['days'][-1]} • GFS forecast • representative points, not Wales mean",fontsize=12,color=muted)
        fig.text(.12,.045,"Source: NOAA GFS via Open-Meteo • retrieved "+d["as_of"][:10]+" UTC • Hinsawdd Cymru 008",fontsize=10,color=muted)
        for ext in ("png","svg"):
            fig.savefig(root/("wales_forecast"+suffix+"."+ext),facecolor=bg,dpi=100)
        plt.close(fig)
if __name__=="__main__": render(Path(sys.argv[1]))
