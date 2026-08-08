import streamlit as st
import pandas as pd

from solver import (
    get_default_chemistry, DEFAULT_PRICES, DEFAULT_INV, DEFAULT_TARGETS,
    solve_blend, solve_blend_quality_first,
)

st.set_page_config(page_title="Sinter Burden Optimizer", layout="wide", initial_sidebar_state="collapsed")

GROUP_COLORS = {"Iron_ore": "#4F8EDB", "Recycle": "#9B7BE0", "Flux": "#4FBF7B", "Fuel": "#E0925A"}

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    .block-container { padding-top: 1.2rem; padding-bottom: 1rem; max-width: 100%; }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #141A24; border-radius: 12px; border: 1px solid #232B38;
    }
    .section-label {
        font-size: 11px; letter-spacing: 1.5px; color: #7C8798; font-weight: 600;
        text-transform: uppercase; margin-bottom: 6px;
    }
    .big-metric-label { font-size: 12px; color: #8A93A3; letter-spacing: 0.5px; text-transform: uppercase; }
    .big-metric-value { font-size: 34px; font-weight: 700; color: #F0F3F7; line-height: 1.1; }
    .big-metric-unit { font-size: 13px; color: #8A93A3; }
    .status-ok {
        background-color: #123420; color: #4FBF7B; border: 1px solid #235036;
        padding: 8px 16px; border-radius: 8px; font-weight: 600; font-size: 13px; display: inline-block;
    }
    .status-warn {
        background-color: #3A2A10; color: #E0A64F; border: 1px solid #5A431C;
        padding: 8px 16px; border-radius: 8px; font-weight: 600; font-size: 13px; display: inline-block;
    }
    .status-bad {
        background-color: #3A1414; color: #E06A6A; border: 1px solid #5A2020;
        padding: 8px 16px; border-radius: 8px; font-weight: 600; font-size: 13px; display: inline-block;
    }
    .mat-name { font-weight: 600; font-size: 13.5px; color: #E6EDF3; }
    .mat-group { font-size: 11px; color: #7C8798; }
    .kpi-ok { color: #4FBF7B; }
    .kpi-bad { color: #E0925A; }
    div[data-testid="stMetricValue"] { font-size: 20px; }
    hr { margin: 0.6rem 0; border-color: #232B38; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
def init_state():
    if "chem_df" not in st.session_state:
        st.session_state.chem_df = get_default_chemistry()
    if "prices" not in st.session_state:
        st.session_state.prices = dict(DEFAULT_PRICES)
    if "inventory" not in st.session_state:
        st.session_state.inventory = dict(DEFAULT_INV)
    if "available" not in st.session_state:
        st.session_state.available = {m: True for m in st.session_state.chem_df.index}
    if "targets" not in st.session_state:
        st.session_state.targets = dict(DEFAULT_TARGETS)
    if "view" not in st.session_state:
        st.session_state.view = "Burden & cost breakdown"
    if "result" not in st.session_state:
        st.session_state.result = None


def build_commercial_df():
    df = st.session_state.chem_df.copy()
    for mat in df.index:
        df.loc[mat, "Price_Rs_t"] = st.session_state.prices.get(mat, 0)
        if st.session_state.available.get(mat, True):
            df.loc[mat, "Inventory_tonnes"] = st.session_state.inventory.get(mat, 0)
        else:
            df.loc[mat, "Inventory_tonnes"] = 0
    for mat in df[df["Group"] == "Recycle"].index:
        fixed = df.loc[mat, "Tech_Min"]
        df.loc[mat, "Tech_Min"] = fixed
        df.loc[mat, "Tech_Max"] = fixed
    return df


def run_optimizer():
    df = build_commercial_df()
    targets = st.session_state.targets
    all_available = all(
        df.loc[m, "Inventory_tonnes"] > 0 or df.loc[m, "Group"] == "Recycle" for m in df.index
    )
    if all_available:
        status, blend, cost, achieved = solve_blend(df, 1000, targets)
        if status == "Optimal":
            st.session_state.result = dict(
                status=status, blend=blend, cost=cost, achieved=achieved,
                mode="hard", note="Quality OK — all materials available", df=df,
            )
            return
    status, blend, cost, achieved, note, viol = solve_blend_quality_first(df, 1000, targets)
    st.session_state.result = dict(
        status=status, blend=blend, cost=cost, achieved=achieved,
        mode="quality_first", note=note, df=df, viol=viol,
    )


init_state()
if st.session_state.result is None:
    run_optimizer()

r = st.session_state.result

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
h1, h2 = st.columns([3, 2])
with h1:
    st.markdown("### SINTER BURDEN OPTIMIZER")
    st.caption("Live LP solve · PuLP / CBC · Target 1000 kg/t sinter")
with h2:
    st.write("")
    if r["status"] == "Optimal":
        if r["mode"] == "hard":
            st.markdown('<span class="status-ok">● QUALITY OK — ALL MATERIALS AVAILABLE</span>', unsafe_allow_html=True)
        elif not r.get("viol"):
            st.markdown('<span class="status-warn">● QUALITY HELD — MATERIAL SHORTAGE, COST ADJUSTED</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="status-bad">● QUALITY GAP — CANNOT FULLY HIT SPEC</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="status-bad">● CANNOT PRODUCE — INFEASIBLE</span>', unsafe_allow_html=True)

st.write("")
left, right = st.columns([1, 1.7], gap="medium")

# ---------------------------------------------------------------------------
# LEFT: material selection & pricing
# ---------------------------------------------------------------------------
with left:
    st.markdown('<div class="section-label">RAW MATERIALS — TOGGLE IF OUT OF STOCK</div>', unsafe_allow_html=True)
    with st.container(height=560, border=True):
        for mat in st.session_state.chem_df.index:
            group = st.session_state.chem_df.loc[mat, "Group"]
            c1, c2 = st.columns([2.2, 1])
            with c1:
                dot = GROUP_COLORS.get(group, "#888")
                st.markdown(
                    f'<span style="color:{dot};font-size:16px;">●</span> '
                    f'<span class="mat-name">{mat}</span><br><span class="mat-group">{group}</span>',
                    unsafe_allow_html=True,
                )
            with c2:
                st.session_state.available[mat] = st.toggle(
                    "avail", value=st.session_state.available.get(mat, True),
                    key=f"tog_{mat}", label_visibility="collapsed",
                )
            p1, p2 = st.columns(2)
            st.session_state.prices[mat] = p1.number_input(
                "Price Rs/t", value=float(st.session_state.prices.get(mat, 0)),
                step=50.0, key=f"price_{mat}",
            )
            st.session_state.inventory[mat] = p2.number_input(
                "Inventory (t)", value=float(st.session_state.inventory.get(mat, 0)),
                step=500.0, key=f"inv_{mat}",
            )
            st.markdown("<hr/>", unsafe_allow_html=True)

    with st.expander("Quality targets"):
        t = st.session_state.targets
        tc1, tc2 = st.columns(2)
        t["Fe_min"] = tc1.number_input("Fe min (%)", value=float(t["Fe_min"]), step=0.1)
        t["SiO2_max"] = tc2.number_input("SiO2 max (%)", value=float(t["SiO2_max"]), step=0.1)
        tc3, tc4 = st.columns(2)
        t["Al2O3_max"] = tc3.number_input("Al2O3 max (%)", value=float(t["Al2O3_max"]), step=0.1)
        t["Al2O3_SiO2_max"] = tc4.number_input("Al2O3/SiO2 max", value=float(t["Al2O3_SiO2_max"]), step=0.01)
        tc5, tc6 = st.columns(2)
        t["Basicity_min"] = tc5.number_input("Basicity min", value=float(t["Basicity_min"]), step=0.05)
        t["Basicity_max"] = tc6.number_input("Basicity max", value=float(t["Basicity_max"]), step=0.05)
        tc7, tc8 = st.columns(2)
        t["MgO_min"] = tc7.number_input("MgO min (%)", value=float(t["MgO_min"]), step=0.1)
        t["MgO_max"] = tc8.number_input("MgO max (%)", value=float(t["MgO_max"]), step=0.1)
        tc9, tc10 = st.columns(2)
        t["CaO_min"] = tc9.number_input("CaO min (%)", value=float(t["CaO_min"]), step=0.1)
        t["CaO_max"] = tc10.number_input("CaO max (%)", value=float(t["CaO_max"]), step=0.1)

# ---------------------------------------------------------------------------
# RIGHT: run button, KPIs, chemistry, breakdown views
# ---------------------------------------------------------------------------
with right:
    if st.button("▶  RUN OPTIMIZER", use_container_width=True, type="primary"):
        run_optimizer()
        r = st.session_state.result

    st.write("")

    if r["status"] != "Optimal":
        st.error("Cannot produce: infeasible even for the 1000 kg mass balance with current availability. Check inventories or re-enable a material.")
    else:
        blend, cost, achieved, df = r["blend"], r["cost"], r["achieved"], r["df"]
        total_mass = sum(blend.values())
        targets = st.session_state.targets
        fe_ok = achieved["Fe"] >= targets["Fe_min"] - 0.01

        m1, m2 = st.columns(2)
        with m1:
            with st.container(border=True):
                st.markdown('<div class="big-metric-label">OPTIMUM COST / TONNE</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="big-metric-value">{cost:,.2f} <span class="big-metric-unit">Rs/t</span></div>', unsafe_allow_html=True)
        with m2:
            with st.container(border=True):
                st.markdown('<div class="big-metric-label">Fe ACHIEVED</div>', unsafe_allow_html=True)
                badge = '<span class="kpi-ok">✓ on target</span>' if fe_ok else '<span class="kpi-bad">⚠ below target</span>'
                st.markdown(f'<div class="big-metric-value">{achieved["Fe"]:.2f} <span class="big-metric-unit">%</span></div>{badge}', unsafe_allow_html=True)

        if r["mode"] == "hard":
            st.success(r["note"])
        elif not r.get("viol"):
            st.warning(r["note"])
        else:
            st.error(r["note"])

        st.write("")
        cchart, ctable = st.columns([1, 1.4], gap="medium")

        with cchart:
            st.markdown('<div class="section-label">BURDEN BY GROUP</div>', unsafe_allow_html=True)
            group_totals = {}
            for m, kg in blend.items():
                g = df.loc[m, "Group"]
                group_totals[g] = group_totals.get(g, 0) + kg
            chart_df = pd.DataFrame(
                {g: [v] for g, v in group_totals.items()}, index=["kg/t"]
            )
            st.bar_chart(
                chart_df, color=[GROUP_COLORS.get(g, "#888") for g in chart_df.columns],
                height=300, use_container_width=True,
            )

        with ctable:
            st.markdown('<div class="section-label">FINAL SINTER CHEMISTRY VS TARGET</div>', unsafe_allow_html=True)
            specs = [
                ("Fe (%)", achieved["Fe"], f"≥ {targets['Fe_min']}", achieved["Fe"] >= targets["Fe_min"] - 0.01),
                ("SiO2 (%)", achieved["SiO2"], f"≤ {targets['SiO2_max']}", achieved["SiO2"] <= targets["SiO2_max"] + 0.01),
                ("Al2O3 (%)", achieved["Al2O3"], f"≤ {targets['Al2O3_max']}", achieved["Al2O3"] <= targets["Al2O3_max"] + 0.01),
                ("Al2O3/SiO2", achieved["Al2O3/SiO2"], f"≤ {targets['Al2O3_SiO2_max']}", achieved["Al2O3/SiO2"] <= targets["Al2O3_SiO2_max"] + 0.005),
                ("Basicity", achieved["Basicity"], f"{targets['Basicity_min']} - {targets['Basicity_max']}",
                 targets["Basicity_min"] - 0.01 <= achieved["Basicity"] <= targets["Basicity_max"] + 0.01),
                ("MgO (%)", achieved["MgO"], f"{targets['MgO_min']} - {targets['MgO_max']}",
                 targets["MgO_min"] - 0.01 <= achieved["MgO"] <= targets["MgO_max"] + 0.01),
                ("CaO (%)", achieved["CaO"], f"{targets['CaO_min']} - {targets['CaO_max']}",
                 targets["CaO_min"] - 0.01 <= achieved["CaO"] <= targets["CaO_max"] + 0.01),
            ]
            kpi_df = pd.DataFrame([
                {"KPI": k, "Achieved": f"{v:.2f}" if v > 1 else f"{v:.3f}", "Target": t, "": "✅" if ok else "⚠"}
                for k, v, t, ok in specs
            ])
            st.dataframe(kpi_df, hide_index=True, use_container_width=True, height=280)

        st.write("")
        st.session_state.view = st.pills(
            "view", ["Burden & cost breakdown", "Bottleneck analysis", "What-if missing materials"],
            default=st.session_state.view, label_visibility="collapsed",
        )

        st.write("")
        if st.session_state.view == "Burden & cost breakdown":
            rows = []
            for m, kg in blend.items():
                if kg <= 0:
                    continue
                mat_cost = kg * df.loc[m, "Price_Rs_t"] / 1000
                rows.append({
                    "Material": m, "Group": df.loc[m, "Group"], "kg/t": kg,
                    "% of burden": kg / total_mass * 100 if total_mass else 0,
                    "Cost Rs/t": mat_cost,
                    "% of cost": mat_cost / cost * 100 if cost else 0,
                })
            comp_df = pd.DataFrame(rows).sort_values("% of cost", ascending=False)
            total_row = pd.DataFrame([{
                "Material": "TOTAL", "Group": "", "kg/t": total_mass, "% of burden": 100.0,
                "Cost Rs/t": cost, "% of cost": 100.0,
            }])
            comp_df = pd.concat([comp_df, total_row], ignore_index=True)
            st.dataframe(
                comp_df.style.format({
                    "kg/t": "{:.1f}", "% of burden": "{:.1f}%",
                    "Cost Rs/t": "{:.0f}", "% of cost": "{:.1f}%",
                }),
                hide_index=True, use_container_width=True,
            )

        elif st.session_state.view == "Bottleneck analysis":
            st.caption("Usage as % of technical max. Materials pinned near 100% are worth relaxing first.")
            for m in df.index:
                if df.loc[m, "Group"] in ("Fuel", "Recycle"):
                    continue
                tech_max = df.loc[m, "Tech_Max"]
                used = blend.get(m, 0)
                pct = used / tech_max if tech_max else 0
                bc1, bc2 = st.columns([1, 3])
                bc1.write(f"**{m}**  \n{used:.0f} / {tech_max:.0f} kg/t")
                bc2.progress(min(1.0, pct))

        else:  # What-if missing materials
            testable = [m for m in df.index if df.loc[m, "Group"] != "Fuel"]
            picked = st.selectbox("Material to remove", testable, label_visibility="collapsed")
            if st.button("Run what-if"):
                base_status, _, base_cost, _, _, _ = solve_blend_quality_first(df, 1000, targets)
                t_status, t_blend, t_cost, t_achieved, t_note, t_viol = solve_blend_quality_first(
                    df, 1000, targets, unavailable=[picked]
                )
                if t_status != "Optimal":
                    st.error(f"{picked} unavailable: production becomes infeasible.")
                else:
                    delta = t_cost - base_cost if base_status == "Optimal" else 0
                    pct = (delta / base_cost * 100) if base_status == "Optimal" and base_cost else 0
                    wc1, wc2, wc3 = st.columns(3)
                    wc1.metric(f"Cost without {picked}", f"Rs {t_cost:,.0f}", f"{delta:+,.0f} ({pct:+.1f}%)", delta_color="inverse")
                    wc2.metric("Fe achieved", f"{t_achieved['Fe']:.2f}%")
                    wc3.metric("Quality", "Held" if not t_viol else "Gap")
