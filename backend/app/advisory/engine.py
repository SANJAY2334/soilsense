"""Agronomic Fertilizer Advisory Engine for SoilSense."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

HECTARE_TO_ACRE = 2.471
DAP_P2O5_FRAC = 0.46
DAP_N_FRAC = 0.18
UREA_N_FRAC = 0.46
MOP_K2O_FRAC = 0.60

DEFAULT_CROPS_PATH = Path(__file__).resolve().parent / "crops_rdf.json"


def load_default_crops_rdf() -> List[Dict[str, Any]]:
    return json.loads(DEFAULT_CROPS_PATH.read_text(encoding="utf-8"))


def get_crop_rdf(crop_code: str, crops_list: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    crops = crops_list if crops_list is not None else load_default_crops_rdf()
    key = crop_code.strip().lower().replace(" ", "_")
    for c in crops:
        if c["crop_code"].lower() == key:
            return c
    raise ValueError(f"Unsupported crop_code: '{crop_code}'. Supported: {[c['crop_code'] for c in crops]}")


def adjust_nitrogen_dose(rdf_n_kg_ha: float, n_status: str, is_legume: bool) -> Dict[str, Any]:
    """Apply crop-specific nitrogen adjustment rules (cereal vs legume starter dose)."""
    status = n_status.strip().upper()
    if status not in {"LOW", "MEDIUM", "HIGH"}:
        raise ValueError(f"Invalid nitrogen status: {n_status}")

    if is_legume:
        factors = {"LOW": 1.00, "MEDIUM": 0.80, "HIGH": 0.50}
        factor = factors[status]
        rule_en = (
            f"Legume starter-dose rule: {int(factor * 100)}% of starter N ({rdf_n_kg_ha} kg/ha) "
            f"for {status} soil nitrogen, as legumes fix atmospheric nitrogen."
        )
        rule_kn = (
            f"ದ್ವಿದಳ ಧಾನ್ಯ ಆರಂಭಿಕ ಪ್ರಮಾಣ ನಿಯಮ: {status} ಸಾರಜನಕ ಸ್ಥಿತಿಗೆ ಶಿಫಾರಸು ಮಾಡಿದ ಆರಂಭಿಕ "
            f"ಸಾರಜನಕದ ({rdf_n_kg_ha} ಕೆಜಿ/ಹೆ) {int(factor * 100)}% ಮಾತ್ರ ಅನ್ವಯಿಸಿ."
        )
    else:
        factors = {"LOW": 1.25, "MEDIUM": 1.00, "HIGH": 0.75}
        factor = factors[status]
        rule_en = (
            f"Cereal nitrogen rule: {int(factor * 100)}% of RDF N ({rdf_n_kg_ha} kg/ha) "
            f"for {status} soil nitrogen."
        )
        rule_kn = (
            f"ಏಕದಳ ಧಾನ್ಯ ಸಾರಜನಕ ನಿಯಮ: {status} ಸಾರಜನಕ ಸ್ಥಿತಿಗೆ ಶಿಫಾರಸು ಮಾಡಿದ "
            f"ಸಾರಜನಕದ ({rdf_n_kg_ha} ಕೆಜಿ/ಹೆ) {int(factor * 100)}% ಅನ್ವಯಿಸಿ."
        )

    adjusted_n = max(0.0, rdf_n_kg_ha * factor)
    return {"adjusted_n_kg_ha": adjusted_n, "factor": factor, "rule_en": rule_en, "rule_kn": rule_kn}


def adjust_phosphorus_dose(rdf_p2o5_kg_ha: float, p_kg_ha: Optional[float]) -> Dict[str, Any]:
    """Adjust P2O5 dose by Soil Health Card available P rating (<22.5 LOW, 22.5-56 MED, >56 HIGH)."""
    if p_kg_ha is None:
        return {"adjusted_p2o5_kg_ha": rdf_p2o5_kg_ha, "p_status": "UNSPECIFIED", "factor": 1.0}
    if p_kg_ha < 22.5:
        return {"adjusted_p2o5_kg_ha": rdf_p2o5_kg_ha * 1.25, "p_status": "LOW", "factor": 1.25}
    if p_kg_ha <= 56.0:
        return {"adjusted_p2o5_kg_ha": rdf_p2o5_kg_ha * 1.00, "p_status": "MEDIUM", "factor": 1.00}
    return {"adjusted_p2o5_kg_ha": rdf_p2o5_kg_ha * 0.75, "p_status": "HIGH", "factor": 0.75}


def adjust_potassium_dose(rdf_k2o_kg_ha: float, k_kg_ha: Optional[float]) -> Dict[str, Any]:
    """Adjust K2O dose by Soil Health Card available K rating (<140 LOW, 140-330 MED, >330 HIGH)."""
    if k_kg_ha is None:
        return {"adjusted_k2o_kg_ha": rdf_k2o_kg_ha, "k_status": "UNSPECIFIED", "factor": 1.0}
    if k_kg_ha < 140.0:
        return {"adjusted_k2o_kg_ha": rdf_k2o_kg_ha * 1.25, "k_status": "LOW", "factor": 1.25}
    if k_kg_ha <= 330.0:
        return {"adjusted_k2o_kg_ha": rdf_k2o_kg_ha * 1.00, "k_status": "MEDIUM", "factor": 1.00}
    return {"adjusted_k2o_kg_ha": rdf_k2o_kg_ha * 0.75, "k_status": "HIGH", "factor": 0.75}


def generate_soil_alerts(ph: Optional[float], ec: Optional[float]) -> List[Dict[str, str]]:
    """Generate soil health warnings for acidic pH (<6.5), alkaline pH (>8.5), and salinity (EC>2.0)."""
    alerts: List[Dict[str, str]] = []
    if ph is not None:
        if ph < 6.5:
            alerts.append({
                "code": "ACIDIC_SOIL",
                "severity": "warning",
                "title_en": "Acidic Soil Alert (pH < 6.5)",
                "title_kn": "ಆಮ್ಲೀಯ ಮಣ್ಣಿನ ಎಚ್ಚರಿಕೆ (pH < 6.5)",
                "message_en": (
                    f"Measured pH is {ph:.2f} (< 6.5). Apply agricultural lime as per soil test "
                    "before sowing to improve nutrient availability."
                ),
                "message_kn": (
                    f"ಮಣ್ಣಿನ pH {ph:.2f} (< 6.5) ಆಗಿದ್ದು ಆಮ್ಲೀಯವಾಗಿದೆ. ಪೋಷಕಾಂಶಗಳ ಲಭ್ಯತೆ ಹೆಚ್ಚಿಸಲು "
                    "ಬಿತ್ತನೆಗೆ ಮುನ್ನ ಕೃಷಿ ಸುಣ್ಣ (Agricultural Lime) ಬಳಸಿ."
                ),
            })
        elif ph > 8.5:
            alerts.append({
                "code": "ALKALINE_SOIL",
                "severity": "warning",
                "title_en": "Alkaline / Sodic Soil Alert (pH > 8.5)",
                "title_kn": "ಕ್ಷಾರೀಯ ಮಣ್ಣಿನ ಎಚ್ಚರಿಕೆ (pH > 8.5)",
                "message_en": (
                    f"Measured pH is {ph:.2f} (> 8.5). Apply agricultural gypsum and organic manure "
                    "with proper drainage to reclaim alkalinity."
                ),
                "message_kn": (
                    f"ಮಣ್ಣಿನ pH {ph:.2f} (> 8.5) ಆಗಿದ್ದು ಕ್ಷಾರೀಯವಾಗಿದೆ. ಮಣ್ಣು ಸುಧಾರಣೆಗೆ ಜಿಪ್ಸಮ್ (Gypsum) "
                    "ಮತ್ತು ಸಾವಯವ ಗೊಬ್ಬರ ಬಳಸಿ, ನೀರು ಬಸಿದುಹೋಗುವಂತೆ ಮಾಡಿ."
                ),
            })
    if ec is not None and ec > 2.0:
        alerts.append({
            "code": "HIGH_SALINITY",
            "severity": "danger",
            "title_en": "High Soil Salinity Warning (EC > 2.0 dS/m)",
            "title_kn": "ಹೆಚ್ಚಿನ ಲವಣಾಂಶ ಎಚ್ಚರಿಕೆ (EC > 2.0 dS/m)",
            "message_en": (
                f"Measured EC is {ec:.2f} dS/m (> 2.0). Leach excess salts with good-quality irrigation "
                "water, improve drainage, and prefer salt-tolerant varieties."
            ),
            "message_kn": (
                f"ವಿದ್ಯುತ್ ವಾಹಕತೆ (EC) {ec:.2f} dS/m (> 2.0) ಆಗಿದ್ದು ಲವಣಾಂಶ ಹೆಚ್ಚಾಗಿದೆ. ಉತ್ತಮ ನೀರಿನಿಂದ "
                "ಲವಣ ತೊಳೆಯಿರಿ, ಬಸಿಕಾಲುವೆ ವ್ಯವಸ್ಥೆ ಮಾಡಿ ಮತ್ತು ಲವಣ ಸಹಿಷ್ಣು ತಳಿಗಳನ್ನು ಆಯ್ಕೆ ಮಾಡಿ."
            ),
        })
    return alerts


def calculate_fertilizer_advisory(
    crop_code: str,
    nitrogen_status: str,
    p_kg_ha: Optional[float] = None,
    k_kg_ha: Optional[float] = None,
    ph: Optional[float] = None,
    ec: Optional[float] = None,
    farm_size_acres: float = 1.0,
    crops_list: Optional[List[Dict[str, Any]]] = None,
    is_lab_confirmed_n: bool = False,
) -> Dict[str, Any]:
    """Compute exact DAP, Urea, and MOP quantities per hectare, per acre, and for total farm size."""
    if farm_size_acres <= 0:
        raise ValueError("farm_size_acres must be > 0")

    crop = get_crop_rdf(crop_code, crops_list=crops_list)
    n_adj = adjust_nitrogen_dose(crop["rdf_n_kg_ha"], nitrogen_status, crop["is_legume"])
    p_adj = adjust_phosphorus_dose(crop["rdf_p2o5_kg_ha"], p_kg_ha)
    k_adj = adjust_potassium_dose(crop["rdf_k2o_kg_ha"], k_kg_ha)

    n_req = n_adj["adjusted_n_kg_ha"]
    p2o5_req = p_adj["adjusted_p2o5_kg_ha"]
    k2o_req = k_adj["adjusted_k2o_kg_ha"]

    # Verified nutrient conversions (avoiding double-counting DAP N and negative values)
    dap_kg_ha = max(0.0, p2o5_req / DAP_P2O5_FRAC)
    n_from_dap_kg_ha = dap_kg_ha * DAP_N_FRAC
    remaining_n_kg_ha = max(0.0, n_req - n_from_dap_kg_ha)
    urea_kg_ha = remaining_n_kg_ha / UREA_N_FRAC
    mop_kg_ha = max(0.0, k2o_req / MOP_K2O_FRAC)

    dap_kg_acre = dap_kg_ha / HECTARE_TO_ACRE
    urea_kg_acre = urea_kg_ha / HECTARE_TO_ACRE
    mop_kg_acre = mop_kg_ha / HECTARE_TO_ACRE

    dap_total = dap_kg_acre * farm_size_acres
    urea_total = urea_kg_acre * farm_size_acres
    mop_total = mop_kg_acre * farm_size_acres

    # Build split schedule with exact per-acre and total farm kg quantities
    splits_en = []
    for sp in crop["split_schedule_en"]:
        splits_en.append({
            "stage": sp["stage"],
            "dap_kg_acre": round(dap_kg_acre * sp["dap_pct"] / 100.0, 2),
            "urea_kg_acre": round(urea_kg_acre * sp["urea_pct"] / 100.0, 2),
            "mop_kg_acre": round(mop_kg_acre * sp["mop_pct"] / 100.0, 2),
            "dap_kg_total": round(dap_total * sp["dap_pct"] / 100.0, 2),
            "urea_kg_total": round(urea_total * sp["urea_pct"] / 100.0, 2),
            "mop_kg_total": round(mop_total * sp["mop_pct"] / 100.0, 2),
        })

    splits_kn = []
    for sp in crop["split_schedule_kn"]:
        splits_kn.append({
            "stage": sp["stage"],
            "dap_kg_acre": round(dap_kg_acre * sp["dap_pct"] / 100.0, 2),
            "urea_kg_acre": round(urea_kg_acre * sp["urea_pct"] / 100.0, 2),
            "mop_kg_acre": round(mop_kg_acre * sp["mop_pct"] / 100.0, 2),
            "dap_kg_total": round(dap_total * sp["dap_pct"] / 100.0, 2),
            "urea_kg_total": round(urea_total * sp["urea_pct"] / 100.0, 2),
            "mop_kg_total": round(mop_total * sp["mop_pct"] / 100.0, 2),
        })

    alerts = generate_soil_alerts(ph=ph, ec=ec)

    guidance_type_en = (
        "Laboratory-confirmed soil test prescription"
        if is_lab_confirmed_n
        else "AI-predicted advisory guidance (not a substitute for a full laboratory prescription)"
    )
    guidance_type_kn = (
        "ಪ್ರಯೋಗಾಲಯ ದೃಢೀಕೃತ ಮಣ್ಣು ಪರೀಕ್ಷಾ ಶಿಫಾರಸು"
        if is_lab_confirmed_n
        else "AI ಅಂದಾಜು ಆಧಾರಿತ ಸಲಹೆ (ಪೂರ್ಣ ಪ್ರಯೋಗಾಲಯ ಪರೀಕ್ಷೆಗೆ ಬದಲಿಯಲ್ಲ)"
    )

    return {
        "crop_code": crop["crop_code"],
        "crop_name_en": crop["crop_name_en"],
        "crop_name_kn": crop["crop_name_kn"],
        "is_legume": crop["is_legume"],
        "nitrogen_status": nitrogen_status.upper(),
        "p_status": p_adj["p_status"],
        "k_status": k_adj["k_status"],
        "farm_size_acres": round(farm_size_acres, 2),
        "rdf_base_kg_ha": {
            "N": crop["rdf_n_kg_ha"],
            "P2O5": crop["rdf_p2o5_kg_ha"],
            "K2O": crop["rdf_k2o_kg_ha"],
        },
        "adjusted_nutrient_kg_ha": {
            "N": round(n_req, 2),
            "P2O5": round(p2o5_req, 2),
            "K2O": round(k2o_req, 2),
            "N_supplied_by_DAP": round(n_from_dap_kg_ha, 2),
            "remaining_N_for_Urea": round(remaining_n_kg_ha, 2),
        },
        "fertilizer_kg_ha": {
            "DAP": round(dap_kg_ha, 2),
            "Urea": round(urea_kg_ha, 2),
            "MOP": round(mop_kg_ha, 2),
        },
        "fertilizer_kg_acre": {
            "DAP": round(dap_kg_acre, 2),
            "Urea": round(urea_kg_acre, 2),
            "MOP": round(mop_kg_acre, 2),
        },
        "fertilizer_total_farm_kg": {
            "DAP": round(dap_total, 2),
            "Urea": round(urea_total, 2),
            "MOP": round(mop_total, 2),
        },
        "split_schedule_en": splits_en,
        "split_schedule_kn": splits_kn,
        "soil_alerts": alerts,
        "explanation_en": n_adj["rule_en"],
        "explanation_kn": n_adj["rule_kn"],
        "source": crop["source"],
        "guidance_type_en": guidance_type_en,
        "guidance_type_kn": guidance_type_kn,
    }
