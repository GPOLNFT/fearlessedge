from __future__ import annotations

from typing import Dict, List, Literal, TypedDict

DamageType = Literal["AD", "AP", "MIXED", "UTIL"]


class ChampMeta(TypedDict):
    ddragon: str
    damage: DamageType
    traits: List[str]
    blind_safe: bool


CHAMPION_META: Dict[str, ChampMeta] = {
    # Top / Bruisers / Tanks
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
    "Aatrox": {"ddragon": "Aatrox", "damage": "AD", "traits": ["Teamfight", "Frontline", "Skirmish"], "blind_safe": True},
    "Gwen": {"ddragon": "Gwen", "damage": "AP", "traits": ["Splitpush", "Scaling", "Skirmish"], "blind_safe": False},
    "Jayce": {"ddragon": "Jayce", "damage": "AD", "traits": ["Poke", "Early", "Siege"], "blind_safe": True},
    "Kennen": {"ddragon": "Kennen", "damage": "AP", "traits": ["Engage", "Teamfight", "Zone"], "blind_safe": True},
    "Fiora": {"ddragon": "Fiora", "damage": "AD", "traits": ["Splitpush", "Skirmish", "Scaling"], "blind_safe": False},
    "Gangplank": {"ddragon": "Gangplank", "damage": "AD", "traits": ["Scaling", "Global", "Zone"], "blind_safe": False},
    "Olaf": {"ddragon": "Olaf", "damage": "AD", "traits": ["Early", "Dive", "Skirmish"], "blind_safe": False},
    "Darius": {"ddragon": "Darius", "damage": "AD", "traits": ["Early", "Skirmish", "Frontline"], "blind_safe": False},
    "Malphite": {"ddragon": "Malphite", "damage": "AP", "traits": ["Engage", "Frontline", "Teamfight"], "blind_safe": False},
    "Cho'Gath": {"ddragon": "Chogath", "damage": "AP", "traits": ["Frontline", "Zone", "Scaling"], "blind_safe": False},
    "Volibear": {"ddragon": "Volibear", "damage": "MIXED", "traits": ["Early", "Dive", "Frontline"], "blind_safe": False},
    "Shen": {"ddragon": "Shen", "damage": "AP", "traits": ["Global", "Frontline", "Peel"], "blind_safe": True},
    "Sett": {"ddragon": "Sett", "damage": "AD", "traits": ["Frontline", "Engage", "Skirmish"], "blind_safe": False},
    "Riven": {"ddragon": "Riven", "damage": "AD", "traits": ["Skirmish", "Dive", "Splitpush"], "blind_safe": False},
    "Irelia": {"ddragon": "Irelia", "damage": "AD", "traits": ["Skirmish", "Dive", "Splitpush"], "blind_safe": False},
    "Pantheon": {"ddragon": "Pantheon", "damage": "AD", "traits": ["Early", "Pick", "Global"], "blind_safe": True},
    "Swain": {"ddragon": "Swain", "damage": "AP", "traits": ["Teamfight", "Zone", "Frontline"], "blind_safe": False},
    "Vladimir": {"ddragon": "Vladimir", "damage": "AP", "traits": ["Scaling", "Teamfight"], "blind_safe": False},
    "Kled": {"ddragon": "Kled", "damage": "AD", "traits": ["Engage", "Early", "Dive"], "blind_safe": False},
    "Dr. Mundo": {"ddragon": "DrMundo", "damage": "MIXED", "traits": ["Frontline", "Scaling"], "blind_safe": False},
    "Singed": {"ddragon": "Singed", "damage": "AP", "traits": ["Zone", "Engage", "Waveclear"], "blind_safe": False},
    "Illaoi": {"ddragon": "Illaoi", "damage": "AD", "traits": ["Splitpush", "Zone"], "blind_safe": False},
    "Yorick": {"ddragon": "Yorick", "damage": "AD", "traits": ["Splitpush", "Siege"], "blind_safe": False},
    "Tryndamere": {"ddragon": "Tryndamere", "damage": "AD", "traits": ["Splitpush", "Dive"], "blind_safe": False},
    "Quinn": {"ddragon": "Quinn", "damage": "AD", "traits": ["Pick", "Splitpush", "Early"], "blind_safe": False},
    "Udyr": {"ddragon": "Udyr", "damage": "MIXED", "traits": ["Frontline", "Waveclear", "Early"], "blind_safe": True},

    # Jungle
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
    "Graves": {"ddragon": "Graves", "damage": "AD", "traits": ["Skirmish", "Scaling", "Early"], "blind_safe": True},
    "Kindred": {"ddragon": "Kindred", "damage": "AD", "traits": ["Scaling", "Skirmish", "Peel"], "blind_safe": False},
    "Lillia": {"ddragon": "Lillia", "damage": "AP", "traits": ["Scaling", "Teamfight", "Engage"], "blind_safe": True},
    "Brand": {"ddragon": "Brand", "damage": "AP", "traits": ["Teamfight", "Zone", "Waveclear"], "blind_safe": True},
    "Elise": {"ddragon": "Elise", "damage": "AP", "traits": ["Early", "Pick", "Dive"], "blind_safe": False},
    "Hecarim": {"ddragon": "Hecarim", "damage": "AD", "traits": ["Engage", "Dive", "Skirmish"], "blind_safe": False},
    "Rek'Sai": {"ddragon": "RekSai", "damage": "AD", "traits": ["Early", "Pick", "Dive"], "blind_safe": False},
    "Trundle": {"ddragon": "Trundle", "damage": "AD", "traits": ["Early", "Frontline", "Objective"], "blind_safe": False},
    "Fiddlesticks": {"ddragon": "Fiddlesticks", "damage": "AP", "traits": ["Engage", "Teamfight", "Zone"], "blind_safe": False},
    "Jarvan IV": {"ddragon": "JarvanIV", "damage": "AD", "traits": ["Engage", "Early", "Frontline"], "blind_safe": True},
    "Wukong": {"ddragon": "MonkeyKing", "damage": "AD", "traits": ["Engage", "Teamfight", "Skirmish"], "blind_safe": True},
    "Bel'Veth": {"ddragon": "Belveth", "damage": "AD", "traits": ["Early", "Skirmish", "Objective"], "blind_safe": False},
    "Shyvana": {"ddragon": "Shyvana", "damage": "MIXED", "traits": ["Objective", "Scaling", "Zone"], "blind_safe": False},
    "Amumu": {"ddragon": "Amumu", "damage": "AP", "traits": ["Engage", "Frontline", "Teamfight"], "blind_safe": False},
    "Rammus": {"ddragon": "Rammus", "damage": "AP", "traits": ["Engage", "Frontline", "Pick"], "blind_safe": False},
    "Kha'Zix": {"ddragon": "Khazix", "damage": "AD", "traits": ["Pick", "Skirmish"], "blind_safe": False},
    "Rengar": {"ddragon": "Rengar", "damage": "AD", "traits": ["Pick", "Dive"], "blind_safe": False},
    "Diana": {"ddragon": "Diana", "damage": "AP", "traits": ["Engage", "Dive", "Teamfight"], "blind_safe": False},
    "Ekko": {"ddragon": "Ekko", "damage": "AP", "traits": ["Pick", "Dive", "Skirmish"], "blind_safe": False},
    "Briar": {"ddragon": "Briar", "damage": "AD", "traits": ["Dive", "Pick", "Skirmish"], "blind_safe": False},
    "Warwick": {"ddragon": "Warwick", "damage": "MIXED", "traits": ["Skirmish", "Dive", "Early"], "blind_safe": False},

    # Mid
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
    "Viktor": {"ddragon": "Viktor", "damage": "AP", "traits": ["Waveclear", "Scaling", "Zone"], "blind_safe": True},
    "Ryze": {"ddragon": "Ryze", "damage": "AP", "traits": ["Waveclear", "Scaling", "Global"], "blind_safe": False},
    "Lissandra": {"ddragon": "Lissandra", "damage": "AP", "traits": ["Engage", "Pick", "Waveclear"], "blind_safe": False},
    "Twisted Fate": {"ddragon": "TwistedFate", "damage": "AP", "traits": ["Global", "Pick", "Waveclear"], "blind_safe": True},
    "Zoe": {"ddragon": "Zoe", "damage": "AP", "traits": ["Poke", "Pick", "Early"], "blind_safe": False},
    "Xerath": {"ddragon": "Xerath", "damage": "AP", "traits": ["Poke", "Waveclear", "Siege"], "blind_safe": False},
    "Veigar": {"ddragon": "Veigar", "damage": "AP", "traits": ["Scaling", "Zone"], "blind_safe": False},
    "Yasuo": {"ddragon": "Yasuo", "damage": "AD", "traits": ["Skirmish", "Dive", "Teamfight"], "blind_safe": False},
    "Katarina": {"ddragon": "Katarina", "damage": "AP", "traits": ["Dive", "Reset", "Skirmish"], "blind_safe": False},
    "Fizz": {"ddragon": "Fizz", "damage": "AP", "traits": ["Pick", "Dive"], "blind_safe": False},
    "Annie": {"ddragon": "Annie", "damage": "AP", "traits": ["Engage", "Pick", "Teamfight"], "blind_safe": False},
    "Anivia": {"ddragon": "Anivia", "damage": "AP", "traits": ["Waveclear", "Zone", "Scaling"], "blind_safe": False},
    "Mel": {"ddragon": "Mel", "damage": "AP", "traits": ["Poke", "Waveclear", "Zone"], "blind_safe": True},
    "Vex": {"ddragon": "Vex", "damage": "AP", "traits": ["Engage", "Pick", "Waveclear"], "blind_safe": False},
    "Malzahar": {"ddragon": "Malzahar", "damage": "AP", "traits": ["Waveclear", "Pick"], "blind_safe": False},
    "Talon": {"ddragon": "Talon", "damage": "AD", "traits": ["Pick", "Early", "Roam"], "blind_safe": False},
    "Zed": {"ddragon": "Zed", "damage": "AD", "traits": ["Pick", "Splitpush"], "blind_safe": False},
    "Locke": {"ddragon": "Locke", "damage": "AP", "traits": ["Dive", "Pick", "Skirmish"], "blind_safe": False},
    "Kassadin": {"ddragon": "Kassadin", "damage": "AP", "traits": ["Scaling", "Dive", "Pick"], "blind_safe": False},

    # Bot / ADC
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
    "Lucian": {"ddragon": "Lucian", "damage": "AD", "traits": ["Early", "Skirmish"], "blind_safe": True},
    "Aphelios": {"ddragon": "Aphelios", "damage": "AD", "traits": ["Scaling", "Teamfight"], "blind_safe": False},
    "Jinx": {"ddragon": "Jinx", "damage": "AD", "traits": ["Scaling", "Reset", "Siege"], "blind_safe": False},
    "Kog'Maw": {"ddragon": "KogMaw", "damage": "MIXED", "traits": ["Scaling", "Poke"], "blind_safe": False},
    "Twitch": {"ddragon": "Twitch", "damage": "AD", "traits": ["Pick", "Scaling", "Teamfight"], "blind_safe": False},
    "Miss Fortune": {"ddragon": "MissFortune", "damage": "AD", "traits": ["Teamfight", "Early", "Zone"], "blind_safe": True},
    "Samira": {"ddragon": "Samira", "damage": "AD", "traits": ["Dive", "Reset", "Skirmish"], "blind_safe": False},
    "Nilah": {"ddragon": "Nilah", "damage": "AD", "traits": ["Dive", "Scaling", "Teamfight"], "blind_safe": False},
    "Vayne": {"ddragon": "Vayne", "damage": "AD", "traits": ["Scaling", "Skirmish"], "blind_safe": False},
    "Senna": {"ddragon": "Senna", "damage": "AD", "traits": ["Poke", "Utility", "Scaling"], "blind_safe": True},
    "Yunara": {"ddragon": "Yunara", "damage": "AD", "traits": ["Scaling", "Teamfight"], "blind_safe": True},

    # Support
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
    "Thresh": {"ddragon": "Thresh", "damage": "UTIL", "traits": ["Pick", "Peel", "Utility"], "blind_safe": True},
    "Blitzcrank": {"ddragon": "Blitzcrank", "damage": "UTIL", "traits": ["Pick", "Early"], "blind_safe": False},
    "Lulu": {"ddragon": "Lulu", "damage": "UTIL", "traits": ["Peel", "Scaling", "Utility"], "blind_safe": True},
    "Karma": {"ddragon": "Karma", "damage": "AP", "traits": ["Poke", "Early", "Utility"], "blind_safe": True},
    "Milio": {"ddragon": "Milio", "damage": "UTIL", "traits": ["Peel", "Scaling", "Utility"], "blind_safe": True},
    "Janna": {"ddragon": "Janna", "damage": "UTIL", "traits": ["Peel", "Utility"], "blind_safe": False},
    "Nami": {"ddragon": "Nami", "damage": "UTIL", "traits": ["Peel", "Early", "Utility"], "blind_safe": True},
    "Yuumi": {"ddragon": "Yuumi", "damage": "UTIL", "traits": ["Peel", "Scaling"], "blind_safe": False},
    "Morgana": {"ddragon": "Morgana", "damage": "AP", "traits": ["Pick", "Peel", "Zone"], "blind_safe": False},
    "Garen": {"ddragon": "Garen", "damage": "AD", "traits": ["Frontline", "SideLane", "Early"], "blind_safe": False},
    "Nasus": {"ddragon": "Nasus", "damage": "AD", "traits": ["Frontline", "Scaling", "SideLane"], "blind_safe": False},
    "Naafiri": {"ddragon": "Naafiri", "damage": "AD", "traits": ["Dive", "Pick", "Skirmish"], "blind_safe": False},
    "Qiyana": {"ddragon": "Qiyana", "damage": "AD", "traits": ["Dive", "Pick", "Teamfight"], "blind_safe": False},
    "Zaahen": {"ddragon": "Zaahen", "damage": "AD", "traits": ["Skirmish", "Frontline", "Dive"], "blind_safe": True},
    "Taric": {"ddragon": "Taric", "damage": "UTIL", "traits": ["Peel", "Frontline", "Teamfight"], "blind_safe": False},
    "Seraphine": {"ddragon": "Seraphine", "damage": "AP", "traits": ["Waveclear", "Teamfight", "Utility"], "blind_safe": True},
    "Lux": {"ddragon": "Lux", "damage": "AP", "traits": ["Poke", "Pick", "Siege"], "blind_safe": False},
    "Zilean": {"ddragon": "Zilean", "damage": "UTIL", "traits": ["Peel", "Scaling", "Utility"], "blind_safe": False},
    "Soraka": {"ddragon": "Soraka", "damage": "UTIL", "traits": ["Peel", "Scaling"], "blind_safe": False},
    "Sona": {"ddragon": "Sona", "damage": "UTIL", "traits": ["Scaling", "Teamfight", "Utility"], "blind_safe": False},
}


def get_champ_meta(name: str) -> ChampMeta:
    if name in CHAMPION_META:
        return CHAMPION_META[name]
    for k, v in CHAMPION_META.items():
        if k.lower() == name.strip().lower():
            return v
    key = "".join(ch for ch in name if ch.isalnum())
    return {"ddragon": key, "damage": "AD", "traits": ["Flex"], "blind_safe": True}


FLEX_ROLE_MAP: Dict[str, List[str]] = {
    "Aurora": ["MID", "TOP"],
    "Yone": ["MID", "TOP"],
    "Jayce": ["TOP", "MID"],
    "K'Sante": ["TOP", "MID"],
    "Poppy": ["JGL", "SUP", "TOP"],
    "Neeko": ["MID", "SUP"],
    "Gragas": ["TOP", "JGL", "MID"],
    "Smolder": ["MID", "BOT"],
    "Corki": ["MID", "BOT"],
    "Tristana": ["MID", "BOT"],
    "Maokai": ["JGL", "SUP"],
    "Pantheon": ["JGL", "TOP", "SUP"],
    "Sylas": ["MID", "JGL"],
    "Akali": ["MID", "TOP"],
    "Galio": ["MID", "TOP", "SUP"],
    "Seraphine": ["SUP", "BOT", "MID"],
    "Ashe": ["BOT", "SUP"],
    "Rumble": ["TOP", "JGL"],
    "Sejuani": ["JGL", "TOP"],
    "Jax": ["TOP", "JGL"],
    "Ambessa": ["TOP", "JGL"],
    "Camille": ["TOP", "SUP"],
    "Twisted Fate": ["MID", "TOP"],
    "Taliyah": ["MID", "JGL"],
    "Brand": ["JGL", "SUP", "MID"],
    "Zyra": ["JGL", "SUP"],
    "Hwei": ["MID", "SUP", "BOT"],
    "Swain": ["MID", "SUP", "TOP"],
}


def get_champ_flex_roles(name: str) -> List[str]:
    if name in FLEX_ROLE_MAP:
        return list(FLEX_ROLE_MAP[name])
    for k, roles in FLEX_ROLE_MAP.items():
        if k.lower() == name.strip().lower():
            return list(roles)
    return []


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
    teamfight_score = 0
    pick_dive_score = 0
    poke_siege_score = 0
    split_score = 0
    front_to_back_score = 0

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
            teamfight_score += 2
        if "Teamfight" in traits or "Zone" in traits:
            teamfight_score += 2
        if "Frontline" in traits:
            frontline += 1
            front_to_back_score += 1
        if "Waveclear" in traits:
            waveclear += 1
            poke_siege_score += 1
        if "Scaling" in traits:
            scaling += 1
            front_to_back_score += 2
        if "Peel" in traits:
            front_to_back_score += 2
        if "Early" in traits:
            early += 1
        if traits & {"Pick", "Dive", "Skirmish", "Reset"}:
            pick_dive_score += 2
        if traits & {"Poke", "Siege"}:
            poke_siege_score += 2
        if traits & {"Splitpush", "Global", "SideLane"}:
            split_score += 2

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

    if n < 2:
        win_condition = "Developing"
        tempo_window = "Pending picks"
    else:
        buckets = [
            ("Teamfight Engage", teamfight_score),
            ("Pick & Dive", pick_dive_score),
            ("Poke & Siege", poke_siege_score),
            ("1-3-1 Splitpush", split_score),
            ("Scaling Front-to-Back", front_to_back_score),
        ]
        top_score = max(score for _, score in buckets)
        if top_score <= 0:
            win_condition = "Unclassified / Balanced"
            tempo_window = "Standard Curve"
        else:
            win_condition = max(buckets, key=lambda b: b[1])[0]
            if early >= scaling + 2:
                tempo_window = "Early-Mid Tempo"
            elif scaling >= early + 2:
                tempo_window = "Late Scaling"
            else:
                tempo_window = "Balanced Curve"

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
        "win_condition": win_condition,
        "tempo_window": tempo_window,
        "warnings": warnings,
    }
