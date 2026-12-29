"""
build_data.py - export the app's data from the fee model (Python FTBLData/transfermarkt/fee_model.py).

Run after   python fee_model.py   and   python fee_model.py oggi   (they write output/roads/fee_model_rows.csv and
prices_now.csv). Writes data/players.csv and data/market.json: the only files the app and the site's lookup read.

What goes into the app, on purpose: only this model's own outputs (a price and its ranges per player) and aggregate
effects and test results. No Transfermarkt values or ids, no event data, no fee of a single deal. The year a contract
ends is the one read on the player's Wikipedia page (a fact, shown so a wrong one can be spotted).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(os.environ.get("FTBL_BASE", Path(__file__).resolve().parent.parent / "Python FTBLData"))
os.chdir(BASE / "transfermarkt")
sys.path.insert(0, str(BASE / "transfermarkt"))
import fee_model as fm   # noqa: E402
import tv_roads as tr    # noqa: E402

OUT = Path(__file__).resolve().parent / "data"
# players who objected (columns: player_id, note). Kept outside this repo on purpose: the repo is public, the list must not be
EXCLUDED = BASE / "transfermarkt" / "excluded_players.csv"
LEAGUE_NAMES = {
    "ENG-Premier League": "Premier League", "ENG-Championship": "Championship", "ENG-League One": "League One",
    "ENG-League Two": "League Two", "ITA-Serie A": "Serie A", "ESP-La Liga": "La Liga", "GER-Bundesliga": "Bundesliga",
    "GER-2. Bundesliga": "2. Bundesliga", "FRA-Ligue 1": "Ligue 1", "NED-Eredivisie": "Eredivisie",
    "POR-Liga Portugal": "Liga Portugal", "BEL-Jupiler Pro League": "Belgian Pro League", "TUR-Super Lig": "Süper Lig",
    "RUS-Premier League": "Russian Premier League", "SCO-Premiership": "Scottish Premiership",
    "USA-Major League Soccer": "MLS", "BRA-Brasileirão": "Brasileirão",
}
ROLE_NAMES = {"GK": "Goalkeeper", "CB": "Centre-back", "WB": "Full-back / wing-back", "CDM": "Central midfielder",
              "AMW": "Attacking mid / winger", "ST": "Striker"}
RNG = np.random.default_rng(7)


def clean_name(x):
    x = str(x)
    return x[2:-2] if x.startswith("['") and x.endswith("']") else x


def adult(ids):
    """True for who has turned 18 today, by the birth date and not by the rounded age of the prices (17.96 reads 18.0). A date
    estimated from the match files counts as the latest it can be; no date = left out."""
    b = pd.read_csv(BASE / "data" / "bio" / "player_bio.csv", usecols=["player_id", "birth_date", "birth_from", "birth_hi"]).set_index("player_id")
    born = pd.to_datetime(b["birth_date"].where(b["birth_from"] != "matches", b["birth_hi"]))
    return (ids.map(born) <= pd.Timestamp.today().normalize() - pd.DateOffset(years=18)).to_numpy()


def players(prices):
    v = prices[prices["league"].isin(LEAGUE_NAMES)].copy()
    v = v[adult(v["player_id"])]                             # no published price on a minor
    if EXCLUDED.exists():                                    # players who asked not to be shown
        out_ids = pd.read_csv(EXCLUDED)["player_id"]
        unknown = set(out_ids) - set(prices["player_id"])
        v = v[~v["player_id"].isin(out_ids)]
        print(f"left out on request: {len(out_ids)}" + (f" | !!! ids not in the prices: {sorted(unknown)}" if unknown else ""))
    out = pd.DataFrame({
        "player": v["player_name"].map(clean_name), "team": v["team_name"].map(clean_name),
        "league": v["league"].map(LEAGUE_NAMES), "role": v["role"].map(ROLE_NAMES),
        "age": v["age"].round(1), "minutes": v["minutes_played"].round(0).astype(int),
        "price": v["price_m"], "price_low": v["lo80_m"], "price_high": v["hi80_m"],
        "half_low": v["lo50_m"], "half_high": v["hi50_m"],
        "contract": pd.to_datetime(v["contract_end"]).dt.year.astype("Int64"),
        # few = under 270 minutes this season: priced on last season too; unknown = no page found, so how known he is is a guess
        "few": (v["few_minutes"].fillna("") != "").astype(int), "unknown": (v["provisional"].fillna("") != "").astype(int)})
    return out.sort_values("price", ascending=False).reset_index(drop=True)


def _miss(e):
    return round(float(np.expm1(np.abs(e).median()) * 100), 1)


def checks(R):
    """How the price did on fees it had not seen (the rows of  python fee_model.py). Aggregates only."""
    R = R[R["p_not"].notna()].copy()
    R["tm"] = np.log(R["tm_value_at_move"].where(R["tm_value_at_move"] > 0))
    T = R[R["tm"].notna()]
    methods = [("My price", "p_not"), ("My price, buyer known", "p_told"), ("Transfermarkt value at the move", "tm"), ("My old model", "today_not")]
    pooled = [{"method": n, "miss": round(float(tr.pooled(T, c)), 1), "bias": round(float(tr.pooled(T, c, "bias")), 1)} for n, c in methods]
    order = list(dict.fromkeys(T.sort_values("date")["window"]))
    windows = [{"window": w, "method": n, "miss": _miss(g["y"] - g[c]), "moves": int(len(g))}
               for w in order for g in [T[T["window"] == w]] for n, c in methods]
    T = T.assign(price_b=pd.cut(np.exp(T["p_not"]), [0, 2e6, 5e6, 15e6, 40e6, 1e12], labels=["under €2m", "€2–5m", "€5–15m", "€15–40m", "€40m and over"]).astype(str),
                 age_b=pd.cut(T["age"], [0, 21, 24, 27, 30, 99], labels=["21 and under", "22–24", "25–27", "28–30", "31 and over"]).astype(str),
                 role_b=T["role"].map(ROLE_NAMES))
    seg = lambda group, label, g: {"group": group, "segment": label, "moves": int(len(g)), "mine": _miss(g["y"] - g["p_not"]),
                                   "told": _miss(g["y"] - g["p_told"]), "tm": _miss(g["y"] - g["tm"])}
    P_ = {c: round(float(tr.pooled(T, c)), 1) for c in ("p_not", "p_told", "tm")}                     # the same figures as the tiles
    where = [{"group": "All", "segment": "All fees", "moves": int(len(T)), "mine": P_["p_not"], "told": P_["p_told"], "tm": P_["tm"]}]
    for group, col, labels in (("My price", "price_b", ["under €2m", "€2–5m", "€5–15m", "€15–40m", "€40m and over"]),
                               ("Age", "age_b", ["21 and under", "22–24", "25–27", "28–30", "31 and over"]),
                               ("Role", "role_b", list(ROLE_NAMES.values()))):
        where += [seg(group, k, T[T[col] == k]) for k in labels if (T[col] == k).sum() >= 50]
    bra = R[(R["league"] == "BRA-Brasileirão") & (np.exp(R["p_not"]) < 5e6)]
    near = R[np.exp(R["p_not"]).between(5e6, 2e7)]
    ratio = np.exp(near["y"] - near["p_not"])
    return {"rows": int(len(R)), "pooled": pooled, "windows": windows, "where": where,
            "inside80": round(float(((R["y"] >= R["lo80_not"]) & (R["y"] <= R["hi80_not"])).mean() * 100)),
            "inside50": round(float(((R["y"] >= R["lo50_not"]) & (R["y"] <= R["hi50_not"])).mean() * 100)),
            "ten_million": {q: round(float(ratio.quantile(v) * 10), 1) for q, v in (("q10", .1), ("q25", .25), ("q75", .75), ("q90", .9))},
            "brazil_cheap": round(float(np.exp((bra["y"] - bra["p_not"]).median())), 2), "brazil_cheap_fees": int(len(bra)),
            "pl_buyer_ratio": round(float(np.exp((R["y"] - R["p_not"])[R["buyer_pl"] == 1].median())), 2),
            "other_buyer_ratio": round(float(np.exp((R["y"] - R["p_not"])[R["buyer_pl"] == 0].median())), 2)}


def effects(d, n, prices):
    """Same player, one thing changed: the median change of the price over a set of today's players. One fit, many rows."""
    n = n.merge(prices[["player_id", "price_m"]], on="player_id")
    n = n[n["league"].isin(LEAGUE_NAMES)]
    pick = lambda m, k: n[m].sample(min(k, int(m.sum())), random_state=7)
    mid = pick((n["price_m"] >= 5) & n["left"].notna(), 400)                     # players that matter, with the contract read
    rows, tag = [], []

    def add(name, k_, ref, **change):
        x = ref.copy()
        for c, v in change.items():
            x[c] = v(x) if callable(v) else v
        rows.append(x.assign(_i=np.arange(len(x)), _g=name, _k=str(k_)))
        tag.append((name, str(k_)))

    groups = {"player priced about €2m": pick(n["price_m"].between(1.3, 3), 250), "player priced about €10m": pick(n["price_m"].between(7, 14), 250),
              "player priced about €40m": pick(n["price_m"].between(28, 60), 250)}
    for g, ref in groups.items():
        for age in range(18, 35):
            add("age|" + g, age, ref, age=float(age))
    for y in (.5, 1, 1.5, 2, 2.5, 3, 4, 5):
        add("contract", y, mid, left=float(y))
    ls, su = n.groupby("league")["league_strength"].median(), n.groupby("league")["summer"].median()
    for lg in LEAGUE_NAMES:
        add("seller", lg, mid, league=lg, league_strength=float(ls[lg]), summer=float(su[lg]))
    for r_ in ROLE_NAMES:
        add("role", r_, mid, role=r_)
    for k, f in (("1", 0.0), ("2", np.log(2)), ("5", np.log(5)), ("10", np.log(10))):
        add("known", k, mid, lw_views=lambda x, f=f: x["lw_views"] + f)
    for k in (.2, .4, .6, .8, .95):
        add("minutes", k, mid, minutes_share=float(k))
    for k in (.1, .5, .9):
        add("standing", k, mid, key=float(k))
    sd = float(n.loc[n["price_m"] >= 5, "level0"].std())
    add("level", "base", mid)
    add("level", "better", mid, level0=lambda x: x["level0"] + sd)
    add("level", "better and first choice", mid, level0=lambda x: x["level0"] + sd, key=lambda x: (x["key"].fillna(.5) + .2).clip(0, 1))
    for k in (0.0, 1.0):
        add("summer", k, mid, summer=k)
    big = pd.concat(rows, ignore_index=True)
    big["p"] = fm.fit_predict(d, big, True)[1]
    P = big.pivot_table(index="_i", columns=["_g", "_k"], values="p", aggfunc="first")
    med = lambda g, k, base: round(float(np.expm1((P[(g, str(k))] - P[(g, str(base))]).median()) * 100), 1)
    out = {"age": [{"group": g.split("|")[1], "age": int(k), "pct": med(g, k, 25)} for g, k in tag if g.startswith("age|")],
           "contract": [{"years": float(k), "pct": med("contract", k, 3)} for g, k in tag if g == "contract"],
           "sellers": sorted([{"league": LEAGUE_NAMES[k], "pct": med("seller", k, "ITA-Serie A")} for g, k in tag if g == "seller"], key=lambda r: -r["pct"]),
           "roles": sorted([{"role": ROLE_NAMES[k], "pct": med("role", k, "ST")} for g, k in tag if g == "role"], key=lambda r: -r["pct"]),
           "known": [{"times": int(k), "pct": med("known", k, 1)} for g, k in tag if g == "known" and k != "1"],
           "minutes": [{"share": float(k), "pct": med("minutes", k, .6)} for g, k in tag if g == "minutes"],
           "standing": [{"place": float(k), "pct": med("standing", k, .5)} for g, k in tag if g == "standing"],
           "level": {"better": med("level", "better", "base"), "better_first": med("level", "better and first choice", "base")},
           "summer": med("summer", 1.0, 0.0), "reference_players": int(len(mid))}
    # the buyer and the year: on recent deals, with the buyer told
    ref = d[d["date"] >= d["date"].max() - pd.Timedelta(days=800)]
    ref = ref[ref["buy_log"].notna() & ref["pay_buy"].notna() & (ref["fee_eur"] >= 1e6)]
    ref = ref.sample(min(400, len(ref)), random_state=7).reset_index(drop=True)
    pl, ot = d[d["buyer_pl"] == 1], d[d["buyer_pl"] == 0]
    var = {"base": ref.assign(buyer_pl=0.0), "pl": ref.assign(buyer_pl=1.0), "rich": ref.assign(buyer_pl=0.0, buy_log=ref["buy_log"] + np.log(2), pay_buy=ref["pay_buy"] + np.log(2)),
           "typical_other": ref.assign(buyer_pl=0.0, buy_log=ot["buy_log"].median(), pay_buy=ot["pay_buy"].median()),
           "typical_pl": ref.assign(buyer_pl=1.0, buy_log=pl["buy_log"].median(), pay_buy=pl["pay_buy"].median())}
    years = list(range(2021, int(d["date"].dt.year.max()) + 1))
    for y in years:
        var[f"y{y}"] = ref.assign(buyer_pl=0.0, date=pd.Timestamp(y, 7, 15))
    big = pd.concat([v.assign(_i=np.arange(len(v)), _k=k) for k, v in var.items()], ignore_index=True)
    big["p"] = fm.fit_predict(d, big, True)[0]
    P = big.pivot_table(index="_i", columns="_k", values="p", aggfunc="first")
    m2 = lambda a, b: round(float(np.expm1((P[a] - P[b]).median()) * 100), 1)
    su = d["window"].str.startswith("summer") & (d["date"].dt.year >= 2021)
    bigf = d["fee_eur"] >= 60e6
    out["buyer"] = {"pl_same_money": m2("pl", "base"), "money_doubled": m2("rich", "base"), "pl_typical": m2("typical_pl", "typical_other"),
                    "share_deals": round(float((d["buyer_pl"] == 1).mean() * 100)),
                    "share_money": round(float(d.loc[su & (d["buyer_pl"] == 1), "fee_eur"].sum() / d.loc[su, "fee_eur"].sum() * 100)),
                    "big_fees": int(bigf.sum()), "big_fees_pl": int((bigf & (d["buyer_pl"] == 1)).sum())}
    out["years"] = [{"year": y, "pct": m2(f"y{y}", f"y{years[-1]}")} for y in years]
    return out


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    prices = pd.read_csv(tr.OUT / "prices_now.csv")
    rows = pd.read_csv(tr.OUT / "fee_model_rows.csv", parse_dates=["date"], low_memory=False)
    p = players(prices)
    d = fm.add_contract(fm.add_views(fm.moves(), everyone=True))
    n = fm.players_now(tr.saved_scored(), d)
    m = {"moves": int(len(d)), "trained_until": str(d["date"].max().date()), "priced_on": str(pd.Timestamp((tr.OUT / "prices_now.csv").stat().st_mtime, unit="s").date()),
         "players": int(len(p)), "leagues": int(p["league"].nunique()),
         "contract_read": round(float(p["contract"].notna().mean() * 100)), "few": int(p["few"].sum()), "unknown": int(p["unknown"].sum()),
         "checks": checks(rows), "effects": effects(d, n, prices)}
    p.to_csv(OUT / "players.csv", index=False)
    (OUT / "market.json").write_text(json.dumps(m, indent=1, default=float))
    c = m["checks"]["pooled"]
    print(f"players.csv: {len(p):,} rows in {m['leagues']} leagues | market.json: {m['moves']:,} moves, typical miss {c[0]['miss']}% "
          f"(buyer known {c[1]['miss']}%, Transfermarkt {c[2]['miss']}%)")
