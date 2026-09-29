"""Quant Prop Farm CLI.

  python main.py data fetch --asset futures --symbols MNQ --start 2025-09-01 --end 2026-09-01
  python main.py data fetch --asset futures --symbols MNQ --source yahoo      # quick look, ~60d intraday
  python main.py data import-csv --file nq.csv --symbol NQ --kind futures --tz America/New_York
  python main.py data list
  python main.py data rebuild --symbol MNQ   # re-derive from all raw downloads, no cost
  python main.py data credit [--set 118.40]
  python main.py data validate --symbol MNQ --timeframe 5m
  python main.py gate phase1 --symbol MNQ
  python main.py setup key          # save Databento key, hidden input
  python main.py lab audit          # lookahead audit of every strategy family
  python main.py lab run all        # walk-forward verdicts (pre-vault data only)
  python main.py lab ledger         # total trials ever run
  python main.py vault status
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys

import pandas as pd

from propfarm import billing
from propfarm.costs import load_cost
from propfarm.data import pipeline, sources, store
from propfarm.data.sessions import ET
from propfarm.data.validate import DataValidationError, validate


RED_BOLD, RESET = "\033[1;91m", "\033[0m"


def money_warning(cost: float) -> str:
    sp = billing.split(cost)
    bar = "!" * 68
    lines = [
        bar,
        "!!  WARNING: THIS WILL SPEND MONEY  -  DATABENTO WANTS TO CHARGE  !!",
        bar,
        f"   THIS DOWNLOAD COSTS:     ${sp.cost:,.2f}",
        f"   REMAINING CREDIT NOW:    ${sp.credit_before:,.2f}",
        f"   PAID FROM:               {sp.source}",
        f"     - from credit:         ${sp.from_credit:,.2f}",
        f"     - from BANK CARD:      ${sp.from_card:,.2f}",
        f"   CREDIT LEFT AFTER:       ${sp.credit_after:,.2f}",
        "   (credit is tracked locally; verify on databento.com -> Billing,",
        "    fix it with: python main.py data credit --set <amount>)",
        "   Nothing has been downloaded or charged yet.",
        bar,
    ]
    if sp.from_card > 0:
        lines.insert(3, f"!!  >>> YOUR BANK CARD WILL BE CHARGED ${sp.from_card:,.2f} <<<")
    return "\n".join(f"{RED_BOLD}{ln}{RESET}" for ln in lines)


CREDIT_BUFFER = 3.00   # local credit ledger can lag Databento's real balance: keep a safety margin


def credit_lock(cost: float, allow_card: bool = False) -> bool:
    """OWNER RULE (2026-09-27): downloads may use Databento credit only, never the bank card. Blocks (without even
    asking) anything that would exceed the remaining credit minus a safety buffer, unless --allow-card is typed."""
    sp = billing.split(cost)
    if allow_card or cost <= sp.credit_before - CREDIT_BUFFER:
        return True
    if os.name == "nt":
        os.system("")
    print(f"{RED_BOLD}BLOCKED - credit-only mode: this ${cost:,.2f} download would need more than your remaining "
          f"credit (${sp.credit_before:,.2f}, minus a ${CREDIT_BUFFER:.2f} safety buffer) and could reach your BANK CARD. "
          f"Nothing downloaded, nothing charged.{RESET}")
    return False


def ask_owner(cost: float) -> bool:
    """Paid downloads need the owner to type 'yes' at the keyboard. No flag bypasses this."""
    if os.name == "nt":
        os.system("")  # turn on ANSI colours in Windows consoles
    print("\a\n" + money_warning(cost))
    try:
        ok = input(f"{RED_BOLD}Type 'yes' to APPROVE this ${cost:,.2f} charge (anything else cancels): {RESET}").strip().lower() == "yes"
    except EOFError:  # non-interactive (e.g. an agent's shell): never auto-approve
        ok = False
    print(f"{RED_BOLD}{'APPROVED by owner.' if ok else 'CANCELLED. Nothing downloaded, nothing charged.'}{RESET}")
    return ok


def cmd_fetch(a) -> None:
    for s in a.symbols:
        if a.asset == "futures" and a.source == "databento":
            approved: list[float] = []

            def approve(cost: float) -> bool:
                ok = credit_lock(cost, a.allow_card) and ask_owner(cost)
                if ok:
                    approved.append(cost)
                return ok

            if a.schema in ("trades", "bbo-1m"):
                from propfarm.data import orderflow
                fetch = orderflow.fetch_trades if a.schema == "trades" else orderflow.fetch_bbo
                try:
                    rep = fetch(s, a.start, a.end, approve, a.max_cost, record=billing.record_spend)
                except RuntimeError as e:     # cancelled / blocked / over --max-cost: plain message, no traceback
                    print(f"{RED_BOLD}{e}{RESET}")
                    continue
                print(f"Credit left: ${billing.remaining_credit():.2f}")
                print("\n".join(rep))
                continue
            try:
                rep = pipeline.futures_databento(s, a.start, a.end, a.max_cost, approve)
            finally:
                if approved:  # data was requested (billed) even if a later step fails
                    billing.record_spend(approved[0], f"{s} ohlcv-1m {a.start}->{a.end}")
                    print(f"Recorded ${approved[0]:.2f}. Credit left: ${billing.remaining_credit():.2f}")
        elif a.asset == "futures":
            rep = pipeline.futures_yahoo(s)
        elif a.asset == "crypto":
            rep = pipeline.crypto(s, a.start, a.end)
        elif a.asset == "equities":
            rep = pipeline.equities(s, a.start, a.end)
        elif a.asset == "gex":
            rep = pipeline.gex()
        else:
            rep = pipeline.regime()
        print("\n".join(rep))


def cmd_setup_key(a) -> None:
    """Save the Databento key without it ever appearing on screen (hidden input)."""
    import getpass
    if os.name == "nt":
        os.system("")
    key = getpass.getpass("Paste your Databento API key (nothing will show while you paste), then press Enter: ").strip()
    if not key.startswith("db-") or len(key) < 20:
        print("That doesn't look like a Databento key (should start with 'db-'). Nothing saved.")
        sys.exit(1)
    if os.name != "nt":
        print("Not on Windows: add  export DATABENTO_API_KEY=<key>  to your shell profile instead. Nothing saved.")
        sys.exit(1)
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "DATABENTO_API_KEY", 0, winreg.REG_SZ, key)
    # tell Windows the environment changed so new windows pick it up
    try:
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 0x2, 5000, None)
    except Exception:  # broadcast is a nicety; the key is already saved
        pass
    print(f"Saved. Key ends in ...{key[-4:]}. This project reads it automatically from now on.")


def cmd_credit(a) -> None:
    if a.set is not None:
        billing.set_credit(a.set)
    print(f"Databento credit remaining (local ledger): ${billing.remaining_credit():.2f}")
    print("Verify on databento.com -> Billing. Downloads made outside this project are not tracked.")


def cmd_cost(a) -> None:
    for s in a.symbols:
        parent = pipeline.INSTR["futures"][s]["databento"]
        c = sources.databento_cost(parent, a.start, a.end, schema=a.schema)
        sp = billing.split(c)
        print(f"{parent} {a.schema} {a.start} -> {a.end}: ${c:.2f}  (credit now ${sp.credit_before:.2f}; "
              f"{'fits in credit' if c <= sp.credit_before - CREDIT_BUFFER else 'EXCEEDS credit - would be blocked'})")


def cmd_import(a) -> None:
    df = sources.csv_file(a.file, a.tz)
    base = a.timeframe
    print("\n".join(pipeline.ingest(df, a.symbol, a.kind, base=base)))


def cmd_validate(a) -> None:
    df = store.read(a.symbol, a.timeframe)
    print(validate(df, a.symbol, kind=a.kind, bar_minutes=pipeline.BAR_MIN.get(a.timeframe, 1)))


def phase1_gate(symbol: str, timeframe: str = "5m") -> pd.DataFrame:
    """Gate: >= 1 year of cached bars, validator passes, and the cost model applied to a fixed
    benchmark trade set (long 09:30 ET open -> exit 10:30 ET open, 1 contract, every day).
    The benchmark is NOT a strategy; it exists only to show costs flowing through."""
    df = store.read(symbol, timeframe)
    step = pd.Timedelta(minutes=pipeline.BAR_MIN[timeframe])
    span = df.index.max() + step - df.index.min()  # inclusive of the last bar
    rep = validate(df, symbol, kind="futures", bar_minutes=pipeline.BAR_MIN[timeframe])
    print(rep)
    et = df.index.tz_convert(ET)
    entries = df[(et.hour == 9) & (et.minute == 30)]
    exits = df[(et.hour == 10) & (et.minute == 30)]
    day = lambda x: x.index.tz_convert(ET).normalize()
    e = pd.DataFrame({"entry_time": entries.index, "entry_price": entries["open"].values}, index=day(entries))
    x = pd.DataFrame({"exit_time": exits.index, "exit_price": exits["open"].values}, index=day(exits))
    trades = e.join(x, how="inner").assign(direction=1, qty=1)
    t = load_cost(symbol).apply(trades)
    c = load_cost(symbol)
    print(f"\nCost model {symbol}: ${c.per_side:.2f}/side, ${c.round_turn:.2f} round turn per contract "
          f"(commission ${c.commission:.2f}/side + {c.slippage_ticks} tick slippage/side)")
    print(f"Benchmark trades: {len(t)} | gross ${t.gross_pnl.sum():,.2f} | costs ${t.costs.sum():,.2f} | "
          f"net ${t.net_pnl.sum():,.2f} | costs = {t.costs.sum() / t.gross_pnl.abs().sum():.1%} of gross |P&L|")
    ok = span >= pd.Timedelta(days=365) and rep.ok and len(t) > 200
    print(f"\nPHASE 1 GATE: {'PASS' if ok else 'FAIL'} (span {span.days}d, validator {'ok' if rep.ok else 'FAIL'}, {len(t)} trades costed)")
    if not ok:
        sys.exit(1)
    return t


def cmd_lab_run(a) -> None:
    """Evaluate preregistered families on PRE-VAULT data only -> PASS / FAIL / INCONCLUSIVE."""
    from propfarm.lab import pipeline
    from propfarm.lab.data import load_research
    from propfarm.lab.registry import FAMILIES
    m1, d1 = load_research(a.symbol)
    from propfarm.lab.registry import active
    names = active() if a.family == "all" else [a.family]
    if a.family != "all" and FAMILIES[a.family].retired:
        sys.exit(f"{a.family} is retired (evaluated under older frozen criteria). Re-testing it needs a new version.")
    from propfarm.lab.data import load_ext
    for n in names:
        print(f"== {n}")
        ext = load_ext(FAMILIES[n].ext) if FAMILIES[n].ext else None
        ev = pipeline.evaluate(FAMILIES[n], m1, d1, symbol=a.symbol, ext_all=ext)
        print(f"   VERDICT: {ev['verdict']}  " + "; ".join((ev.get("fail_reasons") or ev.get("pass_gaps") or ev.get("reasons") or [])[:3]))


def cmd_lab_audit(a) -> None:
    """Lookahead audit of every family (+ engine) on synthetic data. Exit code 1 on any failure."""
    import random
    from propfarm.engine.fast import Market
    from propfarm.lab.audit import audit, audit_engine, cutoffs
    from propfarm.lab.execution import ExecutionModel
    from propfarm.lab.registry import FAMILIES, Context
    from tests.synth import make, make_ext
    m1, d1 = make(days=260, seed=a.seed)     # long enough for 100/120-day trend filters
    ctx = Context(m1, d1, make_ext(d1, sorted({n for f in FAMILIES.values() for n in f.ext}), seed=a.seed))
    random.seed(a.seed)
    cases = [(f, p) for f in FAMILIES.values() for p in random.sample(f.variants(), min(a.per_family, len(f.variants())))]
    cases += [(f, {**f.variants()[0], **ov}) for f in FAMILIES.values() for ov in f.ablations.values()]  # ablations too
    cases += [(f, {**f.variants()[0], k: v}) for f in FAMILIES.values() if not f.retired       # every grid value of
              for k, vals in f.grid.items() for v in vals]                                        # active families
    cuts = cutoffs(ctx, n_random=a.cutoffs, seed=a.seed)
    fails = audit(cases, ctx, cuts)
    em, mkt = ExecutionModel.load("MNQ"), Market(m1)
    for fam, p in cases[:: max(1, len(cases) // 5)]:
        fails += audit_engine(mkt, m1, fam.signals(ctx, p), em, cuts)
    print(f"{len(fails)} lookahead failures across {len(cases)} strategy cases x {len(cuts)} cutoffs (+ engine)")
    for f in fails[:20]:
        print("  ", f)
    sys.exit(1 if fails else 0)


def cmd_lab_ledger(a) -> None:
    from propfarm.lab import ledger
    print(json.dumps(ledger.totals(), indent=2))


def cmd_lab_confirm(a) -> None:
    from propfarm.lab import confirm
    try:
        res = confirm.confirm(a.candidate, one_look=a.one_look)
    except RuntimeError as e:
        sys.exit(str(e))
    print(open(confirm.OUT / a.candidate / "report.md").read())


def cmd_vault_status(a) -> None:
    from propfarm.engine import vault
    c = vault.config()
    print(f"Vault: trading days on/after {c['start']} are locked. Contaminated families: {c.get('contaminated', [])}")
    for e in vault.log():
        print("  ", e)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("data").add_subparsers(dest="action", required=True)
    f = d.add_parser("fetch")
    f.add_argument("--asset", choices=["futures", "crypto", "equities", "regime", "gex"], required=True)
    f.add_argument("--symbols", nargs="+", default=[])
    f.add_argument("--start", default="2025-09-01")
    f.add_argument("--end", default=pd.Timestamp.now("UTC").strftime("%Y-%m-%d"))
    f.add_argument("--source", choices=["databento", "yahoo"], default="databento")
    f.add_argument("--max-cost", type=float, default=25.0, help="refuse Databento downloads above this USD estimate")
    f.add_argument("--schema", choices=["ohlcv-1m", "trades", "bbo-1m"], default="ohlcv-1m",
                   help="trades = every trade with aggressor side (month by month); bbo-1m = top of book each minute")
    f.add_argument("--allow-card", action="store_true",
                   help="owner only: allow a download that could reach the bank card (credit-only by default)")
    f.set_defaults(fn=cmd_fetch)
    ig = d.add_parser("import-gex", help="store a DIX.csv you downloaded yourself (if the free download is blocked)")
    ig.add_argument("--file", required=True)
    ig.set_defaults(fn=lambda a: print(pipeline.ingest_gex(pd.read_csv(a.file), a.file)))
    c = d.add_parser("cost", help="Databento price estimate, no download")
    c.add_argument("--symbols", nargs="+", required=True)
    c.add_argument("--start", required=True)
    c.add_argument("--end", required=True)
    c.add_argument("--schema", default="ohlcv-1m", help="ohlcv-1m | trades | tbbo | bbo-1m | mbp-1 | mbp-10 ...")
    c.set_defaults(fn=cmd_cost)
    fl = d.add_parser("flow", help="aggregate downloaded trades into 1m order-flow bars (free)")
    fl.add_argument("--symbol", required=True)
    fl.add_argument("--price-symbol", default=None, help="continuous price series whose front contract to follow")
    fl.add_argument("--kind", choices=["trades", "bbo"], default="trades")
    fl.set_defaults(fn=lambda a: print("\n".join(getattr(__import__("propfarm.data.orderflow", fromlist=["x"]),
                    "build_flow" if a.kind == "trades" else "build_bbo")(a.symbol, a.price_symbol))))
    cr = d.add_parser("credit", help="show/set remaining Databento credit")
    cr.add_argument("--set", type=float, help="balance shown on databento.com -> Billing")
    cr.set_defaults(fn=cmd_credit)
    i = d.add_parser("import-csv")
    i.add_argument("--file", required=True)
    i.add_argument("--symbol", required=True)
    i.add_argument("--kind", choices=["futures", "crypto", "equities"], default="futures")
    i.add_argument("--timeframe", default="1m", choices=["1m", "5m", "15m", "1h"])
    i.add_argument("--tz", default="UTC", help="timezone of naive timestamps in the file")
    i.set_defaults(fn=cmd_import)
    rb = d.add_parser("rebuild", help="rebuild continuous series + timeframes from all raw downloads (free)")
    rb.add_argument("--symbol", required=True)
    rb.set_defaults(fn=lambda a: print("\n".join(pipeline.rebuild(a.symbol))))
    rc = d.add_parser("alias", help="store a series under a research name costed as the micro, e.g. ES -> ESX (free)")
    rc.add_argument("--name", required=True)
    rc.add_argument("--src", required=True)
    rc.set_defaults(fn=lambda a: print("\n".join(pipeline.research_copy(a.name, a.src))))
    sp = d.add_parser("splice", help="join an older series onto a newer one for longer history (free)")
    sp.add_argument("--name", required=True)
    sp.add_argument("--older", required=True)
    sp.add_argument("--newer", required=True)
    sp.set_defaults(fn=lambda a: print("\n".join(pipeline.splice(a.name, a.older, a.newer))))
    v = d.add_parser("validate")
    v.add_argument("--symbol", required=True)
    v.add_argument("--timeframe", default="1m")
    v.add_argument("--kind", default="futures")
    v.set_defaults(fn=cmd_validate)
    d.add_parser("list").set_defaults(fn=lambda a: print("\n".join(f"{s} {t}" for s, t in store.available()) or "empty"))
    su = sub.add_parser("setup").add_subparsers(dest="what", required=True)
    su.add_parser("key", help="save Databento API key with hidden input").set_defaults(fn=cmd_setup_key)
    lab = sub.add_parser("lab", help="honest research: walk-forward, nulls, robustness, verdicts").add_subparsers(dest="lab", required=True)
    lr = lab.add_parser("run")
    lr.add_argument("family", help="family name or 'all' (see propfarm/lab/registry.py)")
    lr.add_argument("--symbol", default="MNQX", help="MNQX = NQ 2010-2019 + MNQ 2019-2026, costed as MNQ")
    lr.set_defaults(fn=cmd_lab_run)
    la = lab.add_parser("audit")
    la.add_argument("--seed", type=int, default=0)
    la.add_argument("--cutoffs", type=int, default=8)
    la.add_argument("--per-family", type=int, default=3)
    la.set_defaults(fn=cmd_lab_audit)
    lab.add_parser("ledger").set_defaults(fn=cmd_lab_ledger)
    lc = lab.add_parser("confirm", help="ONE-LOOK vault test of a preregistered candidate (config/candidates.yaml)")
    lc.add_argument("candidate")
    lc.add_argument("--one-look", action="store_true", help="required: the vault can be opened once per candidate")
    lc.set_defaults(fn=cmd_lab_confirm)
    vs = sub.add_parser("vault").add_subparsers(dest="v", required=True)
    vs.add_parser("status").set_defaults(fn=cmd_vault_status)
    g = sub.add_parser("gate").add_subparsers(dest="phase", required=True)
    g1 = g.add_parser("phase1")
    g1.add_argument("--symbol", default="MNQ")
    g1.set_defaults(fn=lambda a: phase1_gate(a.symbol))
    a = p.parse_args()
    try:
        a.fn(a)
    except DataValidationError as e:
        print(f"DATA VALIDATION FAILED - not stored:\n{e}")
        sys.exit(2)


if __name__ == "__main__":
    main()
