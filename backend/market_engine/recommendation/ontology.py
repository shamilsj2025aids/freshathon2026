from __future__ import annotations

import re
from typing import Iterable

from market_engine.models.base_features import normalize_product_category

VARIANT_LABELS = {"value": "Value", "core": "Core", "premium": "Signature"}


def _tokenize(value: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(value).lower())
    return {token for token in cleaned.split() if token}


def _stable_seed(value: str) -> int:
    return sum(ord(character) for character in str(value))


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


CATEGORY_SPECS: dict[str, dict[str, object]] = {
    "electronics_computing": {
        "label": "Electronics > Computing",
        "family": "electronics",
        "tokens": {
            "electronics",
            "computing",
            "computer",
            "computers",
            "pc",
            "pcs",
            "laptop",
            "notebook",
            "macbook",
            "desktop",
            "gaming",
            "monitor",
            "informatica",
            "productivity",
        },
        "phrases": ("macbook", "laptop", "notebook", "gaming laptop", "desktop pc", "informatica"),
        "brands": ("Samsung", "Dell", "Lenovo", "HP", "Asus", "Acer", "Apple", "MSI"),
        "models": ("Galaxy Book", "XPS", "ThinkPad", "Pavilion", "Zenbook", "Swift", "MacBook Air", "Prestige"),
        "intent_tags": {"tech", "gadgets", "creator", "productivity", "comparison", "review"},
    },
    "electronics_mobile": {
        "label": "Electronics > Mobile",
        "family": "electronics",
        "tokens": {
            "electronics",
            "mobile",
            "phone",
            "smartphone",
            "iphone",
            "galaxy",
            "pixel",
            "android",
            "oneplus",
            "redmi",
            "mobilephone",
        },
        "phrases": ("smart phone", "smartphone", "mobile phone", "iphone", "galaxy phone", "oneplus"),
        "brands": ("Apple", "Samsung", "Google", "OnePlus", "Xiaomi", "Nothing", "Motorola"),
        "models": ("iPhone", "Galaxy S", "Pixel", "Nord", "Redmi Note", "Phone", "Moto G"),
        "intent_tags": {"tech", "gadgets", "mobile", "camera", "creator", "comparison", "review"},
    },
    "electronics_audio": {
        "label": "Electronics > Audio",
        "family": "electronics",
        "tokens": {
            "electronics",
            "audio",
            "headphone",
            "headphones",
            "earbud",
            "earbuds",
            "speaker",
            "soundbar",
            "mic",
            "microphone",
            "podcast",
        },
        "phrases": ("wireless earbuds", "noise cancelling", "bluetooth speaker", "head phones"),
        "brands": ("Sony", "Apple", "Samsung", "Bose", "JBL", "Anker"),
        "models": ("WH-1000XM", "AirPods", "Galaxy Buds", "QuietComfort", "Tune", "Soundcore Liberty"),
        "intent_tags": {"tech", "audio", "gadgets", "music", "creator", "review"},
    },
    "electronics_wearables": {
        "label": "Electronics > Wearables",
        "family": "electronics",
        "tokens": {
            "electronics",
            "wearable",
            "watch",
            "smartwatch",
            "band",
            "fitnesswatch",
            "tracker",
            "fitbit",
        },
        "phrases": ("smart watch", "fitness band", "wearable tech"),
        "brands": ("Apple", "Samsung", "Fitbit", "Amazfit", "Garmin"),
        "models": ("Watch", "Galaxy Watch", "Sense", "GTR", "Forerunner"),
        "intent_tags": {"tech", "wearable", "fitness", "health", "gadgets", "review"},
    },
    "electronics_accessories": {
        "label": "Electronics > Accessories",
        "family": "electronics",
        "tokens": {
            "electronics",
            "accessory",
            "accessories",
            "charger",
            "cable",
            "adapter",
            "mouse",
            "keyboard",
            "webcam",
            "hub",
            "dock",
            "case",
            "acessorios",
        },
        "phrases": ("usb c", "wireless mouse", "laptop accessory", "keyboard mouse"),
        "brands": ("Logitech", "Anker", "Belkin", "Samsung", "HP", "Dell"),
        "models": ("MX Mouse", "USB-C Hub", "Power Adapter", "Wireless Keyboard", "Travel Dock", "Slim Case"),
        "intent_tags": {"tech", "accessories", "productivity", "creator", "desksetup"},
    },
    "home_kitchen": {
        "label": "Home > Kitchen",
        "family": "home",
        "tokens": {
            "home",
            "kitchen",
            "cooker",
            "cooker",
            "cookware",
            "appliance",
            "mixer",
            "grinder",
            "airfryer",
            "pan",
            "pot",
            "lunch",
            "tableware",
        },
        "phrases": ("air fryer", "mixer grinder", "pressure cooker", "kitchen appliance"),
        "brands": ("Prestige", "Philips", "Pigeon", "Bosch", "Panasonic", "Tefal"),
        "models": ("Air Fryer", "Mixer Grinder", "Pressure Cooker", "Induction Cooktop", "Cookware Set", "Lunch Box"),
        "intent_tags": {"kitchen", "cooking", "home", "family", "utility", "recipe"},
    },
    "home_living": {
        "label": "Home > Living",
        "family": "home",
        "tokens": {
            "home",
            "living",
            "decor",
            "furniture",
            "chair",
            "table",
            "sofa",
            "lamp",
            "storage",
            "organizer",
        },
        "phrases": ("home decor", "living room", "accent chair", "floor lamp"),
        "brands": ("Ikea", "Home Centre", "Urban Ladder", "West Elm", "Nilkamal"),
        "models": ("Accent Chair", "Floor Lamp", "Storage Unit", "Coffee Table", "Decor Set", "Bookshelf"),
        "intent_tags": {"home", "decor", "lifestyle", "family", "minimal"},
    },
    "home_bedding": {
        "label": "Home > Bedding",
        "family": "home",
        "tokens": {
            "home",
            "bedding",
            "bed",
            "bedsheet",
            "sheet",
            "blanket",
            "comforter",
            "towel",
            "bath",
            "bathroom",
            "cama",
            "banho",
        },
        "phrases": ("bed sheet", "bath towel", "comforter set", "bedding set"),
        "brands": ("Bombay Dyeing", "Spaces", "HomeTown", "Ikea", "Ddecor"),
        "models": ("Bedsheet Set", "Bath Towel Set", "Comforter", "Blanket", "Premium Linen Set"),
        "intent_tags": {"home", "comfort", "family", "decor", "softfurnishing"},
    },
    "fashion_clothing": {
        "label": "Fashion > Clothing",
        "family": "fashion",
        "tokens": {
            "fashion",
            "clothing",
            "shirt",
            "tshirt",
            "tee",
            "hoodie",
            "jeans",
            "dress",
            "kurta",
            "apparel",
            "wear",
        },
        "phrases": ("t shirt", "casual wear", "fashion apparel", "party dress"),
        "brands": ("Zara", "H&M", "Uniqlo", "Levi's", "Adidas", "Nike"),
        "models": ("Everyday Tee", "Slim Fit Shirt", "Urban Hoodie", "Classic Jeans", "Seasonal Dress"),
        "intent_tags": {"fashion", "style", "lifestyle", "lookbook", "outfit"},
    },
    "fashion_accessories": {
        "label": "Fashion > Accessories",
        "family": "fashion",
        "tokens": {
            "fashion",
            "accessory",
            "bag",
            "backpack",
            "luggage",
            "travel",
            "wallet",
            "belt",
            "shoe",
            "shoes",
            "sneaker",
            "jumbo",
        },
        "phrases": ("travel bag", "fashion accessories", "back pack", "sneaker drop"),
        "brands": ("Nike", "Adidas", "Puma", "Wildcraft", "Samsonite", "American Tourister"),
        "models": ("Classic Sneaker", "Travel Backpack", "Cabin Trolley", "Urban Duffel", "Leather Wallet"),
        "intent_tags": {"fashion", "style", "travel", "bag", "accessories", "utility"},
    },
    "beauty_personal_care": {
        "label": "Beauty > Personal Care",
        "family": "beauty",
        "tokens": {
            "beauty",
            "personal",
            "care",
            "skincare",
            "serum",
            "cream",
            "cleanser",
            "makeup",
            "perfume",
            "shampoo",
            "soap",
            "lotion",
            "beleza",
        },
        "phrases": ("skin care", "hair care", "beauty routine", "personal care"),
        "brands": ("L'Oreal", "Nivea", "Dove", "Cetaphil", "Maybelline", "Minimalist"),
        "models": ("Hydra Serum", "Repair Shampoo", "Moisture Lotion", "Daily Cleanser", "Glow Kit"),
        "intent_tags": {"beauty", "style", "lifestyle", "skincare", "selfcare"},
    },
    "essentials_daily": {
        "label": "Essentials > Daily Use",
        "family": "essentials",
        "tokens": {
            "essential",
            "essentials",
            "daily",
            "grocery",
            "food",
            "detergent",
            "toothpaste",
            "soap",
            "wipes",
            "diapers",
            "household",
            "consumable",
        },
        "phrases": ("daily use", "household care", "grocery essentials", "tooth paste"),
        "brands": ("Tide", "Surf Excel", "Colgate", "Pampers", "Dove", "Dettol"),
        "models": ("Daily Detergent Pack", "Care Toothpaste", "Household Soap", "Baby Wipes", "Essentials Refill"),
        "intent_tags": {"daily", "budget", "family", "utility", "grocery"},
    },
    "baby_parenting": {
        "label": "Baby > Parenting",
        "family": "baby",
        "tokens": {
            "baby",
            "parenting",
            "stroller",
            "feeding",
            "nursing",
            "infant",
            "kids",
            "child",
        },
        "phrases": ("baby care", "feeding bottle", "new parent", "kids utility"),
        "brands": ("Philips Avent", "Chicco", "Pampers", "Mee Mee", "Himalaya Baby"),
        "models": ("Baby Care Kit", "Feeding Bottle Set", "Stroller Lite", "Infant Essentials", "Care Wipes"),
        "intent_tags": {"baby", "parenting", "family", "care", "utility"},
    },
    "sports_fitness": {
        "label": "Sports > Fitness",
        "family": "sports",
        "tokens": {
            "sports",
            "fitness",
            "gym",
            "yoga",
            "bottle",
            "shaker",
            "mat",
            "band",
            "training",
            "hydrate",
        },
        "phrases": ("gym bottle", "fitness accessory", "yoga mat", "workout gear"),
        "brands": ("Nike", "Adidas", "Puma", "Boldfit", "Decathlon"),
        "models": ("Training Bottle", "Yoga Mat", "Shaker Pro", "Resistance Band", "Gym Duffel"),
        "intent_tags": {"fitness", "wellness", "sports", "health", "routine"},
    },
    "office_setup": {
        "label": "Office > Setup",
        "family": "office",
        "tokens": {
            "office",
            "stationery",
            "desk",
            "notebook",
            "pen",
            "printer",
            "postage",
            "shipping",
            "labels",
        },
        "phrases": ("office setup", "desk accessory", "shipping supplies", "postage labels"),
        "brands": ("Logitech", "HP", "Canon", "Staples", "Brother"),
        "models": ("Desk Setup Kit", "Wireless Combo", "Printer Pack", "Shipping Label Set", "Workday Essentials"),
        "intent_tags": {"office", "work", "productivity", "desksetup", "smallbusiness"},
    },
    "general": {
        "label": "General > Marketplace",
        "family": "general",
        "tokens": {"general", "marketplace", "product"},
        "phrases": (),
        "brands": ("Velaro", "Aurex", "Nexis", "Solvyn"),
        "models": ("Core Product", "Everyday Pick", "Mainline Offer", "Smart Choice"),
        "intent_tags": {"general", "shopping", "product"},
    },
}

KNOWN_BRANDS = {
    "apple": "Apple",
    "macbook": "Apple",
    "iphone": "Apple",
    "ipad": "Apple",
    "samsung": "Samsung",
    "galaxy": "Samsung",
    "dell": "Dell",
    "hp": "HP",
    "lenovo": "Lenovo",
    "asus": "Asus",
    "acer": "Acer",
    "sony": "Sony",
    "bose": "Bose",
    "jbl": "JBL",
    "nike": "Nike",
    "adidas": "Adidas",
    "puma": "Puma",
    "zara": "Zara",
    "h&m": "H&M",
    "uniqlo": "Uniqlo",
    "loreal": "L'Oreal",
    "maybelline": "Maybelline",
    "nivea": "Nivea",
    "dove": "Dove",
    "philips": "Philips",
    "prestige": "Prestige",
    "logitech": "Logitech",
    "anker": "Anker",
    "belkin": "Belkin",
    "samsonite": "Samsonite",
    "wildcraft": "Wildcraft",
}

TOKEN_EXPANSIONS: dict[str, set[str]] = {
    "macbook": {"tech", "gadgets", "laptop", "productivity", "creator", "premium", "apple", "computer"},
    "laptop": {"tech", "gadgets", "computer", "productivity", "creator"},
    "notebook": {"tech", "gadgets", "computer", "productivity"},
    "pc": {"tech", "computer", "productivity"},
    "pcs": {"tech", "computer", "productivity"},
    "iphone": {"tech", "gadgets", "mobile", "camera", "apple", "premium"},
    "galaxy": {"tech", "gadgets", "mobile", "samsung"},
    "phone": {"tech", "gadgets", "mobile", "camera"},
    "smartphone": {"tech", "gadgets", "mobile", "camera"},
    "headphone": {"tech", "audio", "gadgets", "music"},
    "earbuds": {"tech", "audio", "gadgets", "music"},
    "watch": {"tech", "wearable", "fitness", "health"},
    "keyboard": {"tech", "accessories", "productivity", "desksetup"},
    "mouse": {"tech", "accessories", "productivity", "desksetup"},
    "charger": {"tech", "accessories", "utility"},
    "bag": {"fashion", "travel", "utility", "accessories"},
    "backpack": {"fashion", "travel", "utility", "student"},
    "kitchen": {"home", "family", "cooking", "utility"},
    "cooker": {"home", "kitchen", "cooking", "utility"},
    "beauty": {"beauty", "style", "lifestyle", "selfcare"},
    "serum": {"beauty", "skincare", "selfcare"},
    "shampoo": {"beauty", "personalcare", "selfcare"},
    "bottle": {"fitness", "wellness", "health", "routine"},
    "fitness": {"sports", "wellness", "health", "routine"},
    "baby": {"family", "parenting", "care", "utility"},
    "postage": {"office", "smallbusiness", "work"},
}


def infer_brand_from_product_name(product_name: str | None) -> str:
    tokens = _tokenize(product_name or "")
    for token in tokens:
        if token in KNOWN_BRANDS:
            return KNOWN_BRANDS[token]
    return ""


def infer_semantic_category(*, product_name: str | None = None, raw_category: str | None = None) -> str:
    raw_text = f"{product_name or ''} {raw_category or ''}".lower()
    tokens = _tokenize(raw_text)
    best_key = "general"
    best_score = 0.0

    for key, spec in CATEGORY_SPECS.items():
        if key == "general":
            continue
        spec_tokens = set(spec["tokens"])  # type: ignore[arg-type]
        phrases = tuple(spec["phrases"])  # type: ignore[arg-type]
        token_hits = len(tokens.intersection(spec_tokens))
        phrase_hits = sum(1 for phrase in phrases if phrase and phrase in raw_text)
        score = (token_hits * 1.0) + (phrase_hits * 2.4)
        if spec["family"] == "electronics" and normalize_product_category(product_name=product_name, raw_category=raw_category) == "electronics":
            score += 0.8
        if spec["family"] == "home" and normalize_product_category(product_name=product_name, raw_category=raw_category) == "home_living":
            score += 0.6
        if spec["family"] == "beauty" and normalize_product_category(product_name=product_name, raw_category=raw_category) == "beauty_personal_care":
            score += 0.6
        if spec["family"] == "fashion" and normalize_product_category(product_name=product_name, raw_category=raw_category) == "fashion_accessories":
            score += 0.55
        if spec["family"] == "essentials" and normalize_product_category(product_name=product_name, raw_category=raw_category) == "essentials":
            score += 0.55
        if score > best_score:
            best_key = key
            best_score = score

    if best_score >= 1.0:
        return best_key

    fallback = normalize_product_category(product_name=product_name, raw_category=raw_category)
    fallback_map = {
        "electronics": "electronics_computing",
        "home_living": "home_living",
        "beauty_personal_care": "beauty_personal_care",
        "fashion_accessories": "fashion_accessories",
        "essentials": "essentials_daily",
    }
    return fallback_map.get(fallback, "general")


def semantic_category_label(category_key: str) -> str:
    spec = CATEGORY_SPECS.get(category_key, CATEGORY_SPECS["general"])
    return str(spec["label"])


def semantic_category_family(category_key: str) -> str:
    spec = CATEGORY_SPECS.get(category_key, CATEGORY_SPECS["general"])
    return str(spec["family"])


def semantic_similarity(target_key: str, candidate_key: str) -> float:
    if target_key == candidate_key:
        return 1.0

    target_family = semantic_category_family(target_key)
    candidate_family = semantic_category_family(candidate_key)
    if target_family == candidate_family:
        return 0.76
    return 0.08 if "general" in {target_family, candidate_family} else 0.0


def expand_product_intent_tags(
    *,
    product_name: str,
    raw_category: str | None = None,
    semantic_category: str | None = None,
) -> set[str]:
    category_key = semantic_category or infer_semantic_category(product_name=product_name, raw_category=raw_category)
    tokens = _tokenize(f"{product_name} {raw_category or ''}")
    expanded = set(tokens)
    spec = CATEGORY_SPECS.get(category_key, CATEGORY_SPECS["general"])
    expanded.update(set(spec["tokens"]))  # type: ignore[arg-type]
    expanded.update(set(spec["intent_tags"]))  # type: ignore[arg-type]
    for token in list(tokens):
        expanded.update(TOKEN_EXPANSIONS.get(token, set()))

    known_brand = infer_brand_from_product_name(product_name)
    if known_brand:
        expanded.add(known_brand.lower())
    if category_key.startswith("electronics"):
        expanded.update({"tech", "gadgets", "comparison", "review"})
    return expanded


def semantic_profile_overlap(profile_tags: Iterable[str], semantic_category: str) -> float:
    normalized_tags = {str(tag).lower() for tag in profile_tags}
    spec = CATEGORY_SPECS.get(semantic_category, CATEGORY_SPECS["general"])
    category_tags = set(spec["tokens"]).union(set(spec["intent_tags"]))  # type: ignore[arg-type]
    overlap = len(normalized_tags.intersection(category_tags))
    return _clip(overlap / max(len(category_tags) * 0.32, 1.0), 0.0, 1.0)


def build_market_identity(
    *,
    semantic_category: str,
    variant_tier: str,
    seed: str,
    exclude_brands: Iterable[str] | None = None,
) -> tuple[str, str]:
    spec = CATEGORY_SPECS.get(semantic_category, CATEGORY_SPECS["general"])
    excluded = {str(value).strip().lower() for value in (exclude_brands or []) if str(value).strip()}
    model_pool = [str(model) for model in spec["models"]]  # type: ignore[index]
    full_brand_pool = [str(brand) for brand in spec["brands"]]  # type: ignore[index]
    paired_mode = len(full_brand_pool) == len(model_pool)
    allowed_indices = [
        index
        for index, brand in enumerate(full_brand_pool)
        if brand.strip().lower() not in excluded
    ]
    if not allowed_indices:
        allowed_indices = list(range(len(full_brand_pool)))

    seed_value = _stable_seed(f"{semantic_category}:{variant_tier}:{seed}")
    if paired_mode and allowed_indices:
        chosen_index = allowed_indices[seed_value % len(allowed_indices)]
        brand = full_brand_pool[chosen_index]
        model = model_pool[chosen_index]
    else:
        brand_pool = [full_brand_pool[index] for index in allowed_indices]
        brand = brand_pool[seed_value % len(brand_pool)]
        model = model_pool[(seed_value // max(len(brand_pool), 1)) % len(model_pool)]
    label = VARIANT_LABELS.get(variant_tier, str(variant_tier).title())
    product_name = f"{brand} {model} {label}".strip()
    return brand, product_name
