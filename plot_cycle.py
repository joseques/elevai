import sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from elevsim.sim import trace_cycle
cases = [("Sano", None, 0), ("Rodillos gastados (30%)", "roller_wear", 0.3), ("Correa floja (30%)", "belt_slack", 0.3), ("Umbral sucio piso 3 (30%)", "dirty_sill", 0.3)]
fig, ax = plt.subplots(3, 1, figsize=(11, 8.5), sharex=True)
cols = ["#222222", "#d1495b", "#2e86ab", "#edae49"]
for (name, f, s), c in zip(cases, cols):
    r, tr, k = trace_cycle(f, s, floor=3, seed=11)
    t = np.array([row[0] for row in tr]); x = np.array([row[1] for row in tr])
    ax[0].plot(t, x * 1000, color=c, lw=1.4, label=name)
    ax[1].plot(t, k[:, 1], color=c, lw=0.8)
    hp = k[:, 2] - np.convolve(k[:, 2], np.ones(25) / 25, mode="same")
    ax[2].plot(t, hp, color=c, lw=0.6, alpha=0.8)
ax[0].set_ylabel("Apertura (mm)"); ax[1].set_ylabel("Corriente pinza (A)"); ax[2].set_ylabel("Vibración colgador (m/s²)")
ax[2].set_xlabel("Tiempo desde la orden de abrir (s)")
ax[0].legend(loc="upper right", fontsize=9, frameon=False)
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(alpha=0.2)
fig.suptitle("Un ciclo de puerta SIDOOR AT40 simulado: lo que ve el kit", fontsize=13, x=0.01, ha="left")
fig.tight_layout(); fig.savefig(sys.argv[1], dpi=130)
