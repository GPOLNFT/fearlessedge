from __future__ import annotations

from typing import Dict, List, Literal, TypedDict

DamageType = Literal["AD", "AP", "MIXED", "UTIL"]


class ChampMeta(TypedDict):
    ddragon: str
    damage: DamageType
    traits: List[str]
    blind_safe: bool


CHAMPION_META: Dict[str, ChampMeta] = {
    "K'Sante": {"ddragon": "KSante", "damage": "AD", "traits": ["Frontline", "Engage", "Peel"], "blind_safe": True},
    "Rumble": {"ddragon": "Rumble", "damage": "AP", "traits": ["Teamfight", "Zone", "Early"], "blind_safe": True},
    "Jax": {"ddragon": "Jax", "damage": "MIXED", "traits": ["Skirmish", "Splitpush", "Scaling"], "blind_safe": False},
    "Renekton": {"ddragon": "Renekton", "damage": "AD", "traits": ["Early", "Frontline", "Dive"], "blind_safe": True},
    "Gnar": {"ddragon": "Gnar", "damage": "AD", "traits": ["Engage", "Splitpush", "Teamfight"], "blind_safe": True},
    "Ambessa": {"ddragon": "Ambessa", "damage": "AD", "traits": ["Dive", "Skirmish", "Engage"], "blind_safe": True},
    "Ornn": {"ddragon": "Ornn", "damage": "AP", "traits": ["Frontline", "Engage", "Scaling"], "blind_safe": True},
    "Sion": {"ddragon": "Sion", "damage": "AD", "traits": ["Frontline", "Engage", "Waveclear"], "blind_safe": True},
    "Urgot": {"ddragon": "Urgot", "damage": "AD", "traits": ["Skirmish", "Frontline"], "blind_safe": False},
    "Mordekaiser": {"ddragon": "Mordekaiser", "damage": "AP", "traits": ["Skirmish", "Zone"], "blind_safe": False},
    "Gragas": {"ddragon": "Gragas", "damage": "AP", "traits": ["Engage", "Peel", "Waveclear"], "blind_safe": True},
    "Camille": {"ddragon": "Camille", "damage": "AD", "traits": ["Pick", "Dive", "Splitpush"], "blind_safe": False},
    "Aurora": {"ddragon": "Aurora", "damage": "AP", "traits": ["Teamfight", "Pick", "Flex"], "blind_safe": True},
    "Yone": {"ddragon": "Yone", "damage": "MIXED", "traits": ["Dive", "Scaling", "Engage"], "blind_safe": True},
    "Zac": {"ddragon": "Zac", "damage": "AP", "traits": ["Engage", "Frontline"], "blind_safe": False},
    "Poppy": {"ddragon": "Poppy", "damage": "AD", "traits": ["Peel", "Frontline", "Pick"], "blind_safe": True},
    "Lee Sin": {"ddragon": "LeeSin", "damage": "AD", "traits": ["Early", "Pick", "Skirmish"], "blind_safe": True},
    "Vi": {"ddragon": "Vi", "damage": "AD", "traits": ["Engage", "Pick", "Dive"], "blind_safe": True},
    "Sejuani": {"ddragon": "Sejuani", "damage": "AP", "traits": ["Frontline", "Engage", "Peel"], "blind_safe": True},
    "Nocturne": {"ddragon": "Nocturne", "damage": "AD", "traits": ["Pick", "Dive", "Global"], "blind_safe": True},
    "Maokai": {"ddragon": "Maokai", "damage": "AP", "traits": ["Engage", "Frontline", "Zone"], "blind_safe": True},
    "Skarner": {"ddragon": "Skarner", "damage": "AD", "traits": ["Frontline", "Engage", "Early"], "blind_safe": True},
    "Xin Zhao": {"ddragon": "XinZhao", "damage": "AD", "traits": ["Early", "Skirmish", "Dive"], "blind_safe": True},
    "Viego": {"ddragon": "Viego", "damage": "AD", "traits": ["Skirmish", "Reset", "Pick"], "blind_safe": True},
    "Nunu": {"ddragon": "Nunu", "damage": "AP", "traits": ["Objective", "Early", "Frontline"], "blind_safe": False},
    "Ivern": {"ddragon": "Ivern", "damage": "UTIL", "traits": ["Peel", "Scaling"], "blind_safe": False},
    "Zyra": {"ddragon": "Zyra", "damage": "AP", "traits": ["Zone", "Waveclear", "Early"], "blind_safe": True},
    "Nidalee": {"ddragon": "Nidalee", "damage": "AP", "traits": ["Early", "Poke", "Skirmish"], "blind_safe": False},
    "Karthus": {"ddragon": "Karthus", "damage": "AP", "traits": ["Scaling", "Global", "Teamfight"], "blind_safe": False},
    "Azir": {"ddragon": "Azir", "damage": "AP", "traits": ["Scaling", "Waveclear", "Engage"], "blind_safe": True},
    "Orianna": {"ddragon": "Orianna", "damage": "AP", "traits": ["Waveclear", "Teamfight", "Zone"], "blind_safe": True},
    "Taliyah": {"ddragon": "Taliyah", "damage": "AP", "traits": ["Waveclear", "Pick", "Zone"], "blind_safe": True},
    "Corki": {"ddragon": "Corki", "damage": "MIXED", "traits": ["Waveclear", "Poke", "Scaling"], "blind_safe": True},
    "Sylas": {"ddragon": "Sylas", "damage": "AP", "traits": ["Skirmish", "Dive"], "blind_safe": False},
    "Ahri": {"ddragon": "Ahri", "damage": "AP", "traits": ["Pick", "Waveclear", "Skirmish"], "blind_safe": True},
    "Ziggs": {"ddragon": "Ziggs", "damage": "AP", "traits": ["Poke", "Waveclear", "Siege"], "blind_safe": True},
    "Tristana": {"ddragon": "Tristana", "damage": "AD", "traits": ["Siege", "Scaling", "Early"], "blind_safe": True},
    "Aurelion Sol": {"ddragon": "AurelionSol", "damage": "AP", "traits": ["Scaling", "Waveclear", "Zone"], "blind_safe": False},
    "Neeko": {"ddragon": "Neeko", "damage": "AP", "traits": ["Engage", "Early", "Teamfight"], "blind_safe": True},
    "Hwei": {"ddragon": "Hwei", "damage": "AP", "traits": ["Waveclear", "Poke", "Zone"], "blind_safe": True},
    "Cassiopeia": {"ddragon": "Cassiopeia", "damage": "AP", "traits": ["Scaling", "Zone"], "blind_safe": False},
    "Syndra": {"ddragon": "Syndra", "damage": "AP", "traits": ["Pick", "Waveclear"], "blind_safe": True},
    "Galio": {"ddragon": "Galio", "damage": "AP", "traits": ["Frontline", "Engage", "Global"], "blind_safe": False},
    "Akali": {"ddragon": "Akali", "damage": "AP", "traits": ["Dive", "Pick", "Skirmish"], "blind_safe": False},
    "Smolder": {"ddragon": "Smolder", "damage": "MIXED", "traits": ["Scaling", "Waveclear"], "blind_safe": False},
    "LeBlanc": {"ddragon": "Leblanc", "damage": "AP", "traits": ["Pick", "Early", "Skirmish"], "blind_safe": False},
    "Jhin": {"ddragon": "Jhin", "damage": "AD", "traits": ["Pick", "Utility", "Poke"], "blind_safe": True},
    "Kai'Sa": {"ddragon": "Kaisa", "damage": "MIXED", "traits": ["Dive", "Scaling", "Skirmish"], "blind_safe": True},
    "Ashe": {"ddragon": "Ashe", "damage": "AD", "traits": ["Engage", "Utility", "Early"], "blind_safe": True},
    "Ezreal": {"ddragon": "Ezreal", "damage": "MIXED", "traits": ["Poke", "Safe", "Early"], "blind_safe": True},
    "Varus": {"ddragon": "Varus", "damage": "MIXED", "traits": ["Poke", "Engage", "Early"], "blind_safe": True},
    "Kalista": {"ddragon": "Kalista", "damage": "AD", "traits": ["Early", "Objective", "Skirmish"], "blind_safe": True},
    "Xayah": {"ddragon": "Xayah", "damage": "AD", "traits": ["Peel", "Scaling", "Teamfight"], "blind_safe": True},
    "Sivir": {"ddragon": "Sivir", "damage": "AD", "traits": ["Waveclear", "Scaling", "Teamfight"], "blind_safe": True},
    "Caitlyn": {"ddragon": "Caitlyn", "damage": "AD", "traits": ["Siege", "Early", "Zone"], "blind_safe": False},
    "Zeri": {"ddragon": "Zeri", "damage": "AD", "traits": ["Scaling", "Teamfight"], "blind_safe": False},
    "Draven": {"ddragon": "Draven", "damage": "AD", "traits": ["Early", "Skirmish"], "blind_safe": False},
    "Rell": {"ddragon": "Rell", "damage": "UTIL", "traits": ["Engage", "Frontline", "Teamfight"], "blind_safe": True},
    "Nautilus": {"ddragon": "Nautilus", "damage": "UTIL", "traits": ["Engage", "Pick", "Frontline"], "blind_safe": True},
    "Alistar": {"ddragon": "Alistar", "damage": "UTIL", "traits": ["Engage", "Frontline", "Peel"], "blind_safe": True},
    "Rakan": {"ddragon": "Rakan", "damage": "UTIL", "traits": ["Engage", "Dive", "Peel"], "blind_safe": True},
    "Braum": {"ddragon": "Braum", "damage": "UTIL", "traits": ["Peel", "Frontline"], "blind_safe": False},
    "Leona": {"ddragon": "Leona", "damage": "UTIL", "traits": ["Engage", "Frontline", "Early"], "blind_safe": True},
    "Tahm Kench": {"ddragon": "TahmKench", "damage": "UTIL", "traits": ["Peel", "Frontline"], "blind_safe": True},
    "Bard": {"ddragon": "Bard", "damage": "UTIL", "traits": ["Pick", "Utility", "Roam"], "blind_safe": True},
    "Renata Glasc": {"ddragon": "Renata", "damage": "UTIL", "traits": ["Peel", "Teamfight", "Zone"], "blind_safe": True},
    "Pyke": {"ddragon": "Pyke", "damage": "AD", "traits": ["Pick", "Early", "Roam"], "blind_safe": False},
}


def get_champ_meta(name: str) -> ChampMeta:
    if name in CHAMPION_META:
        return CHAMPION_META[name]
    for k, v in CHAMPION_META.items():
        if k.lower() == name.strip().lower():
            return v
    key = "".join(ch for ch in name if ch.isalnum())
    return {"ddragon": key, "damage": "AD", "traits": ["Flex"], "blind_safe": True}


def analyze_comp(champions: List[str]) -> Dict[str, object]:
    """Deterministic composition balance & risk analyzer (0 AI credits)."""
    ad = 0
    ap = 0
    mixed = 0
    engage = 0
    frontline = 0
    waveclear = 0
    scaling = 0
    early = 0

    for ch in champions:
        meta = get_champ_meta(ch)
        dmg = meta["damage"]
        if dmg == "AD":
            ad += 1
        elif dmg == "AP":
            ap += 1
        elif dmg == "MIXED":
            mixed += 1
        traits = set(meta["traits"])
        if "Engage" in traits:
            engage += 1
        if "Frontline" in traits:
            frontline += 1
        if "Waveclear" in traits:
            waveclear += 1
        if "Scaling" in traits:
            scaling += 1
        if "Early" in traits:
            early += 1

    warnings: List[str] = []
    n = len(champions)
    if n >= 3 and ap == 0 and mixed == 0:
        warnings.append("Heavy AD skew — vulnerable to armor stacking.")
    if n >= 3 and ad == 0 and mixed == 0:
        warnings.append("Heavy AP skew — vulnerable to MR stacking.")
    if n >= 4 and engage == 0:
        warnings.append("No primary Engage tool detected.")
    if n >= 4 and frontline == 0:
        warnings.append("No dedicated Frontline tank.")
    if n >= 4 and waveclear == 0:
        warnings.append("Low Waveclear — weak siege defense.")

    return {
        "picks_count": n,
        "ad_count": ad,
        "ap_count": ap,
        "mixed_count": mixed,
        "engage_score": min(100, engage * 35),
        "frontline_score": min(100, frontline * 35),
        "waveclear_score": min(100, waveclear * 35),
        "early_score": min(100, early * 30),
        "scaling_score": min(100, scaling * 30),
        "warnings": warnings,
    }
