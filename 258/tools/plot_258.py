#!/usr/bin/env python3
"""Simulated waveforms of the +-12 V cell -> 258/docs/258_waveforms.svg"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from cell258 import cell
import sim_258 as S

SRC = {"CV1": 0, "CV2": 0, "FMIN": 0, "SHIN": 0, "VOCT": 0}
K = 1 / (2 * 4.7e-9 * 5.24)
fig, axes = plt.subplots(2, 3, figsize=(11, 4.6), sharex=True, sharey=True)
for row, shape in enumerate(("saw", "square")):
    c = cell("euro", shape)
    for col, (knob, label) in enumerate(((1.0, "SHAPE min (sine)"), (0.5, "SHAPE mid"), (0.0, "SHAPE max"))):
        pots = {"R50": knob, "RV3": 0.5, "R45": 0.8, "R61": 0.9}
        f = S.expo_current(c, (12, 12), SRC, pots) * K
        t, (tri, out) = S.transient(c, (12, 12), SRC, pots, f, ncyc=6, nodes=("TRI", "OUT"))
        n = len(t) // 2
        t0 = t[n]
        ax = axes[row][col]
        ax.plot([(x - t0) * 1e3 for x in t[n:]], tri[n:], color="#9aa", lw=0.9, label="triangle (core)")
        ax.plot([(x - t0) * 1e3 for x in t[n:]], out[n:], color="#1a4fa0", lw=1.4, label="OUTPUT")
        ax.set_title("%s card - %s" % ("upper (saw)" if shape == "saw" else "lower (square)", label), fontsize=9)
        ax.grid(alpha=0.3)
        if row == 1:
            ax.set_xlabel("ms")
        if col == 0:
            ax.set_ylabel("V")
axes[0][0].legend(fontsize=7, loc="lower right")
fig.suptitle("258 cell at +-12 V, ngspice, FREQ mid (~0.93 kHz)", fontsize=10)
fig.tight_layout()
out = os.path.join(HERE, "..", "docs", "258_waveforms.svg")
fig.savefig(out)
print("wrote", os.path.relpath(out))
