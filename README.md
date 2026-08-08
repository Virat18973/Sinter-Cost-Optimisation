# Sinter burden optimizer — single-screen dashboard

## Run locally
    pip install -r requirements.txt
    streamlit run app.py

Opens at http://localhost:8501

## Deploy free (Streamlit Community Cloud)
1. Push this whole folder (app.py, solver.py, requirements.txt, .streamlit/config.toml) to a GitHub repo.
2. Go to share.streamlit.io -> New app -> pick the repo -> main file app.py -> Deploy.

## What's inside
- solver.py — unchanged LP logic (hard-constraint solve + two-stage quality-first slack solve),
  verified against the original notebook (Rs 6,642/t, Fe 54.0%, all specs on target on default data).
- app.py — single-screen dashboard, no page navigation:
  - Left: scrollable material list, each with an availability toggle, price, and inventory input.
  - Right: Run Optimizer button, two big stat cards (optimum cost/tonne, Fe achieved),
    burden-by-group chart, achieved-vs-target chemistry table, and a three-way switch
    (Burden & cost breakdown / Bottleneck analysis / What-if missing materials) that swaps
    only the panel below it — the page itself never navigates away.
  - .streamlit/config.toml sets the dark theme colors.
