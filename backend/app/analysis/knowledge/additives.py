"""Food additive reference data (E numbers / INS codes).

Concern levels are deliberately conservative and every non-trivial level carries a short,
factual note about the regulatory or scientific status it is based on.
"""

from __future__ import annotations

from typing import NamedTuple


class AdditiveDef(NamedTuple):
    name: str
    category: str
    concern: str = "none"
    note: str | None = None


_SOUTHAMPTON = "The EU requires a warning that it 'may have an adverse effect on activity and attention in children'."
_POLYOL = "Large amounts can have a laxative effect."

ADDITIVES: dict[str, AdditiveDef] = {
    # Colours
    "100": AdditiveDef("Curcumin", "colour"),
    "101": AdditiveDef("Riboflavin", "colour"),
    "102": AdditiveDef("Tartrazine", "colour", "moderate", _SOUTHAMPTON),
    "104": AdditiveDef("Quinoline yellow", "colour", "moderate", _SOUTHAMPTON),
    "110": AdditiveDef("Sunset yellow FCF", "colour", "moderate", _SOUTHAMPTON),
    "120": AdditiveDef("Carmine (cochineal)", "colour", "low", "Made from insects; not vegetarian."),
    "122": AdditiveDef("Carmoisine", "colour", "moderate", _SOUTHAMPTON),
    "123": AdditiveDef("Amaranth", "colour", "moderate", "Not permitted as a food colour in the USA."),
    "124": AdditiveDef("Ponceau 4R", "colour", "moderate", _SOUTHAMPTON),
    "127": AdditiveDef(
        "Erythrosine", "colour", "moderate", "The US FDA revoked its authorisation for food use in 2025."
    ),
    "129": AdditiveDef("Allura red AC", "colour", "moderate", _SOUTHAMPTON),
    "131": AdditiveDef("Patent blue V", "colour", "low"),
    "132": AdditiveDef("Indigo carmine", "colour", "low"),
    "133": AdditiveDef("Brilliant blue FCF", "colour", "low"),
    "140": AdditiveDef("Chlorophylls", "colour"),
    "141": AdditiveDef("Copper chlorophyll", "colour"),
    "142": AdditiveDef("Green S", "colour", "low"),
    "150a": AdditiveDef("Plain caramel", "colour"),
    "150b": AdditiveDef("Caustic sulphite caramel", "colour"),
    "150c": AdditiveDef("Ammonia caramel", "colour", "low", "Can contain 4-MEI, a by-product limited by regulators."),
    "150d": AdditiveDef(
        "Sulphite ammonia caramel", "colour", "low", "Can contain 4-MEI, a by-product limited by regulators."
    ),
    "150": AdditiveDef("Caramel colour", "colour"),
    "160a": AdditiveDef("Carotenes", "colour"),
    "160b": AdditiveDef("Annatto", "colour"),
    "160c": AdditiveDef("Paprika extract", "colour"),
    "162": AdditiveDef("Beetroot red", "colour"),
    "163": AdditiveDef("Anthocyanins", "colour"),
    "170": AdditiveDef("Calcium carbonate", "colour / acidity regulator"),
    "171": AdditiveDef(
        "Titanium dioxide", "colour", "high", "No longer authorised as a food additive in the EU since 2022."
    ),
    # Preservatives
    "200": AdditiveDef("Sorbic acid", "preservative"),
    "202": AdditiveDef("Potassium sorbate", "preservative"),
    "210": AdditiveDef("Benzoic acid", "preservative", "low"),
    "211": AdditiveDef(
        "Sodium benzoate", "preservative", "low", "Can form small amounts of benzene together with vitamin C."
    ),
    "212": AdditiveDef("Potassium benzoate", "preservative", "low"),
    "220": AdditiveDef(
        "Sulphur dioxide", "preservative", "low", "Can trigger reactions in people sensitive to sulphites."
    ),
    "221": AdditiveDef(
        "Sodium sulphite", "preservative", "low", "Can trigger reactions in people sensitive to sulphites."
    ),
    "223": AdditiveDef(
        "Sodium metabisulphite", "preservative", "low", "Can trigger reactions in people sensitive to sulphites."
    ),
    "224": AdditiveDef(
        "Potassium metabisulphite", "preservative", "low", "Can trigger reactions in people sensitive to sulphites."
    ),
    "249": AdditiveDef(
        "Potassium nitrite", "preservative", "moderate", "Nitrites in processed meat can form nitrosamines."
    ),
    "250": AdditiveDef(
        "Sodium nitrite", "preservative", "moderate", "Nitrites in processed meat can form nitrosamines."
    ),
    "251": AdditiveDef(
        "Sodium nitrate", "preservative", "moderate", "Nitrates in processed meat can form nitrosamines."
    ),
    "252": AdditiveDef(
        "Potassium nitrate", "preservative", "moderate", "Nitrates in processed meat can form nitrosamines."
    ),
    "260": AdditiveDef("Acetic acid", "acidity regulator"),
    "270": AdditiveDef("Lactic acid", "acidity regulator"),
    "280": AdditiveDef("Propionic acid", "preservative"),
    "281": AdditiveDef("Sodium propionate", "preservative"),
    "282": AdditiveDef("Calcium propionate", "preservative"),
    "296": AdditiveDef("Malic acid", "acidity regulator"),
    # Antioxidants & acidity regulators
    "300": AdditiveDef("Ascorbic acid (vitamin C)", "antioxidant"),
    "301": AdditiveDef("Sodium ascorbate", "antioxidant"),
    "306": AdditiveDef("Tocopherols (vitamin E)", "antioxidant"),
    "307": AdditiveDef("Alpha-tocopherol", "antioxidant"),
    "319": AdditiveDef("TBHQ", "antioxidant", "low", "Synthetic antioxidant with a strict daily intake limit."),
    "320": AdditiveDef(
        "BHA", "antioxidant", "moderate", "Classified by IARC as possibly carcinogenic to humans (Group 2B)."
    ),
    "321": AdditiveDef("BHT", "antioxidant", "low", "Synthetic antioxidant with a strict daily intake limit."),
    "322": AdditiveDef("Lecithins", "emulsifier"),
    "325": AdditiveDef("Sodium lactate", "acidity regulator"),
    "330": AdditiveDef("Citric acid", "acidity regulator"),
    "331": AdditiveDef("Sodium citrates", "acidity regulator"),
    "332": AdditiveDef("Potassium citrates", "acidity regulator"),
    "333": AdditiveDef("Calcium citrates", "acidity regulator"),
    "334": AdditiveDef("Tartaric acid", "acidity regulator"),
    "338": AdditiveDef("Phosphoric acid", "acidity regulator"),
    "339": AdditiveDef("Sodium phosphates", "acidity regulator"),
    "340": AdditiveDef("Potassium phosphates", "acidity regulator"),
    "341": AdditiveDef("Calcium phosphates", "acidity regulator"),
    # Thickeners, stabilisers, emulsifiers
    "400": AdditiveDef("Alginic acid", "thickener"),
    "401": AdditiveDef("Sodium alginate", "thickener"),
    "406": AdditiveDef("Agar", "thickener"),
    "407": AdditiveDef(
        "Carrageenan", "thickener", "low", "Some studies link it to gut inflammation; evidence is debated."
    ),
    "410": AdditiveDef("Locust bean gum", "thickener"),
    "412": AdditiveDef("Guar gum", "thickener"),
    "414": AdditiveDef("Gum arabic", "thickener"),
    "415": AdditiveDef("Xanthan gum", "thickener"),
    "420": AdditiveDef("Sorbitol", "sweetener (polyol)", "low", _POLYOL),
    "421": AdditiveDef("Mannitol", "sweetener (polyol)", "low", _POLYOL),
    "422": AdditiveDef("Glycerol", "humectant"),
    "433": AdditiveDef(
        "Polysorbate 80", "emulsifier", "low", "Some studies link certain emulsifiers to gut microbiome changes."
    ),
    "440": AdditiveDef("Pectin", "gelling agent"),
    "450": AdditiveDef("Diphosphates", "raising agent"),
    "451": AdditiveDef("Triphosphates", "stabiliser"),
    "452": AdditiveDef("Polyphosphates", "stabiliser"),
    "460": AdditiveDef("Cellulose", "thickener"),
    "466": AdditiveDef(
        "Carboxymethyl cellulose",
        "thickener",
        "low",
        "Some studies link certain emulsifiers to gut microbiome changes.",
    ),
    "471": AdditiveDef("Mono- and diglycerides of fatty acids", "emulsifier"),
    "472e": AdditiveDef("DATEM", "emulsifier"),
    "476": AdditiveDef("Polyglycerol polyricinoleate (PGPR)", "emulsifier"),
    "481": AdditiveDef("Sodium stearoyl lactylate", "emulsifier"),
    "482": AdditiveDef("Calcium stearoyl lactylate", "emulsifier"),
    "491": AdditiveDef("Sorbitan monostearate", "emulsifier"),
    # Raising agents, anti-caking
    "500": AdditiveDef("Sodium carbonates", "raising agent"),
    "500ii": AdditiveDef("Sodium bicarbonate (baking soda)", "raising agent"),
    "501": AdditiveDef("Potassium carbonates", "raising agent"),
    "503": AdditiveDef("Ammonium carbonates", "raising agent"),
    "503ii": AdditiveDef("Ammonium bicarbonate", "raising agent"),
    "504": AdditiveDef("Magnesium carbonates", "anti-caking agent"),
    "508": AdditiveDef("Potassium chloride", "salt substitute"),
    "551": AdditiveDef("Silicon dioxide", "anti-caking agent"),
    # Flavour enhancers
    "620": AdditiveDef("Glutamic acid", "flavour enhancer", "low"),
    "621": AdditiveDef(
        "Monosodium glutamate (MSG)",
        "flavour enhancer",
        "low",
        "Considered safe by regulators; some people report sensitivity.",
    ),
    "627": AdditiveDef("Disodium guanylate", "flavour enhancer", "low"),
    "631": AdditiveDef("Disodium inosinate", "flavour enhancer", "low"),
    "635": AdditiveDef("Disodium 5'-ribonucleotides", "flavour enhancer", "low"),
    # Glazing agents & sweeteners
    "901": AdditiveDef("Beeswax", "glazing agent"),
    "903": AdditiveDef("Carnauba wax", "glazing agent"),
    "904": AdditiveDef("Shellac", "glazing agent"),
    "950": AdditiveDef("Acesulfame K", "sweetener", "low"),
    "951": AdditiveDef(
        "Aspartame",
        "sweetener",
        "moderate",
        "IARC classified it as possibly carcinogenic (Group 2B) in 2023; unsuitable for people with PKU.",
    ),
    "952": AdditiveDef("Cyclamates", "sweetener", "moderate", "Not permitted in the USA."),
    "954": AdditiveDef("Saccharin", "sweetener", "low"),
    "955": AdditiveDef("Sucralose", "sweetener", "low"),
    "960": AdditiveDef("Steviol glycosides (stevia)", "sweetener"),
    "965": AdditiveDef("Maltitol", "sweetener (polyol)", "low", _POLYOL),
    "967": AdditiveDef("Xylitol", "sweetener (polyol)", "low", _POLYOL),
    "968": AdditiveDef("Erythritol", "sweetener (polyol)", "low", _POLYOL),
    # Modified starches & others
    "1200": AdditiveDef("Polydextrose", "bulking agent"),
    "1404": AdditiveDef("Oxidised starch", "modified starch"),
    "1412": AdditiveDef("Distarch phosphate", "modified starch"),
    "1414": AdditiveDef("Acetylated distarch phosphate", "modified starch"),
    "1422": AdditiveDef("Acetylated distarch adipate", "modified starch"),
    "1442": AdditiveDef("Hydroxypropyl distarch phosphate", "modified starch"),
    "1450": AdditiveDef("Starch sodium octenyl succinate", "modified starch"),
}

# Additives often listed by name instead of code.
NAME_TO_CODE: dict[str, str] = {
    "tartrazine": "102",
    "yellow 5": "102",
    "sunset yellow": "110",
    "yellow 6": "110",
    "carmoisine": "122",
    "ponceau": "124",
    "allura red": "129",
    "red 40": "129",
    "erythrosine": "127",
    "red 3": "127",
    "brilliant blue": "133",
    "blue 1": "133",
    "indigo carmine": "132",
    "carmine": "120",
    "cochineal": "120",
    "caramel colour": "150",
    "caramel color": "150",
    "titanium dioxide": "171",
    "annatto": "160b",
    "paprika extract": "160c",
    "beetroot red": "162",
    "potassium sorbate": "202",
    "sorbic acid": "200",
    "sodium benzoate": "211",
    "potassium benzoate": "212",
    "benzoic acid": "210",
    "sulphur dioxide": "220",
    "sulfur dioxide": "220",
    "sodium metabisulphite": "223",
    "sodium metabisulfite": "223",
    "potassium metabisulphite": "224",
    "sodium nitrite": "250",
    "potassium nitrite": "249",
    "sodium nitrate": "251",
    "calcium propionate": "282",
    "ascorbic acid": "300",
    "tocopherol": "306",
    "tocopherols": "306",
    "tbhq": "319",
    "bha": "320",
    "butylated hydroxyanisole": "320",
    "bht": "321",
    "butylated hydroxytoluene": "321",
    "lecithin": "322",
    "soy lecithin": "322",
    "soya lecithin": "322",
    "sunflower lecithin": "322",
    "citric acid": "330",
    "sodium citrate": "331",
    "phosphoric acid": "338",
    "carrageenan": "407",
    "locust bean gum": "410",
    "guar gum": "412",
    "gum arabic": "414",
    "xanthan gum": "415",
    "xanthan": "415",
    "sorbitol": "420",
    "glycerol": "422",
    "glycerine": "422",
    "polysorbate 80": "433",
    "pectin": "440",
    "carboxymethyl cellulose": "466",
    "cellulose gum": "466",
    "mono and diglycerides": "471",
    "mono- and diglycerides": "471",
    "sodium bicarbonate": "500ii",
    "baking soda": "500ii",
    "ammonium bicarbonate": "503ii",
    "silicon dioxide": "551",
    "monosodium glutamate": "621",
    "msg": "621",
    "disodium guanylate": "627",
    "disodium inosinate": "631",
    "acesulfame": "950",
    "acesulfame potassium": "950",
    "aspartame": "951",
    "saccharin": "954",
    "sucralose": "955",
    "steviol glycosides": "960",
    "stevia": "960",
    "maltitol": "965",
    "xylitol": "967",
    "erythritol": "968",
    "polydextrose": "1200",
    "shellac": "904",
    "beeswax": "901",
    "carnauba wax": "903",
}

# Words that tell us a bare number in brackets is an additive code: "Emulsifier (322, 471)".
CLASS_WORDS = (
    "emulsifier",
    "emulsifiers",
    "stabiliser",
    "stabilizer",
    "stabilisers",
    "stabilizers",
    "thickener",
    "thickeners",
    "thickening agent",
    "colour",
    "color",
    "colours",
    "colors",
    "raising agent",
    "raising agents",
    "leavening",
    "leavening agent",
    "acidity regulator",
    "acidity regulators",
    "acidulant",
    "acidulants",
    "antioxidant",
    "antioxidants",
    "preservative",
    "preservatives",
    "flavour enhancer",
    "flavor enhancer",
    "flavour enhancers",
    "flavor enhancers",
    "sweetener",
    "sweeteners",
    "anticaking agent",
    "anti-caking agent",
    "anticaking agents",
    "humectant",
    "gelling agent",
    "firming agent",
    "glazing agent",
    "improver",
    "flour treatment agent",
    "dough conditioner",
    "bulking agent",
    "acid",
    "permitted",
)


def category_for_code(base: int) -> str:
    """A best-guess category from the numbering scheme, for codes not in our table."""
    if 100 <= base < 200:
        return "colour"
    if 200 <= base < 300:
        return "preservative"
    if 300 <= base < 400:
        return "antioxidant / acidity regulator"
    if 400 <= base < 500:
        return "thickener / emulsifier"
    if 500 <= base < 600:
        return "acidity regulator / anti-caking agent"
    if 600 <= base < 700:
        return "flavour enhancer"
    if 900 <= base < 1000:
        return "sweetener / glazing agent"
    if 1400 <= base < 1500:
        return "modified starch"
    return "additive"
