"""
What would he cost? — one transfer price per player, with its ranges, learned from real fees.

Davide Gualano · The Cutback. Data: data/players.csv and data/market.json, written by build_data.py from my fee
model. Only my model's outputs are here: no third-party values, ids or event data.
"""
import json
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

HERE = Path(__file__).parent
SITE = "https://davidegualano.com"
PRIVACY = SITE + "/privacy.html"          # the notice of the site covers the app too: keep the two in line
NEWSLETTER = "https://the-cutback.beehiiv.com"

# palette: validated against the page surface (#D7D1CF) — up / down / third series; gray only for reference marks
UP, DOWN, THIRD, NEUTRAL, INK, MUTED = "#A8231C", "#2A52B0", "#2E7D4F", "#8A8380", "#1E1B1A", "#5C5552"
SURFACE, CARD = "#D7D1CF", "#E6E1DE"

st.set_page_config(page_title="What would he cost? · Davide Gualano", page_icon="⚽", layout="wide")

st.markdown(f"""
<style>
html, body, [class*="css"], .stMarkdown, .stDataFrame, button, input {{ font-family: 'Source Sans 3', 'Source Sans', 'Source Sans Pro', sans-serif; }}
.block-container {{ padding-top: 2rem; padding-bottom: 3rem; max-width: 1100px; }}
h1 {{ font-weight: 700; letter-spacing: -0.02em; margin-bottom: 0.2rem; }}
.lede {{ font-size: 1.15rem; color: {MUTED}; max-width: 720px; margin-bottom: 0.4rem; }}
.price-card {{ background: {CARD}; border-radius: 10px; padding: 18px 22px; margin: 6px 0 10px 0; }}
.price-card .who {{ font-size: 1.05rem; color: {MUTED}; }}
.price-card .big {{ font-size: 2.6rem; font-weight: 700; line-height: 1.1; color: {INK}; }}
.price-card .rng {{ font-size: 1.05rem; color: {INK}; }}
.price-card .note {{ font-size: 0.95rem; color: {MUTED}; margin-top: 6px; }}
.tile {{ background: {CARD}; border-radius: 10px; padding: 14px 18px; height: 100%; }}
.tile .v {{ font-size: 2rem; font-weight: 700; color: {INK}; line-height: 1.1; }}
.tile .l {{ font-size: 0.95rem; color: {MUTED}; }}
.cta {{ background: {INK}; color: #F3EFED; border-radius: 10px; padding: 18px 22px; margin-top: 28px; }}
.cta a {{ color: #F3EFED; font-weight: 600; }}
.small {{ font-size: 0.9rem; color: {MUTED}; }}
@media (max-width: 640px) {{ .price-card .big {{ font-size: 2.1rem; }} .block-container {{ padding-left: 1rem; padding-right: 1rem; }} }}
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load(stamp):
    """stamp = the data files' modification times: new data after a push = a new cache entry (the server keeps the
    old cache alive across a redeploy, so without it the app showed the new code on the old data)."""
    p = pd.read_csv(HERE / "data" / "players.csv")
    m = json.loads((HERE / "data" / "market.json").read_text())
    return p, m


players, market = load(tuple((HERE / "data" / f).stat().st_mtime_ns for f in ("players.csv", "market.json")))


def eur(x):
    """€ in millions, readable at every scale."""
    if x >= 100:
        return f"€{x:,.0f}m"
    if x >= 10:
        return f"€{x:.0f}m"
    if x >= 1:
        return f"€{x:.1f}m"
    return f"€{x * 1000:,.0f}k"


def theme(chart, height=None):
    c = chart.configure_view(strokeWidth=0).configure(background="transparent", font="Source Sans 3, Source Sans, Source Sans Pro, sans-serif",
                                                      autosize=alt.AutoSizeParams(type="fit-x", contains="padding"),
                                                      padding={"left": 28, "right": 34, "top": 6, "bottom": 4}) \
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="#C4BDBA", domainColor="#B5ADA9",
                        tickColor="#B5ADA9", labelFontSize=12, titleFontSize=12, titleFontWeight="normal") \
        .configure_legend(labelColor=INK, titleColor=MUTED, labelFontSize=12, orient="top", labelLimit=320)
    return c.properties(height=height) if height else c


def effect_bars(df, label, value="pct", sort=None, ref_note=None):
    """Horizontal bars of a % effect vs a reference (0): red above, blue below, value at every bar end."""
    d = df.copy()
    short = {"Russian Premier League": "Russian PL", "Scottish Premiership": "Scotland", "Belgian Pro League": "Belgium",
             "Attacking mid / winger": "Att. mid / winger", "Full-back / wing-back": "Full-back / WB",
             "Central midfielder": "Central mid"}
    d[label] = d[label].replace(short)
    sort = [short.get(x, x) for x in sort] if sort else None
    order = sort or list(d.sort_values(value, ascending=False)[label])
    d["dir"] = np.where(d[value] >= 0, "more", "less")
    d["txt"] = d[value].map(lambda v: f"{v:+.0f}%")
    lo, hi = min(0, d[value].min()), max(0, d[value].max())
    pad = max(8, (hi - lo) * 0.14)                       # room for the value labels on both sides
    x = alt.X(f"{value}:Q", title=ref_note, scale=alt.Scale(domain=[lo - (pad if lo < 0 else 0), hi + pad], nice=False),
              axis=alt.Axis(labelExpr="(datum.value > 0 ? '+' : '') + datum.value + '%'", tickCount=6))
    base = alt.Chart(d).encode(
        y=alt.Y(f"{label}:N", sort=order, title=None,
                axis=alt.Axis(labelLimit=200, ticks=False, domain=False, labelPadding=8)),
        tooltip=[alt.Tooltip(f"{label}:N", title=label.capitalize()), alt.Tooltip(f"{value}:Q", title="Effect, %", format="+.0f")])
    bars = base.mark_bar(cornerRadiusEnd=4, height={"band": 0.7}).encode(
        x=x, color=alt.Color("dir:N", scale=alt.Scale(domain=["more", "less"], range=[UP, DOWN]), legend=None))
    text = base.mark_text(fontSize=12, color=INK, dx=alt.expr(f"datum.{value} >= 0 ? 5 : -5"),
                          align=alt.expr(f"datum.{value} >= 0 ? 'left' : 'right'")).encode(x=x, text="txt:N")
    rule = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color=INK, strokeWidth=1).encode(x="x:Q")
    return theme(alt.layer(bars, text, rule).properties(height=alt.Step(26)))


# ---------------------------------------------------------------- header
ck, fx = market["checks"], market["effects"]
pooled = {r["method"]: r for r in ck["pooled"]}
mine, told, tmv = pooled["My price"], pooled["My price, buyer known"], pooled["Transfermarkt value at the move"]
st.markdown("<h1>What would he cost?</h1>", unsafe_allow_html=True)
st.markdown(
    f"<div class='lede'>A fair transfer price for {len(players):,} players in {players['league'].nunique()} leagues, "
    f"learned from {market['moves']:,} fees clubs actually paid: what a player like him is usually sold for, today. "
    f"Every price comes with a range, and I show how often the range was right.</div>"
    f"<div class='small'>Everything I'd build for you, I've already built in public. This is the price part of a "
    f"<a href='{SITE}'>Second opinion</a>.</div>", unsafe_allow_html=True)
st.write("")

tab_price, tab_market, tab_check, tab_method = st.tabs(
    ["Price a player", "What moves a fee", "How often it's right", "Method and limits"])
ROLES = ["Goalkeeper", "Centre-back", "Full-back / wing-back", "Central midfielder", "Attacking mid / winger", "Striker"]

# ---------------------------------------------------------------- 1. price a player
with tab_price:
    q = st.text_input("Find a player or team", placeholder="e.g. Yildiz, Coventry")
    with st.expander("Filters"):
        f1, f2 = st.columns(2)
        leagues = f1.multiselect("League", sorted(players["league"].unique()))
        roles = f2.multiselect("Role", ROLES)
        f3, f4 = st.columns(2)
        ages = f3.slider("Age (40 = 40 and over)", 18, 40, (18, 40))
        mins = f4.slider("Minutes this season, at least", 0, 2500, 0, step=100)
    v = players[players["minutes"] >= mins]
    if leagues:
        v = v[v["league"].isin(leagues)]
    if roles:
        v = v[v["role"].isin(roles)]
    v = v[v["age"].between(ages[0], ages[1] if ages[1] < 40 else 99)]      # 40 = 40 and over
    if q:
        ql = q.strip().lower()
        v = v[v["player"].str.lower().str.contains(ql, regex=False) | v["team"].str.lower().str.contains(ql, regex=False)]
    v = v.sort_values("price", ascending=False).reset_index(drop=True)

    if v.empty:
        st.write("No players match. Loosen the filters or check the spelling.")
    else:
        show = pd.DataFrame({          # price first: on a phone the right-hand columns scroll off
            "Player": v["player"], "Price": v["price"].map(eur),
            "80% range": [f"{eur(a)} – {eur(b)}" for a, b in zip(v["price_low"], v["price_high"])],
            "Team": v["team"], "League": v["league"], "Role": v["role"],
            "Age": v["age"].map(lambda a: f"{a:.0f}"), "Min": v["minutes"],
            "Contract": v["contract"].map(lambda c: "" if pd.isna(c) else f"{int(c)}")})
        st.caption(f"{len(v):,} player{'s' if len(v) != 1 else ''} · sorted by price · tap a row for his card")
        ev = st.dataframe(show.head(400), hide_index=True, width="stretch", height=min(360, 38 + 35 * min(len(v), 400)),
                          on_select="rerun", selection_mode="single-row",
                          column_config={"Min": st.column_config.NumberColumn("Min", help="Minutes played this season", format="%d"),
                                         "Contract": st.column_config.TextColumn("Contract", help="The year his contract ends, as read on his Wikipedia page. Empty: not found there.")})
        sel = ev.selection.rows if ev and hasattr(ev, "selection") else []
        idx = sel[0] if sel else (0 if len(v) == 1 or q else None)
        if idx is not None:
            r = v.iloc[idx]
            if pd.notna(r["contract"]):
                contract = f"Contract until {int(r['contract'])}, as read on his Wikipedia page."
            else:
                contract = "Contract: not found on his Wikipedia page, so the price assumes a usual one. If it ends within 18 months, expect less."
            flags = ""
            if r["few"]:
                flags += "<div class='note'><b>Few minutes this season.</b> Priced with last season's games too: read it as a first look.</div>"
            if r["unknown"]:
                flags += "<div class='note'><b>No page found for him.</b> How well known he is counts in the price, and here it is a guess.</div>"
            st.markdown(f"""
<div class='price-card'>
  <div class='who'>{r['player']} · {r['team']} · {r['league']} · {r['role']} · {r['age']:.0f} · {r['minutes']:,} min this season</div>
  <div class='big'>{eur(r['price'])}</div>
  <div class='rng'>Eight fees in ten for players like him fall between {eur(r['price_low'])} and {eur(r['price_high'])}; half of them between {eur(r['half_low'])} and {eur(r['half_high'])}.</div>
  <div class='rng'>{contract}</div>
  {flags}
  <div class='note'>What clubs have paid for players like him: same age, role, level in the role, minutes, club, league,
  contract and name. It is the price if he were sold today, not the price his club would ask: offers turned down are in no data.</div>
</div>""", unsafe_allow_html=True)
            band = pd.DataFrame([{"what": "Half of the fees", "lo": r["half_low"], "hi": r["half_high"], "mid": r["price"]},
                                 {"what": "Eight fees in ten", "lo": r["price_low"], "hi": r["price_high"], "mid": r["price"]}])
            lo_dom, hi_dom = max(0.02, r["price_low"] * 0.8), r["price_high"] * 1.2
            ticks = [t for t in [0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 25, 50, 100, 250, 500] if lo_dom <= t <= hi_dom]
            rows_ = ["Half of the fees", "Eight fees in ten"]
            yax = alt.Y("what:N", title=None, sort=rows_, axis=alt.Axis(ticks=False, domain=False, labelPadding=8, labelFontSize=13, labelColor=INK))
            rng = alt.Chart(band).mark_rule(strokeWidth=10, strokeCap="round").encode(
                y=yax, x=alt.X("lo:Q", scale=alt.Scale(type="log", domain=[lo_dom, hi_dom], nice=False), title="€ million (log scale)",
                               axis=alt.Axis(grid=False, values=ticks,
                                             labelExpr="datum.value >= 1 ? '€' + datum.value + 'm' : '€' + datum.value * 1000 + 'k'")),
                x2="hi:Q", color=alt.Color("what:N", scale=alt.Scale(domain=rows_, range=[UP, NEUTRAL]), legend=None),
                tooltip=[alt.Tooltip("what:N", title=""), alt.Tooltip("lo:Q", title="From, €m", format=".1f"),
                         alt.Tooltip("mid:Q", title="Price, €m", format=".1f"), alt.Tooltip("hi:Q", title="To, €m", format=".1f")])
            mid = alt.Chart(band).mark_point(filled=True, size=160, color=INK, stroke=CARD, strokeWidth=2).encode(y=alt.Y("what:N", sort=rows_), x="mid:Q")
            st.altair_chart(theme(alt.layer(rng, mid), height=110), width="stretch", theme=None)

            # players priced like him: same role, similar age, other leagues, nearest price
            like = players[(players["role"] == r["role"]) & (players["league"] != r["league"]) & (players["age"].sub(r["age"]).abs() <= 2)
                           & (players["few"] == 0)].copy()
            if len(like):
                like["gap"] = (np.log(like["price"]) - np.log(r["price"])).abs()
                like = like.nsmallest(5, "gap")
                st.markdown("**Priced like him in other leagues** · same role, within two years of his age")
                st.dataframe(pd.DataFrame({"Player": like["player"], "Price": like["price"].map(eur), "League": like["league"],
                                           "Team": like["team"], "Age": like["age"].map(lambda a: f"{a:.0f}")}),
                             hide_index=True, width="stretch")
    st.markdown(f"<div class='small'>Prices of {pd.Timestamp(market['priced_on']).strftime('%-d %B %Y')}. "
                f"{market['few']:,} players have few minutes this season and {market['contract_read']}% have a contract I could read: "
                f"both are marked. Are you one of these players? <a href='{PRIVACY}#players'>What I use and how to object</a>.</div>", unsafe_allow_html=True)

# ---------------------------------------------------------------- 2. what moves a fee
with tab_market:
    st.markdown(f"Same player, one thing changed. Each number is how much the price moves, from {market['moves']:,} permanent "
                f"transfers with a reported fee (to {pd.Timestamp(market['trained_until']).strftime('%B %Y')}). Recent deals count more, "
                f"so this is today's market.")

    st.subheader("Age")
    ac = pd.DataFrame(fx["age"])
    order = list(dict.fromkeys(ac["group"]))
    at = lambda g, a: float(ac[(ac["group"] == g) & (ac["age"] == a)]["pct"].iloc[0])
    st.markdown(f"The largest effect of all. The lines compare the price with the same player at 25.\n\n"
                f"- At 20, a player priced about €10m at 25 costs **{at(order[1], 20):+.0f}%**; one priced about €40m, **{at(order[2], 20):+.0f}%**. "
                f"Youth is paid most on the cheaper players.\n"
                f"- At 30: **{at(order[1], 30):+.0f}%**. At 33: **{at(order[1], 33):+.0f}%**. The fall is steeper after 30.")
    line = alt.Chart(ac).mark_line(strokeWidth=2).encode(
        x=alt.X("age:Q", title="age", scale=alt.Scale(domain=[18, 34]), axis=alt.Axis(values=list(range(18, 35, 2)), format="d")),
        y=alt.Y("pct:Q", title="price vs the same player at 25", axis=alt.Axis(labelExpr="(datum.value > 0 ? '+' : '') + datum.value + '%'")),
        color=alt.Color("group:N", sort=order, scale=alt.Scale(domain=order, range=[UP, DOWN, THIRD]), title=None),
        tooltip=[alt.Tooltip("group:N", title=""), alt.Tooltip("age:Q", title="Age"),
                 alt.Tooltip("pct:Q", title="Price vs at 25, %", format="+.0f")])
    st.altair_chart(theme(alt.layer(line, alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=INK, strokeDash=[3, 3]).encode(y="y:Q")),
                          height=280), width="stretch", theme=None)

    st.subheader("Years left on the contract")
    ct = pd.DataFrame(fx["contract"])
    cv = dict(zip(ct["years"], ct["pct"]))
    ct["years left"] = ct["years"].map(lambda y: "6 months" if y == .5 else ("1 year" if y == 1 else f"{y:g} years"))
    st.markdown(f"Against three years left. With one year the same player goes for **{cv[1.0]:+.0f}%**, with six months for "
                f"**{cv[0.5]:+.0f}%**. Between three and four years it barely matters. I read the end of the contract on the player's Wikipedia "
                f"page: found for {market['contract_read']}% of the players, the others are priced as if it were a usual one.")
    st.altair_chart(effect_bars(ct, "years left", sort=list(ct["years left"]), ref_note="vs three years left"), width="stretch", theme=None)

    st.subheader("Where he's sold from")
    sl = {r["league"]: r["pct"] for r in fx["sellers"]}
    top, low = max(sl, key=sl.get), min(sl, key=sl.get)
    st.markdown(f"A player of the same level in his role, the same age and the same place in his team does not sell for the same "
                f"fee everywhere. Each bar compares the price with the same player sold by a Serie A club: from the {top} "
                f"**{sl[top]:+.0f}%**, from {low} **{sl[low]:+.0f}%**.")
    st.markdown("<div class='small'>This is the league's strength and its market together: who watches it, who buys from it and "
                "how much they can pay.</div>", unsafe_allow_html=True)
    st.altair_chart(effect_bars(pd.DataFrame(fx["sellers"]), "league", ref_note="vs a Serie A seller"), width="stretch", theme=None)

    bu = fx["buyer"]
    st.subheader("Who buys")
    st.markdown(f"Premier League clubs make {bu['share_deals']}% of the deals and spend {bu['share_money']}% of the money in summer "
                f"windows; {bu['big_fees_pl']} of the {bu['big_fees']} fees of €60m or more were theirs. Two things are behind it:\n\n"
                f"- **Money.** A buyer twice as rich (its record signing and its wage bill) pays **{bu['money_doubled']:+.0f}%** for the same player.\n"
                f"- **The league itself.** A Premier League club pays **{bu['pl_same_money']:+.0f}%** more than a club with the same money elsewhere.\n\n"
                f"The price on a player's card does not know who buys: it weighs every real club by how likely it is to be the "
                f"buyer. On past deals, fees paid by Premier League clubs came out at {ck['pl_buyer_ratio']:.2f} times that price, "
                f"everyone else's at {ck['other_buyer_ratio']:.2f}.")

    st.subheader("How well known he is")
    kn = pd.DataFrame(fx["known"])
    kn["page views"] = kn["times"].map(lambda t: f"{t} times the views")
    st.markdown(f"Two players with the same numbers are not paid the same if one of them is a name. I measure it with the views of "
                f"his Wikipedia page in a usual month: twice the views, **{kn['pct'].iloc[0]:+.0f}%**.")
    st.altair_chart(effect_bars(kn, "page views", sort=list(kn["page views"]), ref_note="vs the same player, less known"), width="stretch", theme=None)

    st.subheader("What he does on the pitch")
    mn, sg = {r["share"]: r["pct"] for r in fx["minutes"]}, {r["place"]: r["pct"] for r in fx["standing"]}
    st.markdown(f"Most of a price comes from age, league and club. What he does on the pitch decides where he sits among players "
                f"like him: one clearly better in his role (one standard deviation of my rating) costs "
                f"**{fx['level']['better']:+.0f}%**, and **{fx['level']['better_first']:+.0f}%** when that also moves him up in his squad. "
                f"Playing counts as much as playing well:\n\n"
                f"- **Minutes.** Playing 20% of his team's minutes instead of 60%: **{mn[0.2]:+.0f}%**. Playing 95%: **{mn[0.95]:+.0f}%**.\n"
                f"- **Place in the squad.** Among the least important players of his team instead of the middle: **{sg[0.1]:+.0f}%**. "
                f"Among the most important: **{sg[0.9]:+.0f}%**.")

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Role")
        st.markdown("Against a striker, all else equal.")
        st.altair_chart(effect_bars(pd.DataFrame(fx["roles"]), "role", ref_note="vs a striker"), width="stretch", theme=None)
    with c2:
        st.subheader("Football inflation")
        yr = pd.DataFrame(fx["years"])
        yr["market year"] = yr["year"].astype(str)
        st.markdown(f"The same player in earlier years, against {yr['year'].max()}.")
        st.altair_chart(effect_bars(yr, "market year", sort=list(yr["market year"]), ref_note=f"vs {yr['year'].max()}"), width="stretch", theme=None)

    st.subheader("Summer or winter")
    st.markdown(f"The same player fetches **{fx['summer']:+.0f}%** in a summer window against a winter one. "
                f"Each player is priced with his league's usual mix of the two. Most winter deals the model learns from are in Brazil and MLS, "
                f"before their season starts.\n\n"
                f"In January the price is a weaker guide: on the 265 January deals of 2025 and 2026 the typical miss was 88%, against 55% in summer.")

# ---------------------------------------------------------------- 3. how often it's right
with tab_check:
    ten = ck["ten_million"]
    st.markdown(f"Every transfer window since summer 2024, priced by a model that had only seen the deals before it, then checked "
                f"against the fee that was paid: {ck['rows']:,} fees. The model is not told who bought him, as on a player's card.")
    t1, t2, t3 = st.columns(3)
    t1.markdown(f"<div class='tile'><div class='v'>{ck['inside80']}%</div>"
                f"<div class='l'>of real fees inside my 80% range, and {ck['inside50']}% inside the 50% one. The ranges are honest.</div></div>",
                unsafe_allow_html=True)
    t2.markdown(f"<div class='tile'><div class='v'>{mine['miss']:.0f}%</div>"
                f"<div class='l'>typical miss on a single fee (median). On a €10m price, half of the real fees fell between "
                f"{eur(ten['q25'])} and {eur(ten['q75'])}.</div></div>", unsafe_allow_html=True)
    t3.markdown(f"<div class='tile'><div class='v'>{told['miss']:.0f}%</div>"
                f"<div class='l'>typical miss when I know who is buying: the number for a club that asks what it should pay.</div></div>",
                unsafe_allow_html=True)
    st.write("")
    w = pd.DataFrame(ck["windows"])
    w = w[w["method"] != "My old model"]
    order_m = ["My price", "My price, buyer known", "Transfermarkt value at the move"]
    order_w = list(dict.fromkeys(w["window"]))
    chart = alt.Chart(w).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("window:N", sort=order_w, title=None, axis=alt.Axis(labelAngle=0, ticks=False)),
        xOffset=alt.XOffset("method:N", sort=order_m),
        y=alt.Y("miss:Q", title="typical miss (median, %)"),
        color=alt.Color("method:N", sort=order_m, scale=alt.Scale(domain=order_m, range=[UP, THIRD, DOWN]), title=None),
        tooltip=[alt.Tooltip("window:N", title="Window"), alt.Tooltip("method:N", title=""),
                 alt.Tooltip("miss:Q", title="Typical miss, %", format=".0f"), alt.Tooltip("moves:Q", title="Fees")])
    st.altair_chart(theme(chart, height=280), width="stretch", theme=None)
    ww = w.pivot(index="window", columns="method", values="miss").reindex(order_w)
    n_win = int((ww["My price"] < ww["Transfermarkt value at the move"]).sum())
    old = pooled.get("My old model")
    st.markdown(f"""
**Where I lose, said plainly.** Over all fees, Transfermarkt's value at the time of the move misses less than my price
({tmv['miss']:.0f}% against {mine['miss']:.0f}%); my price was closer in {n_win} of the {len(ww)} windows. Their value moves with the
news around a player. When I know the buyer too, the
two miss about the same ({told['miss']:.1f}% for my price, {tmv['miss']:.1f}% for their value).
""" + (f"""
The model before this one, which learned from market values, missed by {old['miss']:.0f}% on the same fees.
""" if old else ""))

    st.subheader("Where my price wins, and where it doesn't")
    wh = pd.DataFrame(ck["where"])
    seg = wh[wh["group"] != "All"]              # the sentence is read from the table, never typed
    lab = lambda r: ({"My price": "prices ", "Age": "ages "}.get(r["group"], "") + (r["segment"].lower() + "s" if r["group"] == "Role" else r["segment"]))
    wins = [lab(r) for _, r in seg.iterrows() if r["mine"] < r["tm"]]
    join = lambda xs: ", ".join(xs[:-1]) + " and " + xs[-1] if len(xs) > 1 else "".join(xs)
    where_txt = (f"Not knowing the buyer, my price misses less than Transfermarkt's value on {join(wins)}; their value misses less "
                 f"on everything else." if wins else "Not knowing the buyer, Transfermarkt's value misses less than my price in every group.")
    st.markdown("The same test, split by the kind of deal. Each column is a typical miss: lower is better. " + where_txt)
    best = wh[["mine", "tm"]].idxmin(axis=1).map({"mine": "My price", "tm": "Transfermarkt"})
    st.dataframe(pd.DataFrame({
        "Deals": np.where(wh["group"].isin(["All", "Role"]), wh["segment"], wh["group"] + ": " + wh["segment"]),
        "Fees": wh["moves"], "My price": wh["mine"].map(lambda x: f"{x:.0f}%"), "Transfermarkt": wh["tm"].map(lambda x: f"{x:.0f}%"),
        "Lower miss": best, "My price, buyer known": wh["told"].map(lambda x: f"{x:.0f}%")}),
        hide_index=True, width="stretch", height=38 + 35 * len(wh))
    st.markdown(f"If you think a number here is wrong, [tell me]({SITE}).")

# ---------------------------------------------------------------- 4. method and limits
with tab_method:
    st.markdown(f"""
**One model, trained on fees.** {market['moves']:,} permanent transfers with a reported fee (loans made permanent included), from 2020 to
{pd.Timestamp(market['trained_until']).strftime('%B %Y')}. For each one the model sees the player and the two clubs as they
were before the deal, and learns what was paid. Recent deals weigh more.

**What it looks at.**
- **The player.** Age; his level in his role, from my own event-data models; the share of his team's minutes he plays and
  his place among his team-mates; his role; how well known he is (the views of his Wikipedia page in a usual month); the
  years left on his contract, where his page says them.
- **The club that sells.** Its strength and its league's (my team ratings), its record sale, its wage bill.
- **The club that buys.** Its record signing and its wage bill, and whether it plays in the Premier League. On a player's
  card nobody knows the buyer: every club that buys is given a chance of being the one, from what clubs like it have
  bought before, and the price is the mix.
- **The market.** Its level year by year, and summer against winter.

**The ranges** come from the model's own past misses at prices like his: eight real fees in ten fell inside the wide one
({ck['inside80']}% measured), half inside the narrow one ({ck['inside50']}%).

**What changed in December 2026.** Until then this app had two steps: a *worth* learned from public market values, then a
fee, with two prices per player (a Premier League buyer, anyone else). The model is now one step and learns from fees
only: no market value goes into it, and there is one price. I changed it because the two-step model could not be kept up
to date without those values, and because on the same fees it misses less ({mine['miss']:.0f}% against
{pooled['My old model']['miss']:.0f}%). The Premier League effect is still there, inside the price: see "Who buys".

**What the price is not.**
- **Not what his club would ask.** It is what players like him were sold for. A club that does not want to sell a key
  player asks for more, and offers turned down are in no data: look at the top of the range.
- **Not the price to a given club.** Knowing the buyer changes it, and cuts the typical miss from {mine['miss']:.0f}% to
  {told['miss']:.0f}%. On paid work I price the player for the club that asks.

**What it can't see.**
- **Contracts it could not read.** Found for {market['contract_read']}% of the players. Where the page is behind (a renewal not
  written yet), the price is too low; where the page says nothing and he is in his last year, too high.
- **Add-ons, sell-on clauses, release clauses**, and how badly a club needs to sell.
- **Undisclosed fees, free transfers and loans**: no fee to learn from. In leagues where only the larger deals are
  reported, cheap players come out low: sales from Brazil that I priced under €5m were paid {ck['brazil_cheap']:.1f} times my price.
- **A name ahead of the football.** A young player everyone talks about is priced like one, even on few games: the market
  does pay for that.
- **Few minutes this season** ({market['few']:,} players, marked on their card): priced with last season's games too.
- **January.** Deals made in mid-season are harder to price: see "Summer or winter".
- **Injuries, character, the agent.** That's what video and a phone call are for.
- **Defenders and goalkeepers**: event data sees less of what they do. I say so every time.

**Data.** Player numbers come from my own models on event data. Fees are the ones reported in the press and on
Transfermarkt; wage bills are public estimates; page views and contract years come from Wikipedia. Nothing here
republishes anyone's data: the prices are my model's. Players under 18 are left out. What I use about a player, and how he
can object: [privacy]({PRIVACY}#players). On paid work I can run the same pipeline on your licensed data.

Built with Python and Streamlit; AI helped me build and edit it, as usual, to be fair.
""")

# ---------------------------------------------------------------- footer
st.markdown(f"""
<div class='cta'>
<b>Looking at a player right now?</b> Send me the name and the league in two lines. A
<a href='{SITE}'>Second opinion</a> gives you the price for your club, the role he actually plays, how his league move has
gone for others, the video checks to run and a sign / monitor / pass verdict, with the limits stated.
<br><br>Not buying yet? <a href='{NEWSLETTER}'>The Cutback</a> publishes this kind of work in full, misses included.
</div>
<div class='small' style='margin-top:10px'>Davide Gualano · Turin · VAT no. (P.IVA) 13302000016 ·
<a href='mailto:davide@davidegualano.com'>davide@davidegualano.com</a> · <a href='{SITE}'>davidegualano.com</a> · <a href='{PRIVACY}'>Privacy</a></div>
"""  , unsafe_allow_html=True)
