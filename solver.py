import pandas as pd
import pulp


def get_default_chemistry():
    data = {
        "Material": [
            "MILL_SCALE", "Lloyds_HG", "DIOM_LG", "SIOM_MG", "KIOM_MG",
            "INTERNAL_FINES", "RETURN_SINTER", "FLUE_DUST",
            "DOLOMITE", "LIMESTONE", "QUICKLIME",
            "COKE_BREEZE"
        ],
        "Group": [
            "Iron_ore", "Iron_ore", "Iron_ore", "Iron_ore", "Iron_ore",
            "Recycle", "Recycle", "Recycle",
            "Flux", "Flux", "Flux",
            "Fuel"
        ],
        "Fe": [68.34, 63.52, 57.17, 59.34, 58.41, 50.0, 60.00, 47.02, 0.54, 0.88, 0.01, 0],
        "SiO2": [2.00, 3.86, 12.39, 6.92, 5.75, 6.00, 5.00, 7.07, 4.72, 4.48, 2.50, 2.8],
        "Al2O3": [2.72, 2.27, 2.93, 3.72, 5.48, 4.50, 3.00, 4.50, 0.95, 1.19, 0.61, 0],
        "CaO": [0, 0.022, 0.058, 0.256, 0.157, 1.122, 8.79, 1.10, 30.02, 48.71, 89.00, 0],
        "MgO": [0, 0.034, 0.114, 0.331, 0.018, 0.06, 1.52, 0.29, 18.75, 2.59, 1.57, 0],
        "LOI": [2.50, 2.29, 4.00, 3.45, 4.62, 3.00, 3.00, 15.00, 42.00, 40.00, 5.00, 70.00],
        "Tech_Min": [0, 0, 0, 0, 0, 30, 50, 25, 30, 0, 40, 65],
        "Tech_Max": [160, 200, 150, 150, 250, 30, 120, 25, 200, 250, 65, 75],
    }
    df = pd.DataFrame(data).set_index("Material")
    for mat in df[df["Group"] == "Recycle"].index:
        fixed_rate = df.loc[mat, "Tech_Min"]
        df.loc[mat, "Tech_Min"] = fixed_rate
        df.loc[mat, "Tech_Max"] = fixed_rate
    return df


DEFAULT_PRICES = {
    "MILL_SCALE": 7800, "Lloyds_HG": 7820, "DIOM_LG": 4600,
    "SIOM_MG": 4600, "KIOM_MG": 4900,
    "INTERNAL_FINES": 1000, "RETURN_SINTER": 5577, "FLUE_DUST": 500,
    "DOLOMITE": 1340, "LIMESTONE": 1355, "QUICKLIME": 9200,
    "COKE_BREEZE": 15022
}
DEFAULT_INV = {
    "MILL_SCALE": 2000, "Lloyds_HG": 10000, "DIOM_LG": 6000,
    "SIOM_MG": 8000, "KIOM_MG": 5000,
    "INTERNAL_FINES": 5000, "RETURN_SINTER": 5000, "FLUE_DUST": 3000,
    "DOLOMITE": 10000, "LIMESTONE": 15000, "QUICKLIME": 5000,
    "COKE_BREEZE": 9999
}

DEFAULT_TARGETS = {
    "Fe_min": 54.0,
    "SiO2_max": 5.8,
    "Al2O3_max": 4.5,
    "Al2O3_SiO2_max": 0.98,
    "Basicity_min": 1.9,
    "Basicity_max": 2.0,
    "MgO_min": 2.2,
    "MgO_max": 2.4,
    "CaO_min": 10.5,
    "CaO_max": 11.5,
}

PRIORITY = {
    "fe_short": 1_000_000,
    "basicity_low": 10_000,
    "basicity_high": 10_000,
    "alsio2_over": 100,
    "al2o3_over": 100,
    "sio2_over": 100,
    "mgo_low": 1,
    "mgo_high": 1,
    "cao_low": 100,
    "cao_high": 100,
}


def solve_blend(df, production_tonnes, targets, enforce_b4=False, b4_min=1.8, b4_max=2.0):
    bounds = {}
    for mat in df.index:
        tech_min = df.loc[mat, "Tech_Min"]
        tech_max = df.loc[mat, "Tech_Max"]
        inv = df.loc[mat, "Inventory_tonnes"]
        if inv <= 0 or tech_max == 0:
            bounds[mat] = (0, 0)
        else:
            inv_cap = (inv / production_tonnes) * 1000
            eff_max = min(tech_max, inv_cap)
            bounds[mat] = (tech_min, eff_max)

    all_materials = list(df.index)
    OUT = 1000

    prob = pulp.LpProblem("Sinter_Burden_Opt", pulp.LpMinimize)
    x = {m: pulp.LpVariable(f"x_{m}", lowBound=bounds[m][0], upBound=bounds[m][1]) for m in df.index}
    prob += pulp.lpSum(x[m] * df.loc[m, "Price_Rs_t"] / 1000 for m in x), "Total_Cost"

    non_fuel = [m for m in x if df.loc[m, "Group"] != "Fuel"]
    mass = pulp.lpSum(x[m] * (1 - df.loc[m, "LOI"] / 100) for m in non_fuel)
    prob += mass >= OUT - 2, "Mass_Balance_Lower"
    prob += mass <= OUT + 2, "Mass_Balance_Upper"

    Fe_sum = pulp.lpSum(x[m] * df.loc[m, "Fe"] / 100 for m in x)
    SiO2_sum = pulp.lpSum(x[m] * df.loc[m, "SiO2"] / 100 for m in x)
    Al2O3_sum = pulp.lpSum(x[m] * df.loc[m, "Al2O3"] / 100 for m in x)
    CaO_sum = pulp.lpSum(x[m] * df.loc[m, "CaO"] / 100 for m in x)
    MgO_sum = pulp.lpSum(x[m] * df.loc[m, "MgO"] / 100 for m in x)

    prob += Fe_sum >= targets["Fe_min"] * OUT / 100, "Fe_min"
    prob += SiO2_sum <= targets["SiO2_max"] * OUT / 100, "SiO2_max"
    prob += Al2O3_sum <= targets["Al2O3_max"] * OUT / 100, "Al2O3_max"
    prob += Al2O3_sum - targets["Al2O3_SiO2_max"] * SiO2_sum <= 0, "Al2O3_SiO2_max"
    prob += CaO_sum - targets["Basicity_min"] * SiO2_sum >= 0, "Basicity_min"
    prob += CaO_sum - targets["Basicity_max"] * SiO2_sum <= 0, "Basicity_max"
    prob += MgO_sum >= targets["MgO_min"] * OUT / 100, "MgO_min"
    prob += MgO_sum <= targets["MgO_max"] * OUT / 100, "MgO_max"
    prob += CaO_sum >= targets["CaO_min"] * OUT / 100, "CaO_min"
    prob += CaO_sum <= targets["CaO_max"] * OUT / 100, "CaO_max"

    if enforce_b4:
        prob += (CaO_sum + MgO_sum) - b4_min * (SiO2_sum + Al2O3_sum) >= 0, "B4_min"
        prob += (CaO_sum + MgO_sum) - b4_max * (SiO2_sum + Al2O3_sum) <= 0, "B4_max"

    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        return status, None, None, None

    blend = {m: round(x[m].value(), 2) for m in x}
    total_cost = pulp.value(prob.objective)
    achieved = {
        "Fe": Fe_sum.value() / OUT * 100,
        "SiO2": SiO2_sum.value() / OUT * 100,
        "Al2O3": Al2O3_sum.value() / OUT * 100,
        "CaO": CaO_sum.value() / OUT * 100,
        "MgO": MgO_sum.value() / OUT * 100,
    }
    if achieved["SiO2"] > 0:
        achieved["Basicity"] = achieved["CaO"] / achieved["SiO2"]
        achieved["Al2O3/SiO2"] = achieved["Al2O3"] / achieved["SiO2"]
        achieved["B4"] = (achieved["CaO"] + achieved["MgO"]) / (achieved["SiO2"] + achieved["Al2O3"])
    else:
        achieved["Basicity"] = 0
        achieved["Al2O3/SiO2"] = 0
        achieved["B4"] = 0
    return status, blend, total_cost, achieved


def _build_common_lp(df, production_tonnes, targets, unavailable, enforce_b4, b4_min, b4_max):
    df = df.copy()
    for mat in (unavailable or []):
        if mat in df.index:
            df.loc[mat, "Tech_Min"] = 0
            df.loc[mat, "Tech_Max"] = 0

    bounds = {}
    for mat in df.index:
        tech_min, tech_max = df.loc[mat, "Tech_Min"], df.loc[mat, "Tech_Max"]
        inv = df.loc[mat, "Inventory_tonnes"]
        if inv <= 0 or tech_max == 0:
            bounds[mat] = (0, 0)
        else:
            inv_cap = (inv / production_tonnes) * 1000
            bounds[mat] = (tech_min, min(tech_max, inv_cap))

    OUT = 1000
    x = {m: pulp.LpVariable(f"x_{m}", lowBound=bounds[m][0], upBound=bounds[m][1]) for m in df.index}
    s = {k: pulp.LpVariable(f"slack_{k}", lowBound=0) for k in PRIORITY}

    non_fuel = [m for m in x if df.loc[m, "Group"] != "Fuel"]
    mass = pulp.lpSum(x[m] * (1 - df.loc[m, "LOI"] / 100) for m in non_fuel)

    Fe = pulp.lpSum(x[m] * df.loc[m, "Fe"] / 100 for m in x)
    SiO2 = pulp.lpSum(x[m] * df.loc[m, "SiO2"] / 100 for m in x)
    Al2O3 = pulp.lpSum(x[m] * df.loc[m, "Al2O3"] / 100 for m in x)
    CaO = pulp.lpSum(x[m] * df.loc[m, "CaO"] / 100 for m in x)
    MgO = pulp.lpSum(x[m] * df.loc[m, "MgO"] / 100 for m in x)

    def add_quality_constraints(prob):
        prob += mass >= OUT - 2, "Mass_Lower"
        prob += mass <= OUT + 2, "Mass_Upper"
        prob += Fe + s["fe_short"] >= targets["Fe_min"] * OUT / 100, "Fe_min"
        prob += SiO2 - s["sio2_over"] <= targets["SiO2_max"] * OUT / 100, "SiO2_max"
        prob += Al2O3 - s["al2o3_over"] <= targets["Al2O3_max"] * OUT / 100, "Al2O3_max"
        prob += Al2O3 - targets["Al2O3_SiO2_max"] * SiO2 - s["alsio2_over"] <= 0, "AlSiO2_max"
        prob += CaO - targets["Basicity_min"] * SiO2 + s["basicity_low"] >= 0, "Basicity_min"
        prob += CaO - targets["Basicity_max"] * SiO2 - s["basicity_high"] <= 0, "Basicity_max"
        prob += MgO + s["mgo_low"] >= targets["MgO_min"] * OUT / 100, "MgO_min"
        prob += MgO - s["mgo_high"] <= targets["MgO_max"] * OUT / 100, "MgO_max"
        prob += CaO + s["cao_low"] >= targets["CaO_min"] * OUT / 100, "CaO_min"
        prob += CaO - s["cao_high"] <= targets["CaO_max"] * OUT / 100, "CaO_max"
        if enforce_b4:
            prob += (CaO + MgO) - b4_min * (SiO2 + Al2O3) >= -1000, "B4_min_soft"
            prob += (CaO + MgO) - b4_max * (SiO2 + Al2O3) <= 1000, "B4_max_soft"

    return df, x, s, OUT, Fe, SiO2, Al2O3, CaO, MgO, add_quality_constraints


def solve_blend_quality_first(df, production_tonnes, targets, unavailable=None,
                               enforce_b4=False, b4_min=1.8, b4_max=2.0):
    df_, x, s, OUT, Fe, SiO2, Al2O3, CaO, MgO, add_qc = _build_common_lp(
        df, production_tonnes, targets, unavailable, enforce_b4, b4_min, b4_max)

    prob1 = pulp.LpProblem("Step1_Quality_Check", pulp.LpMinimize)
    prob1 += pulp.lpSum(s[k] * PRIORITY[k] for k in s), "Minimize_Quality_Gap"
    add_qc(prob1)
    prob1.solve(pulp.PULP_CBC_CMD(msg=0))

    if pulp.LpStatus[prob1.status] != "Optimal":
        return "Infeasible", None, None, None, "Cannot hit 1000kg mass balance.", {}

    locked_slack = {k: s[k].value() for k in s}
    violations = {k: round(v, 3) for k, v in locked_slack.items() if v > 0.01}

    df2, x2, s2, OUT2, Fe2, SiO2_2, Al2O3_2, CaO2, MgO2, add_qc2 = _build_common_lp(
        df, production_tonnes, targets, unavailable, enforce_b4, b4_min, b4_max)

    prob2 = pulp.LpProblem("Step2_Cheapest_At_That_Quality", pulp.LpMinimize)
    prob2 += pulp.lpSum(x2[m] * df2.loc[m, "Price_Rs_t"] / 1000 for m in x2), "Total_Cost"
    add_qc2(prob2)
    for k in s2:
        prob2 += s2[k] <= locked_slack[k] + 0.01, f"Lock_{k}"

    prob2.solve(pulp.PULP_CBC_CMD(msg=0))
    if pulp.LpStatus[prob2.status] != "Optimal":
        return "Infeasible", None, None, None, "Solver mismatch.", violations

    blend = {m: round(x2[m].value(), 2) for m in x2}
    cost = pulp.value(prob2.objective)
    achieved = {
        "Fe": Fe2.value() / OUT2 * 100,
        "SiO2": SiO2_2.value() / OUT2 * 100,
        "Al2O3": Al2O3_2.value() / OUT2 * 100,
        "CaO": CaO2.value() / OUT2 * 100,
        "MgO": MgO2.value() / OUT2 * 100,
    }
    achieved["Basicity"] = achieved["CaO"] / achieved["SiO2"] if achieved["SiO2"] else 0
    achieved["Al2O3/SiO2"] = achieved["Al2O3"] / achieved["SiO2"] if achieved["SiO2"] else 0
    achieved["B4"] = ((achieved["CaO"] + achieved["MgO"]) / (achieved["SiO2"] + achieved["Al2O3"])
                       if (achieved["SiO2"] + achieved["Al2O3"]) else 0)

    if not violations:
        note = "Full quality achieved. Cheapest way with available materials."
    else:
        parts = ", ".join(f"{k}={v}" for k, v in violations.items())
        note = f"Could not fully hit quality. Min unavoidable shortfall: {parts}"

    return "Optimal", blend, cost, achieved, note, violations


if __name__ == "__main__":
    df = get_default_chemistry()
    df["Price_Rs_t"] = [DEFAULT_PRICES[m] for m in df.index]
    df["Inventory_tonnes"] = [DEFAULT_INV[m] for m in df.index]

    print("=== HARD-CONSTRAINT SOLVE (all materials available) ===")
    status, blend, cost, achieved = solve_blend(df, 1000, DEFAULT_TARGETS)
    print("Status:", status)
    print("Cost Rs/t:", round(cost, 2) if cost else None)
    print("Blend:", blend)
    print("Achieved:", {k: round(v, 3) for k, v in achieved.items()})

    print("\n=== QUALITY-FIRST SOLVE, same data (sanity check vs hard) ===")
    status2, blend2, cost2, achieved2, note2, viol2 = solve_blend_quality_first(df, 1000, DEFAULT_TARGETS)
    print("Status:", status2, "| Note:", note2)
    print("Cost Rs/t:", round(cost2, 2) if cost2 else None)

    print("\n=== SCENARIO: QUICKLIME unavailable ===")
    status3, blend3, cost3, achieved3, note3, viol3 = solve_blend_quality_first(
        df, 1000, DEFAULT_TARGETS, unavailable=["QUICKLIME"])
    print("Status:", status3, "| Note:", note3)
    print("Cost Rs/t:", round(cost3, 2) if cost3 else None)
