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


def _phrase_present(raw_text: str, phrase: str) -> bool:
    pattern = rf"(^|[^a-z0-9]){re.escape(str(phrase).lower())}([^a-z0-9]|$)"
    return bool(re.search(pattern, raw_text))


CATEGORY_SPECS: dict[str, dict[str, object]] = {
    "electronics_computing": {
        "label": "Electronics > Computing",
        "family": "electronics",
        "tokens": {
            "electronics",
            "computing",
            "computer",
            "computers",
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
            "usb",
            "pd",
            "charging",
            "charger",
            "cable",
            "protector",
            "film",
            "glass",
            "screen",
            "mousepad",
            "mousepads",
            "pad",
            "acessorios",
        },
        "phrases": ("usb c", "wireless mouse", "laptop accessory", "keyboard mouse", "mouse pad", "screen protector", "tempered glass", "usb type c", "type c cable"),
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
            "rucksack",
            "daypack",
            "tasche",
        },
        "phrases": ("travel bag", "fashion accessories", "back pack", "sneaker drop", "laptop backpack"),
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
        "label": "Baby > Kids",
        "family": "baby",
        "tokens": {
            "baby",
            "parenting",
            "newborn",
            "infant",
            "toddler",
            "stroller",
            "feeding",
            "bottle",
            "nursing",
            "diaper",
            "wipes",
            "nursery",
            "pacifier",
            "crib",
            "babycare",
        },
        "phrases": ("baby care", "feeding bottle", "new parent", "baby lotion", "diaper kit", "baby stroller"),
        "brands": ("Philips Avent", "Chicco", "Pampers", "Mee Mee", "Himalaya Baby", "Huggies", "Johnson's Baby"),
        "models": ("Baby Care Kit", "Feeding Bottle Set", "Stroller Lite", "Infant Essentials", "Care Wipes", "Diaper Pack"),
        "intent_tags": {"baby", "parenting", "family", "care", "utility"},
    },
    "sports_fitness": {
        "label": "Sports > Outdoor",
        "family": "sports",
        "tokens": {
            "sports",
            "outdoor",
            "gym",
            "yoga",
            "football",
            "soccer",
            "basketball",
            "cricket",
            "badminton",
            "tennis",
            "volleyball",
            "ball",
            "bat",
            "racket",
            "racquet",
            "helmet",
            "cleats",
            "training",
            "fitness",
            "mat",
            "band",
            "dumbbell",
            "camping",
            "hiking",
        },
        "phrases": ("gym bottle", "fitness accessory", "yoga mat", "workout gear", "football ball", "cricket bat", "badminton racket", "basket ball"),
        "brands": ("Nike", "Adidas", "Puma", "Boldfit", "Decathlon", "Yonex", "Wilson", "Nivia", "Cosco", "Spalding"),
        "models": ("Training Bottle", "Yoga Mat", "Shaker Pro", "Resistance Band", "Football Pro", "Cricket Bat", "Badminton Racket", "Gym Duffel"),
        "intent_tags": {"fitness", "wellness", "sports", "health", "routine", "training", "outdoor"},
    },
    "office_setup": {
        "label": "Office > School",
        "family": "office",
        "tokens": {
            "office",
            "stationery",
            "desk",
            "notebook",
            "pen",
            "pencil",
            "marker",
            "folder",
            "binder",
            "printer",
            "study",
            "school",
            "student",
            "postage",
            "shipping",
            "labels",
            "shredder",
            "paper",
            "mail",
            "calculator",
        },
        "phrases": ("office setup", "desk accessory", "shipping supplies", "postage labels", "study lamp", "desk organizer", "school supplies", "paper shredder", "office shredder", "mouse pad"),
        "brands": ("Logitech", "HP", "Canon", "Staples", "Brother", "Pilot", "Parker", "Classmate"),
        "models": ("Desk Setup Kit", "Wireless Combo", "Printer Pack", "Shipping Label Set", "Workday Essentials", "Notebook Set", "Pen Pack"),
        "intent_tags": {"office", "work", "productivity", "desksetup", "smallbusiness", "student", "study"},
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

SEMANTIC_CATEGORY_ALIASES = {
    "baby_parenting": "baby_kids",
    "sports_fitness": "sports_outdoor",
    "office_setup": "office_school",
}

SEMANTIC_CATEGORY_RESOLUTION = {
    "baby_parenting": "baby_parenting",
    "baby_kids": "baby_parenting",
    "sports_fitness": "sports_fitness",
    "sports_outdoor": "sports_fitness",
    "office_setup": "office_setup",
    "office_school": "office_setup",
}

PRODUCT_TYPE_SPECS: dict[str, dict[str, object]] = {
    "electronics_laptop": {
        "label": "Laptop / Computing",
        "family": "electronics",
        "semantic_categories": {"electronics_computing"},
        "tokens": {"laptop", "macbook", "notebook", "ultrabook", "thinkpad", "zenbook", "chromebook", "xps", "vivobook"},
        "phrases": ("macbook air", "macbook pro", "gaming laptop", "business laptop", "ultra book"),
    },
    "electronics_desktop_monitor": {
        "label": "Desktop / Monitor",
        "family": "electronics",
        "semantic_categories": {"electronics_computing"},
        "tokens": {"desktop", "monitor", "display", "workstation", "allinone", "pc", "cpu", "screen"},
        "phrases": ("desktop pc", "gaming monitor", "computer monitor"),
    },
    "electronics_mobile": {
        "label": "Mobile Phone",
        "family": "electronics",
        "semantic_categories": {"electronics_mobile"},
        "tokens": {"phone", "smartphone", "iphone", "galaxy", "pixel", "oneplus", "redmi", "mobile"},
        "phrases": ("mobile phone", "smart phone", "camera phone"),
    },
    "electronics_audio": {
        "label": "Audio Device",
        "family": "electronics",
        "semantic_categories": {"electronics_audio"},
        "tokens": {"earbud", "earbuds", "headphone", "headphones", "speaker", "soundbar", "microphone", "mic", "airpods"},
        "phrases": ("wireless earbuds", "noise cancelling", "bluetooth speaker"),
    },
    "electronics_wearable": {
        "label": "Wearable",
        "family": "electronics",
        "semantic_categories": {"electronics_wearables"},
        "tokens": {"smartwatch", "watch", "wearable", "tracker", "fitbit", "band"},
        "phrases": ("smart watch", "fitness band", "fitness watch"),
    },
    "electronics_accessory": {
        "label": "Tech Accessory",
        "family": "electronics",
        "semantic_categories": {"electronics_accessories", "electronics_computing"},
        "tokens": {"keyboard", "mouse", "charger", "adapter", "cable", "hub", "dock", "case", "webcam", "stand", "usb", "pd", "charging", "powerline", "protector", "film", "glass", "screen", "mousepad", "mousepads", "pad"},
        "phrases": ("usb c hub", "wireless mouse", "laptop stand", "power adapter", "mouse pad", "screen protector", "tempered glass", "type c cable", "usb type c"),
    },
    "home_kitchen_appliance": {
        "label": "Kitchen Appliance",
        "family": "home",
        "semantic_categories": {"home_kitchen"},
        "tokens": {"airfryer", "mixer", "grinder", "blender", "cooktop", "appliance", "microwave", "toaster"},
        "phrases": ("air fryer", "mixer grinder", "kitchen appliance"),
    },
    "home_cookware": {
        "label": "Cookware",
        "family": "home",
        "semantic_categories": {"home_kitchen"},
        "tokens": {"cookware", "cooker", "pot", "pan", "kadai", "utensil", "pressure", "lunchbox"},
        "phrases": ("pressure cooker", "cookware set", "frying pan"),
    },
    "home_bedding": {
        "label": "Bedding / Soft Goods",
        "family": "home",
        "semantic_categories": {"home_bedding"},
        "tokens": {"bedsheet", "sheet", "blanket", "comforter", "towel", "linen", "pillow", "bedding"},
        "phrases": ("bed sheet", "comforter set", "bath towel"),
    },
    "home_storage_organization": {
        "label": "Storage / Organization",
        "family": "home",
        "semantic_categories": {"home_living"},
        "tokens": {"storage", "organizer", "rack", "shelf", "drawer", "container", "basket"},
        "phrases": ("storage box", "home organizer", "drawer organizer"),
    },
    "home_decor_lighting": {
        "label": "Decor / Lighting",
        "family": "home",
        "semantic_categories": {"home_living"},
        "tokens": {"decor", "lamp", "light", "vase", "frame", "candle", "accent", "wall"},
        "phrases": ("floor lamp", "home decor", "wall decor"),
    },
    "beauty_skincare": {
        "label": "Skincare",
        "family": "beauty",
        "semantic_categories": {"beauty_personal_care"},
        "tokens": {"serum", "cleanser", "moisturizer", "cream", "lotion", "facewash", "skincare"},
        "phrases": ("skin care", "face serum", "daily cleanser"),
    },
    "beauty_haircare": {
        "label": "Haircare",
        "family": "beauty",
        "semantic_categories": {"beauty_personal_care"},
        "tokens": {"shampoo", "conditioner", "hair", "haircare", "oil", "mask"},
        "phrases": ("hair care", "repair shampoo", "hair oil"),
    },
    "beauty_grooming": {
        "label": "Grooming",
        "family": "beauty",
        "semantic_categories": {"beauty_personal_care"},
        "tokens": {"razor", "trimmer", "grooming", "beard", "shave", "soap"},
        "phrases": ("beard trimmer", "personal grooming"),
    },
    "beauty_makeup": {
        "label": "Makeup",
        "family": "beauty",
        "semantic_categories": {"beauty_personal_care"},
        "tokens": {"lipstick", "makeup", "foundation", "concealer", "mascara", "palette"},
        "phrases": ("make up", "beauty kit"),
    },
    "beauty_fragrance": {
        "label": "Fragrance",
        "family": "beauty",
        "semantic_categories": {"beauty_personal_care"},
        "tokens": {"perfume", "fragrance", "deo", "deodorant", "cologne"},
        "phrases": ("body mist", "eau de", "perfume spray"),
    },
    "essentials_cleaning": {
        "label": "Cleaning",
        "family": "essentials",
        "semantic_categories": {"essentials_daily"},
        "tokens": {"detergent", "cleaner", "cleaning", "dishwash", "surface", "laundry", "bleach"},
        "phrases": ("laundry detergent", "surface cleaner"),
    },
    "essentials_hygiene": {
        "label": "Hygiene",
        "family": "essentials",
        "semantic_categories": {"essentials_daily"},
        "tokens": {"toothpaste", "soap", "hygiene", "sanitary", "deodorant", "wipes", "toothbrush"},
        "phrases": ("daily hygiene", "personal hygiene"),
    },
    "essentials_household_utility": {
        "label": "Household Utility",
        "family": "essentials",
        "semantic_categories": {"essentials_daily"},
        "tokens": {"utility", "refill", "household", "trash", "foil", "tissue"},
        "phrases": ("household utility", "daily use"),
    },
    "essentials_consumable": {
        "label": "Daily Consumable",
        "family": "essentials",
        "semantic_categories": {"essentials_daily"},
        "tokens": {"grocery", "snack", "tea", "coffee", "food", "consumable"},
        "phrases": ("daily essentials", "grocery pack"),
    },
    "fashion_bag": {
        "label": "Bag / Travel Accessory",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"bag", "backpack", "duffel", "trolley", "luggage", "travel", "sling", "rucksack", "daypack", "tasche"},
        "phrases": ("travel bag", "laptop backpack", "cabin trolley", "anti theft bag"),
    },
    "fashion_wallet": {
        "label": "Wallet",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"wallet", "cardholder", "purse"},
        "phrases": ("leather wallet", "card holder"),
    },
    "fashion_sunglasses": {
        "label": "Sunglasses",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"sunglasses", "eyewear", "shades"},
        "phrases": ("sun glasses",),
    },
    "fashion_watch": {
        "label": "Fashion Watch",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"watch", "wristwatch", "chronograph"},
        "phrases": ("analog watch", "smart watch"),
    },
    "fashion_jewelry": {
        "label": "Jewelry",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"jewelry", "necklace", "ring", "bracelet", "earring", "pendant"},
        "phrases": ("fashion jewelry",),
    },
    "fashion_belt": {
        "label": "Belt",
        "family": "fashion",
        "semantic_categories": {"fashion_accessories"},
        "tokens": {"belt", "strap"},
        "phrases": ("leather belt",),
    },
    "sports_football": {
        "label": "Football / Soccer",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"football", "soccer", "futsal", "cleats", "goalkeeper"},
        "phrases": ("soccer ball", "football ball"),
    },
    "sports_basketball": {
        "label": "Basketball",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"basketball", "hoop"},
        "phrases": ("basket ball",),
    },
    "sports_cricket": {
        "label": "Cricket",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"cricket", "bat", "wicket"},
        "phrases": ("cricket bat", "cricket ball"),
    },
    "sports_racket": {
        "label": "Racket Sports",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"badminton", "tennis", "racket", "racquet", "shuttle"},
        "phrases": ("badminton racket", "tennis racket"),
    },
    "sports_yoga_fitness": {
        "label": "Yoga / Fitness",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"yoga", "mat", "band", "pilates", "stretch"},
        "phrases": ("yoga mat", "resistance band"),
    },
    "sports_gym_utility": {
        "label": "Gym Utility",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"dumbbell", "kettlebell", "shaker", "bottle", "training", "gym", "fitness", "massage", "massager", "recovery", "roller"},
        "phrases": ("gym bottle", "training bottle", "fitness accessory", "sports recovery", "muscle recovery"),
    },
    "sports_outdoor_accessory": {
        "label": "Outdoor Accessory",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"camping", "hiking", "helmet", "outdoor", "glove", "duffel"},
        "phrases": ("outdoor gear", "camping gear"),
    },
    "sports_collectible": {
        "label": "Sports Collectible",
        "family": "sports",
        "semantic_categories": {"sports_fitness"},
        "tokens": {"card", "cards", "sticker", "stickers", "magazine", "collectible", "topps", "attax"},
        "phrases": ("football cards", "trading cards"),
    },
    "office_stationery": {
        "label": "Stationery / Notebook",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"notebook", "folder", "binder", "stationery", "journal", "paper"},
        "phrases": ("notebook set", "school notebook"),
    },
    "office_writing_tools": {
        "label": "Writing Tools",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"pen", "pencil", "marker", "highlighter", "eraser"},
        "phrases": ("pen set", "writing tools"),
    },
    "office_desk_organization": {
        "label": "Desk Organization",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"organizer", "holder", "tray", "stand", "caddy"},
        "phrases": ("desk organizer", "desk accessory"),
    },
    "office_study_lighting": {
        "label": "Study Lighting",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"lamp", "lighting", "study", "light"},
        "phrases": ("study lamp", "desk lamp"),
    },
    "office_backpack": {
        "label": "Backpack / School Bag",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"backpack", "schoolbag", "bag", "rucksack"},
        "phrases": ("school bag", "student backpack"),
    },
    "office_printing": {
        "label": "Printing",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"printer", "printing", "label", "ink", "toner", "shredder", "paper", "mail"},
        "phrases": ("shipping label", "printer ink", "paper shredder", "office shredder"),
    },
    "office_school_utility": {
        "label": "School / Office Utility",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"school", "student", "office", "study", "utility"},
        "phrases": ("school supplies", "office supplies"),
    },
    "office_ergonomics": {
        "label": "Office Ergonomics",
        "family": "office",
        "semantic_categories": {"office_setup"},
        "tokens": {"cushion", "pillow", "footrest", "foot", "tailbone", "sciatica", "ergonomic", "support"},
        "phrases": ("seat cushion", "foot rest", "office chair cushion"),
    },
    "baby_skincare": {
        "label": "Baby Skincare",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"lotion", "cream", "powder", "wash", "shampoo", "babycare"},
        "phrases": ("baby lotion", "baby wash"),
    },
    "baby_feeding": {
        "label": "Baby Feeding",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"feeding", "bottle", "sipper", "nursing", "spoon", "feeder"},
        "phrases": ("feeding bottle", "baby bottle", "food feeder"),
    },
    "baby_diapering": {
        "label": "Baby Diapering",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"diaper", "wipes", "changing", "nappy"},
        "phrases": ("diaper pack", "baby wipes"),
    },
    "baby_stroller_travel": {
        "label": "Baby Travel Gear",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"stroller", "travel", "carrier", "bag", "pram"},
        "phrases": ("stroller bag", "baby stroller"),
    },
    "baby_nursery_soft_goods": {
        "label": "Nursery Soft Goods",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"blanket", "crib", "nursery", "swaddle", "sheet", "pillow", "bassinet", "mattress"},
        "phrases": ("baby blanket", "crib sheet", "bassinet mattress"),
    },
    "baby_utility_kit": {
        "label": "Baby Utility Kit",
        "family": "baby",
        "semantic_categories": {"baby_parenting"},
        "tokens": {"kit", "essentials", "care", "utility", "combo", "aspirator", "nasal", "protector", "safety", "corner", "thermometer", "rocker", "chair", "seat"},
        "phrases": ("baby care kit", "diaper kit", "nasal aspirator", "corner protector", "baby thermometer", "baby rocker"),
    },
}

DEFAULT_PRODUCT_TYPES = {
    "electronics_computing": "electronics_laptop",
    "electronics_mobile": "electronics_mobile",
    "electronics_audio": "electronics_audio",
    "electronics_wearables": "electronics_wearable",
    "electronics_accessories": "electronics_accessory",
    "home_kitchen": "home_kitchen_appliance",
    "home_living": "home_storage_organization",
    "home_bedding": "home_bedding",
    "beauty_personal_care": "beauty_skincare",
    "fashion_clothing": "fashion_bag",
    "fashion_accessories": "fashion_bag",
    "essentials_daily": "essentials_household_utility",
    "sports_fitness": "sports_outdoor_accessory",
    "office_setup": "office_school_utility",
    "baby_parenting": "baby_utility_kit",
    "general": "general_product",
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
    "yonex": "Yonex",
    "wilson": "Wilson",
    "nivia": "Nivia",
    "spalding": "Spalding",
    "decathlon": "Decathlon",
    "zara": "Zara",
    "h&m": "H&M",
    "uniqlo": "Uniqlo",
    "loreal": "L'Oreal",
    "maybelline": "Maybelline",
    "nivea": "Nivea",
    "dove": "Dove",
    "philips": "Philips",
    "avent": "Philips Avent",
    "chicco": "Chicco",
    "pampers": "Pampers",
    "huggies": "Huggies",
    "johnsons": "Johnson's Baby",
    "pilot": "Pilot",
    "parker": "Parker",
    "classmate": "Classmate",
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
    "football": {"sports", "training", "outdoor", "teamplay"},
    "soccer": {"sports", "training", "outdoor", "teamplay"},
    "basketball": {"sports", "training", "outdoor", "teamplay"},
    "cricket": {"sports", "training", "outdoor"},
    "badminton": {"sports", "training", "outdoor"},
    "racket": {"sports", "training", "outdoor"},
    "racquet": {"sports", "training", "outdoor"},
    "bat": {"sports", "training", "outdoor"},
    "kitchen": {"home", "family", "cooking", "utility"},
    "cooker": {"home", "kitchen", "cooking", "utility"},
    "beauty": {"beauty", "style", "lifestyle", "selfcare"},
    "serum": {"beauty", "skincare", "selfcare"},
    "shampoo": {"beauty", "personalcare", "selfcare"},
    "bottle": {"fitness", "wellness", "health", "routine"},
    "fitness": {"sports", "wellness", "health", "routine"},
    "baby": {"family", "parenting", "care", "utility"},
    "infant": {"family", "parenting", "care", "utility"},
    "toddler": {"family", "parenting", "care", "utility"},
    "diaper": {"family", "parenting", "care", "utility"},
    "postage": {"office", "smallbusiness", "work"},
    "study": {"office", "school", "student", "work"},
    "student": {"office", "school", "study", "budget"},
    "notebook": {"tech", "gadgets", "computer", "productivity", "office", "school"},
    "pen": {"office", "school", "study", "stationery"},
    "pencil": {"office", "school", "study", "stationery"},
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
    normalized_category = normalize_product_category(product_name=product_name, raw_category=raw_category)

    for key, spec in CATEGORY_SPECS.items():
        if key == "general":
            continue
        spec_tokens = set(spec["tokens"])  # type: ignore[arg-type]
        phrases = tuple(spec["phrases"])  # type: ignore[arg-type]
        token_hits = len(tokens.intersection(spec_tokens))
        phrase_hits = sum(1 for phrase in phrases if phrase and _phrase_present(raw_text, phrase))
        score = (token_hits * 1.0) + (phrase_hits * 2.4)
        if spec["family"] == "electronics" and normalized_category == "electronics":
            score += 0.8
        if spec["family"] == "home" and normalized_category == "home_living":
            score += 0.6
        if spec["family"] == "beauty" and normalized_category == "beauty_personal_care":
            score += 0.6
        if spec["family"] == "fashion" and normalized_category == "fashion_accessories":
            score += 0.85
        if spec["family"] == "essentials" and normalized_category == "essentials":
            score += 0.55
        if spec["family"] == "sports" and normalized_category == "sports_outdoor":
            score += 0.82
        if spec["family"] == "office" and normalized_category == "office_school":
            score += 0.76
        if spec["family"] == "baby" and normalized_category == "baby_kids":
            score += 0.84
        if spec["family"] == "fashion" and tokens.intersection(
            {"wallet", "cardholder", "card", "purse", "belt", "sunglasses", "eyewear", "watch", "jewelry"}
        ):
            score += 0.9
        if spec["family"] == "essentials" and tokens.intersection(
            {"wallet", "cardholder", "purse", "belt", "sunglasses", "eyewear", "watch", "jewelry"}
        ):
            score -= 0.65
        if score > best_score:
            best_key = key
            best_score = score

    if best_score >= 1.0:
        return SEMANTIC_CATEGORY_ALIASES.get(best_key, best_key)

    fallback = normalized_category
    fallback_map = {
        "electronics": "electronics_computing",
        "home_living": "home_living",
        "beauty_personal_care": "beauty_personal_care",
        "fashion_accessories": "fashion_accessories",
        "essentials": "essentials_daily",
        "sports_outdoor": "sports_outdoor",
        "office_school": "office_school",
        "baby_kids": "baby_kids",
    }
    fallback_semantic = fallback_map.get(fallback)
    if fallback_semantic:
        resolved_fallback = SEMANTIC_CATEGORY_RESOLUTION.get(fallback_semantic, fallback_semantic)
        fallback_spec = CATEGORY_SPECS.get(resolved_fallback, CATEGORY_SPECS["general"])
        fallback_tokens = set(fallback_spec["tokens"])  # type: ignore[arg-type]
        fallback_phrases = tuple(fallback_spec["phrases"])  # type: ignore[arg-type]
        if tokens.intersection(fallback_tokens) or any(phrase and _phrase_present(raw_text, phrase) for phrase in fallback_phrases):
            return fallback_semantic
    return "general"


def semantic_category_label(category_key: str) -> str:
    category_key = SEMANTIC_CATEGORY_RESOLUTION.get(category_key, category_key)
    spec = CATEGORY_SPECS.get(category_key, CATEGORY_SPECS["general"])
    return str(spec["label"])


def semantic_category_family(category_key: str) -> str:
    category_key = SEMANTIC_CATEGORY_RESOLUTION.get(category_key, category_key)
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


def infer_product_type(
    *,
    product_name: str | None = None,
    raw_category: str | None = None,
    semantic_category: str | None = None,
) -> str:
    resolved_semantic = SEMANTIC_CATEGORY_RESOLUTION.get(
        str(semantic_category or infer_semantic_category(product_name=product_name, raw_category=raw_category)),
        str(semantic_category or infer_semantic_category(product_name=product_name, raw_category=raw_category)),
    )
    family = semantic_category_family(resolved_semantic)
    raw_text = f"{product_name or ''} {raw_category or ''}".lower()
    tokens = _tokenize(raw_text)
    best_key = DEFAULT_PRODUCT_TYPES.get(resolved_semantic, "general_product")
    best_score = 0.0
    scores: dict[str, float] = {}

    for key, spec in PRODUCT_TYPE_SPECS.items():
        if str(spec["family"]) != family:
            continue
        token_hits = len(tokens.intersection(set(spec["tokens"])))  # type: ignore[arg-type]
        phrase_hits = sum(1 for phrase in tuple(spec["phrases"]) if phrase and _phrase_present(raw_text, phrase))  # type: ignore[arg-type]
        semantic_bonus = (
            0.85
            if resolved_semantic in set(spec["semantic_categories"]) and (token_hits > 0 or phrase_hits > 0)
            else 0.0
        )  # type: ignore[arg-type]
        score = token_hits * 1.0 + phrase_hits * 2.3 + semantic_bonus
        scores[key] = score
        if score > best_score:
            best_key = key
            best_score = score

    if family == "electronics":
        accessory_score = scores.get("electronics_accessory", 0.0)
        laptop_score = scores.get("electronics_laptop", 0.0)
        compatibility_tokens = {"macbook", "ipad", "galaxy", "iphone", "pixel", "matebook"}
        accessory_tokens = {"usb", "pd", "charger", "charging", "cable", "powerline", "adapter", "hub", "dock", "protector", "glass", "film", "mouse", "mousepad", "mousepads", "keyboard"}
        if accessory_score >= 2.8 and (
            accessory_score >= laptop_score - 0.35
            or (tokens.intersection(accessory_tokens) and tokens.intersection(compatibility_tokens))
        ):
            return "electronics_accessory"

    return best_key


def product_type_label(product_type: str) -> str:
    spec = PRODUCT_TYPE_SPECS.get(product_type)
    if spec:
        return str(spec["label"])
    return "General Product"


def product_type_similarity(target_type: str, candidate_type: str) -> float:
    if target_type == candidate_type:
        return 1.0
    target_spec = PRODUCT_TYPE_SPECS.get(target_type)
    candidate_spec = PRODUCT_TYPE_SPECS.get(candidate_type)
    if not target_spec or not candidate_spec:
        return 0.0
    if str(target_spec["family"]) != str(candidate_spec["family"]):
        return 0.0
    target_categories = set(target_spec["semantic_categories"])  # type: ignore[arg-type]
    candidate_categories = set(candidate_spec["semantic_categories"])  # type: ignore[arg-type]
    if target_categories.intersection(candidate_categories):
        return 0.42
    return 0.14


def expand_product_intent_tags(
    *,
    product_name: str,
    raw_category: str | None = None,
    semantic_category: str | None = None,
) -> set[str]:
    category_key = semantic_category or infer_semantic_category(product_name=product_name, raw_category=raw_category)
    resolved_category = SEMANTIC_CATEGORY_RESOLUTION.get(category_key, category_key)
    tokens = _tokenize(f"{product_name} {raw_category or ''}")
    expanded = set(tokens)
    spec = CATEGORY_SPECS.get(resolved_category, CATEGORY_SPECS["general"])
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
    resolved_category = SEMANTIC_CATEGORY_RESOLUTION.get(semantic_category, semantic_category)
    spec = CATEGORY_SPECS.get(resolved_category, CATEGORY_SPECS["general"])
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
    resolved_category = SEMANTIC_CATEGORY_RESOLUTION.get(semantic_category, semantic_category)
    spec = CATEGORY_SPECS.get(resolved_category, CATEGORY_SPECS["general"])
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
