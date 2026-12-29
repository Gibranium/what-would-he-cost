# What would he cost?

One fair transfer price per player, with its ranges, learned from real fees. Streamlit app by Davide Gualano (The Cutback).

- `app.py`: the app. Run locally with `streamlit run app.py`.
- `data/players.csv`, `data/market.json`: the only data the app reads. The site's price lookup (davidegualano.com) reads
  `data/players.csv` from this repo too: push the site's `script.js` together with a change of its columns.
- `build_data.py`: rebuilds both files from the fee model in `../Python FTBLData/transfermarkt` (run after
  `python fee_model.py` and `python fee_model.py oggi`). Not needed on the server.

Left out by `build_data.py`: players under 18, and those listed in `../Python FTBLData/transfermarkt/excluded_players.csv`
(`player_id, note`; players who asked not to be shown: private, never in this repo). The privacy notice is on the site:
davidegualano.com/privacy.html.

What is published, on purpose: only my model's outputs (a price and its ranges per player) and aggregate effects and
test results. No third-party values or ids, no event data, no fee of a single deal. The year a contract ends is the one
read on the player's Wikipedia page.
