"""50 independent fertilizer calculation test cases verified against manual agronomic math."""

import pytest
from app.advisory.engine import (
    DAP_N_FRAC,
    DAP_P2O5_FRAC,
    HECTARE_TO_ACRE,
    MOP_K2O_FRAC,
    UREA_N_FRAC,
    calculate_fertilizer_advisory,
)

# Independent expected-value helper using raw arithmetic from UAS Bengaluru RDF table
CROP_BASE = {
    "paddy": (100.0, 50.0, 50.0, False),
    "maize": (150.0, 75.0, 40.0, False),
    "ragi": (100.0, 50.0, 50.0, False),
    "jowar": (100.0, 75.0, 40.0, False),
    "groundnut": (25.0, 50.0, 25.0, True),
    "red_gram": (25.0, 50.0, 0.0, True),
}


def build_50_cases():
    cases = []
    crops = ["paddy", "maize", "ragi", "jowar", "groundnut", "red_gram"]
    n_statuses = ["LOW", "MEDIUM", "HIGH"]
    p_vals = [None, 15.0, 35.0, 70.0]
    k_vals = [None, 100.0, 200.0, 400.0]
    acres_list = [1.0, 2.471, 0.5, 3.0]
    ph_ec_pairs = [(7.0, 0.3), (5.8, 0.4), (8.9, 0.5), (7.5, 2.5), (5.5, 2.8)]

    idx = 0
    for c in crops:
        for n_st in n_statuses:
            for j in range(3):
                p_v = p_vals[(idx + j) % 4]
                k_v = k_vals[(idx + j * 2) % 4]
                acres = acres_list[idx % 4]
                ph, ec = ph_ec_pairs[idx % 5]
                cases.append((c, n_st, p_v, k_v, ph, ec, acres))
                idx += 1
                if len(cases) >= 50:
                    return cases
    return cases


TEST_CASES_50 = build_50_cases()
assert len(TEST_CASES_50) == 50


@pytest.mark.parametrize("crop_code,n_status,p_val,k_val,ph,ec,acres", TEST_CASES_50)
def test_50_fertilizer_cases_match_manual_calculations(
    crop_code, n_status, p_val, k_val, ph, ec, acres
):
    res = calculate_fertilizer_advisory(
        crop_code=crop_code,
        nitrogen_status=n_status,
        p_kg_ha=p_val,
        k_kg_ha=k_val,
        ph=ph,
        ec=ec,
        farm_size_acres=acres,
    )

    base_n, base_p, base_k, is_legume = CROP_BASE[crop_code]
    if is_legume:
        n_factor = {"LOW": 1.0, "MEDIUM": 0.8, "HIGH": 0.5}[n_status]
    else:
        n_factor = {"LOW": 1.25, "MEDIUM": 1.0, "HIGH": 0.75}[n_status]

    p_factor = 1.0 if p_val is None else (1.25 if p_val < 22.5 else (1.0 if p_val <= 56.0 else 0.75))
    k_factor = 1.0 if k_val is None else (1.25 if k_val < 140.0 else (1.0 if k_val <= 330.0 else 0.75))

    exp_n = base_n * n_factor
    exp_p = base_p * p_factor
    exp_k = base_k * k_factor

    exp_dap_ha = max(0.0, exp_p / DAP_P2O5_FRAC)
    n_from_dap = exp_dap_ha * DAP_N_FRAC
    exp_urea_ha = max(0.0, exp_n - n_from_dap) / UREA_N_FRAC
    exp_mop_ha = max(0.0, exp_k / MOP_K2O_FRAC)

    exp_dap_acre = exp_dap_ha / HECTARE_TO_ACRE
    exp_urea_acre = exp_urea_ha / HECTARE_TO_ACRE
    exp_mop_acre = exp_mop_ha / HECTARE_TO_ACRE

    assert res["fertilizer_kg_ha"]["DAP"] == round(exp_dap_ha, 2)
    assert res["fertilizer_kg_ha"]["Urea"] == round(exp_urea_ha, 2)
    assert res["fertilizer_kg_ha"]["MOP"] == round(exp_mop_ha, 2)

    assert res["fertilizer_kg_acre"]["DAP"] == round(exp_dap_acre, 2)
    assert res["fertilizer_kg_acre"]["Urea"] == round(exp_urea_acre, 2)
    assert res["fertilizer_kg_acre"]["MOP"] == round(exp_mop_acre, 2)

    assert res["fertilizer_total_farm_kg"]["DAP"] == round(exp_dap_acre * acres, 2)
    assert res["fertilizer_total_farm_kg"]["Urea"] == round(exp_urea_acre * acres, 2)
    assert res["fertilizer_total_farm_kg"]["MOP"] == round(exp_mop_acre * acres, 2)

    # Non-negative invariant
    assert res["fertilizer_kg_acre"]["DAP"] >= 0
    assert res["fertilizer_kg_acre"]["Urea"] >= 0
    assert res["fertilizer_kg_acre"]["MOP"] >= 0

    # Soil alert invariants
    alert_codes = {a["code"] for a in res["soil_alerts"]}
    if ph < 6.5:
        assert "ACIDIC_SOIL" in alert_codes
    if ph > 8.5:
        assert "ALKALINE_SOIL" in alert_codes
    if ec > 2.0:
        assert "HIGH_SALINITY" in alert_codes


def test_proposal_worked_example():
    """Verify exact worked example from KSCST Proposal Page 10 (100:50:50 cereal, LOW N)."""
    res = calculate_fertilizer_advisory(
        crop_code="paddy",
        nitrogen_status="LOW",
        p_kg_ha=35.0,  # MEDIUM -> 100% P2O5 (50)
        k_kg_ha=200.0,  # MEDIUM -> 100% K2O (50)
        ph=7.0,
        ec=0.3,
        farm_size_acres=1.0,
    )
    assert round(res["fertilizer_kg_ha"]["DAP"]) == 109
    assert round(res["fertilizer_kg_ha"]["Urea"]) == 229
    assert round(res["fertilizer_kg_ha"]["MOP"]) == 83
    assert round(res["fertilizer_kg_acre"]["DAP"]) == 44
    assert round(res["fertilizer_kg_acre"]["Urea"]) == 93
    assert round(res["fertilizer_kg_acre"]["MOP"]) == 34
