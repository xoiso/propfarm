"""POST-HOC diagnostics for the order-flow pilot (run AFTER the frozen study; they explain results, they change no verdict).
1) cvd: within-day IC of any price-LEVEL feature is mechanically negative (a pure random walk shows it too).
2) d1: is the reversal just bid/ask bounce? Re-measured on mid-price (book) forward returns.
    python scripts/diag_orderflow_pilot.py
"""
import numpy as np, pandas as pd, sys
from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from propfarm.data import store
from propfarm.lab.study import grid, forward, daily_ic, t_stat, rolling_sum, decile_trades, N_RTH
V="2025-09-01"
px = store.read("MNQX","1m"); px = px[(px.index>="2025-06-01")&(px.index<V)]
og = grid(px["open"], V); cg = grid(px["close"], V)
fl = store.read("NQ_FLOW","1m")
gd = grid(fl["delta"],V); gv = grid(fl["buy_vol"]+fl["sell_vol"],V)
og = og.loc[gd.index]; cg=cg.loc[gd.index]
cvd = gd.cumsum(axis=1)/gv.cumsum(axis=1)
lvl = cg.sub(og[0], axis=0)          # price level since 09:30 (known at end of bar m)
print("corr(cvd, level since open), mean within-day:", np.nanmean([np.corrcoef(*np.c_[a,b][np.isfinite(a)&np.isfinite(b)].T)[0,1] for a,b in zip(cvd.to_numpy(), lvl.to_numpy())]))
for h in [1,5,15,30]:
    f = forward(og,h)
    print(f"h={h:2d} IC(cvd)={daily_ic(cvd,f).mean():+.3f}  IC(price level since open)={daily_ic(lvl,f).mean():+.3f}")
# random-walk placebo: pure noise prices, level-since-open feature
rng=np.random.default_rng(1)
rw = pd.DataFrame(np.cumsum(rng.normal(0,3,(400,N_RTH)),axis=1))
for h in [1,5,15,30]:
    print(f"random walk h={h:2d}: IC(level)={daily_ic(rw.sub(rw[0],axis=0), forward(rw,h)).mean():+.3f}")
# bounce check for d1: mid-price forward returns from the book (no bid/ask bounce)
bb = store.read("NQ_BBO","1m"); bb=bb[(bb.index>="2025-06-01")&(bb.index<V)]
mid = grid((bb["bid"]+bb["ask"])/2, V).loc[gd.index]
d1 = gd/gv
for h in [1,5,15]:
    fm = pd.DataFrame(np.full(mid.shape,np.nan), index=mid.index)
    m = mid.to_numpy(); fm.iloc[:, :N_RTH-h] = m[:, h:] - m[:, :N_RTH-h]   # mid at end of bar t -> end of bar t+h
    fo = forward(og,h)
    print(f"d1 h={h:2d}: IC vs trade-price fwd {daily_ic(d1,fo).mean():+.4f} (t {t_stat(daily_ic(d1,fo)):+.2f}) | vs mid fwd {daily_ic(d1,fm).mean():+.4f} (t {t_stat(daily_ic(d1,fm)):+.2f})")
