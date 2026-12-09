"""Karnataka district, taluk, and agro-climatic zone mappings (English & Kannada)."""

from typing import Dict, List

AGRO_CLIMATIC_ZONES: Dict[str, Dict[str, str]] = {
    "North Eastern Transition Zone": {"kn": "ಈಶಾನ್ಯ ಪರಿವರ್ತನಾ ವಲಯ"},
    "North Eastern Dry Zone": {"kn": "ಈಶಾನ್ಯ ಒಣ ವಲಯ"},
    "Northern Dry Zone": {"kn": "ಉತ್ತರ ಒಣ ವಲಯ"},
    "Central Dry Zone": {"kn": "ಮಧ್ಯ ಒಣ ವಲಯ"},
    "Eastern Dry Zone": {"kn": "ಪೂರ್ವ ಒಣ ವಲಯ"},
    "Southern Dry Zone": {"kn": "ದಕ್ಷಿಣ ಒಣ ವಲಯ"},
    "Southern Transition Zone": {"kn": "ದಕ್ಷಿಣ ಪರಿವರ್ತನಾ ವಲಯ"},
    "Northern Transition Zone": {"kn": "ಉತ್ತರ ಪರಿವರ್ತನಾ ವಲಯ"},
    "Hilly Zone": {"kn": "ಮಲೆನಾಡು ವಲಯ"},
    "Coastal Zone": {"kn": "ಕರಾವಳಿ ವಲಯ"},
}

KARNATAKA_DISTRICTS: List[Dict[str, str]] = [
    {"name": "Bagalkote", "kn": "ಬಾಗಲಕೋಟೆ", "zone": "Northern Dry Zone"},
    {"name": "Ballari", "kn": "ಬಳ್ಳಾರಿ", "zone": "Northern Dry Zone"},
    {"name": "Belagavi", "kn": "ಬೆಳಗಾವಿ", "zone": "Northern Transition Zone"},
    {"name": "Bengaluru Rural", "kn": "ಬೆಂಗಳೂರು ಗ್ರಾಮಾಂತರ", "zone": "Eastern Dry Zone"},
    {"name": "Bengaluru Urban", "kn": "ಬೆಂಗಳೂರು ನಗರ", "zone": "Eastern Dry Zone"},
    {"name": "Bidar", "kn": "ಬೀದರ್", "zone": "North Eastern Transition Zone"},
    {"name": "Chamarajanagara", "kn": "ಚಾಮರಾಜನಗರ", "zone": "Southern Dry Zone"},
    {"name": "Chikkaballapura", "kn": "ಚಿಕ್ಕಬಳ್ಳಾಪುರ", "zone": "Eastern Dry Zone"},
    {"name": "Chikkamagaluru", "kn": "ಚಿಕ್ಕಮಗಳೂರು", "zone": "Hilly Zone"},
    {"name": "Chitradurga", "kn": "ಚಿತ್ರದುರ್ಗ", "zone": "Central Dry Zone"},
    {"name": "Dakshina Kannada", "kn": "ದಕ್ಷಿಣ ಕನ್ನಡ", "zone": "Coastal Zone"},
    {"name": "Davanagere", "kn": "ದಾವಣಗೆರೆ", "zone": "Central Dry Zone"},
    {"name": "Dharwad", "kn": "ಧಾರವಾಡ", "zone": "Northern Transition Zone"},
    {"name": "Gadag", "kn": "ಗದಗ", "zone": "Northern Dry Zone"},
    {"name": "Hassan", "kn": "ಹಾಸನ", "zone": "Southern Transition Zone"},
    {"name": "Haveri", "kn": "ಹಾವೇರಿ", "zone": "Northern Transition Zone"},
    {"name": "Kalaburagi", "kn": "ಕಲಬುರಗಿ", "zone": "North Eastern Dry Zone"},
    {"name": "Kodagu", "kn": "ಕೊಡಗು", "zone": "Hilly Zone"},
    {"name": "Kolar", "kn": "ಕೋಲಾರ", "zone": "Eastern Dry Zone"},
    {"name": "Koppal", "kn": "ಕೊಪ್ಪಳ", "zone": "Northern Dry Zone"},
    {"name": "Mandya", "kn": "ಮಂಡ್ಯ", "zone": "Southern Dry Zone"},
    {"name": "Mysuru", "kn": "ಮೈಸೂರು", "zone": "Southern Dry Zone"},
    {"name": "Raichur", "kn": "ರಾಯಚೂರು", "zone": "North Eastern Dry Zone"},
    {"name": "Ramanagara", "kn": "ರಾಮನಗರ", "zone": "Eastern Dry Zone"},
    {"name": "Shivamogga", "kn": "ಶಿವಮೊಗ್ಗ", "zone": "Southern Transition Zone"},
    {"name": "Tumakuru", "kn": "ತುಮಕೂರು", "zone": "Central Dry Zone"},
    {"name": "Udupi", "kn": "ಉಡುಪಿ", "zone": "Coastal Zone"},
    {"name": "Uttara Kannada", "kn": "ಉತ್ತರ ಕನ್ನಡ", "zone": "Coastal Zone"},
    {"name": "Vijayanagara", "kn": "ವಿಜಯನಗರ", "zone": "Northern Dry Zone"},
    {"name": "Vijayapura", "kn": "ವಿಜಯಪುರ", "zone": "Northern Dry Zone"},
    {"name": "Yadgir", "kn": "ಯಾದಗಿರಿ", "zone": "North Eastern Dry Zone"},
]

DISTRICT_TO_ZONE: Dict[str, str] = {
    d["name"].lower(): d["zone"] for d in KARNATAKA_DISTRICTS
}
# Common aliases
DISTRICT_TO_ZONE.update({
    "bangalore": "Eastern Dry Zone",
    "bangalore rural": "Eastern Dry Zone",
    "bangalore urban": "Eastern Dry Zone",
    "mysore": "Southern Dry Zone",
    "belgaum": "Northern Transition Zone",
    "bellary": "Northern Dry Zone",
    "gulbarga": "North Eastern Dry Zone",
    "bijapur": "Northern Dry Zone",
    "shimoga": "Southern Transition Zone",
    "tumkur": "Central Dry Zone",
    "chickmagalur": "Hilly Zone",
    "chikmagalur": "Hilly Zone",
    "chamarajanagar": "Southern Dry Zone",
})


def resolve_agro_climatic_zone(district: object | None, taluk: object | None = None) -> str:
    """Map a Karnataka district (or Chitradurga taluk) to its agro-climatic zone."""
    if isinstance(district, str) and district.strip():
        key = district.strip().lower()
        if key in DISTRICT_TO_ZONE:
            return DISTRICT_TO_ZONE[key]
    if isinstance(taluk, str) and taluk.strip():
        t_key = taluk.strip().lower()
        if t_key in {
            "challakere",
            "chitradurga",
            "hiriyuru",
            "hiriyur",
            "holalkere",
            "hosadurga",
            "molakalmuru",
        }:
            return "Central Dry Zone"
    return "Central Dry Zone"
