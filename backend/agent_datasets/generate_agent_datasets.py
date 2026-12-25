"""
Builds the sample CSVs in this folder: python generate_agent_datasets.py

Places, distances, times and prices agree with each other. Every item has a hidden quality
that shows in its columns, and every user has tastes and a usual line of business, so a
trained model has something real to learn. All company names are invented. Money is in USD.
"""

import math
from pathlib import Path

import numpy as np
import pandas as pd

OUTPUT_DIR = Path(__file__).resolve().parent
SEED = 42
ITEMS = 1200
USERS = 320
RATINGS_PER_USER = 25

# city: code, country, region, latitude, longitude, has a sea port, how often it is used
CITIES = {
    "Delhi": ("DEL", "IN", "North", 28.61, 77.21, False, 5),
    "Mumbai": ("BOM", "IN", "West", 19.08, 72.88, True, 5),
    "Bangalore": ("BLR", "IN", "South", 12.97, 77.59, False, 5),
    "Chennai": ("MAA", "IN", "South", 13.08, 80.27, True, 4),
    "Hyderabad": ("HYD", "IN", "South", 17.39, 78.49, False, 4),
    "Pune": ("PNQ", "IN", "West", 18.52, 73.86, False, 3),
    "Kolkata": ("CCU", "IN", "East", 22.57, 88.36, True, 3),
    "Ahmedabad": ("AMD", "IN", "West", 23.02, 72.57, False, 3),
    "New York": ("JFK", "US", "East", 40.71, -74.01, True, 4),
    "Los Angeles": ("LAX", "US", "West", 34.05, -118.24, True, 4),
    "Chicago": ("ORD", "US", "Central", 41.88, -87.63, False, 3),
    "Dallas": ("DFW", "US", "South", 32.78, -96.80, False, 2),
    "Atlanta": ("ATL", "US", "South", 33.75, -84.39, False, 2),
    "Seattle": ("SEA", "US", "West", 47.61, -122.33, True, 2),
    "Frankfurt": ("FRA", "DE", "Central", 50.11, 8.68, False, 4),
    "Hamburg": ("HAM", "DE", "North", 53.55, 9.99, True, 3),
    "Berlin": ("BER", "DE", "East", 52.52, 13.41, False, 2),
    "Munich": ("MUC", "DE", "South", 48.14, 11.58, False, 2),
    "Cologne": ("CGN", "DE", "West", 50.94, 6.96, False, 2),
    "Shanghai": ("PVG", "CN", "East", 31.23, 121.47, True, 5),
    "Shenzhen": ("SZX", "CN", "South", 22.54, 114.06, True, 4),
    "Beijing": ("PEK", "CN", "North", 39.90, 116.41, False, 3),
    "Chengdu": ("CTU", "CN", "West", 30.57, 104.07, False, 2),
    "Wuhan": ("WUH", "CN", "Central", 30.59, 114.31, False, 2),
    "Singapore": ("SIN", "SG", "Central", 1.35, 103.82, True, 5),
    "Dubai": ("DXB", "AE", "Central", 25.20, 55.27, True, 5),
    "London": ("LHR", "GB", "South", 51.51, -0.13, True, 4),
    "Manchester": ("MAN", "GB", "North", 53.48, -2.24, False, 2),
    "Rotterdam": ("RTM", "NL", "West", 51.92, 4.48, True, 4),
    "Tokyo": ("NRT", "JP", "East", 35.68, 139.69, True, 3),
    "Osaka": ("KIX", "JP", "West", 34.69, 135.50, True, 2),
    "Sao Paulo": ("GRU", "BR", "South", -23.55, -46.63, True, 3),
    "Rio de Janeiro": ("GIG", "BR", "East", -22.91, -43.17, True, 2),
    "Brasilia": ("BSB", "BR", "Central", -15.79, -47.88, False, 1),
    "Mexico City": ("MEX", "MX", "Central", 19.43, -99.13, False, 3),
    "Monterrey": ("MTY", "MX", "North", 25.69, -100.32, False, 2),
    "Guadalajara": ("GDL", "MX", "West", 20.67, -103.35, False, 1),
}
CITY_NAMES = list(CITIES)
CITY_WEIGHTS = np.array([c[6] for c in CITIES.values()], dtype=float)
CITY_WEIGHTS /= CITY_WEIGHTS.sum()
LAND_BORDERS = [{"DE", "NL"}, {"US", "MX"}]

# mode: route length vs straight line, km per day, fixed days, fixed cost, cost per km
MODES = {
    "road": (1.28, 560, 0.6, 90, 0.62),
    "rail": (1.18, 620, 1.6, 140, 0.34),
    "air": (1.00, 7500, 0.8, 260, 1.55),
    "sea": (1.55, 780, 5.0, 700, 0.09),
    "multimodal": (1.40, 690, 4.0, 520, 0.16),
}
# service level: factor on time, factor on cost
SERVICE_LEVELS = {"express": (0.78, 1.35), "standard": (1.0, 1.0), "economy": (1.3, 0.8)}

NAME_STARTS = "Vay Tar Zen Kel Nor Bel Mer Sol Quan Ryn Lum Tes Orb Fal Cor Dav Hel Ist Jar Pel Sar Ulm Wex Yor".split()
NAME_ENDS = "ora vik trio dex mark ion ano elle ista undo aro enza ilo anta ex iva ona urel ado ery".split()


def noise(rng, size, scale=1.0):
    return rng.normal(0.0, scale, size)


def yes_no(rng, probability):
    return np.where(rng.random(len(probability)) < probability, "Y", "N")


def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, dtype=float)))


def percent(quality, rng, typical_miss, spread=0.45):
    """A percentage that rises with quality but never reaches 100. `typical_miss` is the gap at average quality."""
    return np.round(
        100 - np.clip(typical_miss * np.exp(-spread * quality + noise(rng, len(quality), 0.12)), 0.2, 60), 1
    )


def company_names(rng, endings):
    """One unique invented name per entry of `endings`, a list of words that may follow the name."""
    starts = [a + b for a in NAME_STARTS for b in NAME_ENDS]
    used, names = set(), []
    for words in endings:
        while (name := f"{rng.choice(starts)} {rng.choice(words)}") in used:
            pass
        used.add(name)
        names.append(name)
    return names


def ids(prefix, count):
    return [f"{prefix}{i:04d}" for i in range(1, count + 1)]


def place(city):
    _, country, region, *_ = CITIES[city]
    return country, region


def distance_km(a, b):
    (lat1, lon1), (lat2, lon2) = (map(math.radians, CITIES[c][3:5]) for c in (a, b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def modes_between(a, b):
    """Modes that make sense between two cities."""
    (_, country_a, _, _, _, port_a, _), (_, country_b, _, _, _, port_b, _) = CITIES[a], CITIES[b]
    if country_a == country_b or {country_a, country_b} in LAND_BORDERS:
        return ["road", "rail", "air"] if distance_km(a, b) > 300 else ["road", "rail"]
    return ["air", "sea" if port_a and port_b else "multimodal"]


# --- Items ---------------------------------------------------------------------------------


def make_lanes(rng):
    rows = []
    for a in CITY_NAMES:
        for b in CITY_NAMES:
            if a == b:
                continue
            (code_a, country_a, region_a, *_, weight_a), (code_b, country_b, region_b, *_, weight_b) = (
                CITIES[a],
                CITIES[b],
            )
            domestic = country_a == country_b
            if not domestic and weight_a + weight_b < 8:
                continue  # too little trade for a regular lane
            services = ["standard"]
            if weight_a + weight_b >= 6 and domestic:
                services = list(SERVICE_LEVELS)
            elif weight_a + weight_b >= 9:
                services = ["express", "standard"]
            for mode in modes_between(a, b):
                detour, speed, fixed_days, fixed_cost, cost_per_km = MODES[mode]
                km = distance_km(a, b) * detour
                for service in services:
                    slower, dearer = SERVICE_LEVELS[service]
                    customs = not domestic
                    days = (fixed_days + km / speed) * slower * rng.lognormal(0, 0.08) + (
                        rng.uniform(0.4, 1.6) if customs else 0
                    )
                    cost = (fixed_cost + km * cost_per_km) * dearer * rng.lognormal(0, 0.12) * (1.12 if customs else 1)
                    rows.append(
                        {
                            "lane_id": f"{code_a}-{code_b}-{mode.upper()}-{service.upper()}",
                            "origin_region": region_a,
                            "origin_country": country_a,
                            "origin_city": a,
                            "dest_region": region_b,
                            "dest_country": country_b,
                            "dest_city": b,
                            "mode": mode,
                            "service_level": service,
                            "distance_km": round(km),
                            "transit_days_typical": round(days, 1),
                            "avg_cost_per_shipment": round(cost, 2),
                            "typical_volume_teu": round(
                                {"road": 1.2, "rail": 3.5, "air": 0.4, "sea": 14, "multimodal": 6}[mode]
                                * rng.lognormal(0, 0.35),
                                2,
                            ),
                            "customs_required": "Y" if customs else "N",
                        }
                    )
    lanes = pd.DataFrame(rows)
    quality = noise(rng, len(lanes))
    lanes.insert(11, "on_time_pct_typical", percent(quality, rng, 9))
    lanes.insert(0, "item_id", ids("LANEI", len(lanes)))
    return lanes, quality


def make_carriers(rng):
    quality = noise(rng, ITEMS)
    home = rng.choice(CITY_NAMES, ITEMS, p=CITY_WEIGHTS)
    country, region = (np.array(x) for x in zip(*map(place, home)))
    mode = rng.choice(list(MODES), ITEMS, p=[0.33, 0.13, 0.26, 0.16, 0.12])
    service = rng.choice(list(SERVICE_LEVELS), ITEMS, p=[0.3, 0.5, 0.2])
    area, cities = [], []
    for city, where, how in zip(home, country, mode):
        near = [c for c in CITY_NAMES if CITIES[c][1] == where or {CITIES[c][1], where} in LAND_BORDERS]
        abroad = how in ("sea", "multimodal") or len(near) < 3 or (how == "air" and rng.random() < 0.45)
        reach = [c for c in CITY_NAMES if how != "sea" or CITIES[c][5] or c == city] if abroad else near
        weights = np.array([CITIES[c][6] * (3 if c in near else 1) for c in reach if c != city], dtype=float)
        others = [c for c in reach if c != city]
        count = min(len(others), int(rng.integers(4, 10)))
        served = rng.choice(others, count, replace=False, p=weights / weights.sum())
        area.append("international" if any(CITIES[c][1] != where for c in served) else "domestic")
        cities.append("|".join([city, *served]))
    base_days = np.array([{"road": 3.2, "rail": 4.6, "air": 1.9, "sea": 19, "multimodal": 12}[m] for m in mode])
    base_cost = np.array([{"road": 0.42, "rail": 0.24, "air": 3.9, "sea": 0.11, "multimodal": 0.3}[m] for m in mode])
    slower, dearer = (np.array(x) for x in zip(*(SERVICE_LEVELS[s] for s in service)))
    average = base_days * slower * rng.lognormal(0, 0.18, ITEMS)
    cost = base_cost * dearer * np.exp(0.1 * quality) * rng.lognormal(0, 0.22, ITEMS)
    kind = {
        "road": ["FTL", "LTL", "parcel"],
        "rail": ["FCL", "LCL"],
        "air": ["ULD", "parcel"],
        "sea": ["FCL", "LCL"],
        "multimodal": ["FCL", "LCL"],
    }
    unit = {"road": "kg", "rail": "teu", "air": "kg", "sea": "teu", "multimodal": "teu"}
    words = {
        "road": ["Roadways", "Trucking", "Road Freight", "Haulage"],
        "rail": ["Rail Freight", "Railways Cargo", "Rail Logistics"],
        "air": ["Air Cargo", "Airfreight", "Air Express", "Aviation Cargo"],
        "sea": ["Shipping", "Ocean Lines", "Maritime", "Container Line"],
        "multimodal": ["Logistics", "Freight Forwarding", "Supply Lines"],
    }
    held = [
        ["ISO 9001", "TAPA", "C-TPAT", "GDP"][: int(k)]
        for k in np.clip(np.round(1.4 + quality * 0.8 + noise(rng, ITEMS, 0.8)), 0, 4)
    ]
    carriers = pd.DataFrame(
        {
            "item_id": ids("CARRI", ITEMS),
            "carrier_name": company_names(rng, [words[m] for m in mode]),
            "mode": mode,
            "country": country,
            "region": region,
            "service_area": area,
            "cities_served": cities,
            "service_level": service,
            "capacity_type": [rng.choice(kind[m]) for m in mode],
            "capacity_unit": [unit[m] for m in mode],
            "avg_transit_days": np.round(average, 1),
            "min_transit_days": np.round(average * rng.uniform(0.6, 0.85, ITEMS), 1),
            "max_transit_days": np.round(average * rng.uniform(1.25, 1.9, ITEMS), 1),
            "cost_per_kg": np.round(cost, 3),
            "cost_per_shipment_base": np.round(cost * rng.uniform(260, 420, ITEMS), 2),
            "on_time_pct_typical": percent(quality, rng, 10),
            "reliability_score": percent(quality, rng, 20),
            "tracking_available": yes_no(rng, sigmoid(0.9 + 0.9 * quality)),
            "temperature_controlled": yes_no(rng, np.full(ITEMS, 0.35)),
            "hazardous_capable": yes_no(rng, np.full(ITEMS, 0.28)),
            "carrier_type": rng.choice(["asset", "non-asset"], ITEMS, p=[0.6, 0.4]),
            "certifications": ["|".join(h) for h in held],
        }
    )
    return carriers, quality


def make_warehouses(rng):
    quality = noise(rng, ITEMS)
    city = rng.choice(CITY_NAMES, ITEMS, p=CITY_WEIGHTS)
    country, region = zip(*map(place, city))
    automation = np.where(
        quality + noise(rng, ITEMS, 0.8) > 0.9,
        "full-auto",
        np.where(quality + noise(rng, ITEMS, 0.8) > -0.4, "semi-auto", "manual"),
    )
    zone = rng.choice(["ambient", "chilled", "frozen"], ITEMS, p=[0.55, 0.28, 0.17])
    sqft = np.clip(rng.lognormal(math.log(110_000), 0.7, ITEMS), 8_000, 1_400_000)
    handling = np.array([{"full-auto": 0.6, "semi-auto": 1.0, "manual": 1.5}[a] for a in automation]) * np.exp(
        -0.2 * quality
    )
    cooling = np.array([{"ambient": 1.0, "chilled": 1.5, "frozen": 1.9}[z] for z in zone])
    labour = np.array([{"IN": 0.55, "CN": 0.7, "MX": 0.65, "BR": 0.7}.get(c, 1.25) for c in country])
    skills = ["pick/pack", "cross-dock", "returns", "kitting", "labelling", "bonded storage"]
    numbers, codes = {}, []
    for c in city:
        numbers[c] = numbers.get(c, 0) + 1
        codes.append(f"WH-{CITIES[c][0]}-{numbers[c]:03d}")
    warehouses = pd.DataFrame(
        {
            "item_id": ids("WARI", ITEMS),
            "warehouse_id": codes,
            "location": [
                f"{rng.integers(1, 240)} {rng.choice(['Industrial Road', 'Harbour Way', 'Market Boulevard', 'Airport Road', 'Ring Road'])}"
                for _ in range(ITEMS)
            ],
            "city": city,
            "country": country,
            "region": region,
            "capacity_sqft": np.round(sqft, -2),
            "capacity_pallets": np.round(sqft / rng.uniform(9, 14, ITEMS)).astype(int),
            "capacity_volume_cbm": np.round(sqft * rng.uniform(0.3, 0.45, ITEMS)),
            "capabilities": [
                "|".join(rng.choice(skills, int(rng.integers(1, 5)), replace=False)) for _ in range(ITEMS)
            ],
            "temperature_zone": zone,
            "hazmat_capable": yes_no(rng, np.full(ITEMS, 0.2)),
            "automation_level": automation,
            "lead_time_days_receipt": np.round(1.6 * handling * rng.lognormal(0, 0.2, ITEMS), 1),
            "lead_time_days_ship": np.round(1.3 * handling * rng.lognormal(0, 0.2, ITEMS), 1),
            "last_mile_radius_km": np.round(np.clip(45 + 12 * quality + noise(rng, ITEMS, 14), 8, 120)),
            "storage_cost_per_pallet": np.round(14 * cooling * labour * rng.lognormal(0, 0.2, ITEMS), 2),
        }
    )
    return warehouses, quality


def make_suppliers(rng):
    quality = noise(rng, ITEMS)
    city = rng.choice(CITY_NAMES, ITEMS, p=CITY_WEIGHTS)
    country, region = zip(*map(place, city))
    words = {
        "electronics": ["Electronics", "Circuits"],
        "metals": ["Metals", "Steelworks"],
        "chemicals": ["Chemicals", "Chem"],
        "packaging": ["Packaging", "Cartons"],
        "plastics": ["Plastics", "Polymers"],
        "fasteners": ["Fasteners", "Fixings"],
        "components": ["Components", "Precision Parts"],
    }
    category = rng.choice(list(words), ITEMS)
    reliability = percent(quality, rng, 18)
    order_qty = np.clip(rng.lognormal(4.2, 0.8, ITEMS), 5, 5000).astype(int)
    suppliers = pd.DataFrame(
        {
            "item_id": ids("SUP", ITEMS),
            "supplier_name": company_names(rng, [words[c] for c in category]),
            "category": category,
            "city": city,
            "country": country,
            "region": region,
            "lead_time_days": np.round(np.clip(17 * np.exp(-0.18 * quality) * rng.lognormal(0, 0.35, ITEMS), 2, 75), 1),
            "min_order_value": np.round(order_qty * rng.lognormal(2.6, 0.5, ITEMS)).astype(int),
            "min_order_qty": order_qty,
            "payment_terms": rng.choice(["Net 15", "Net 30", "Net 45", "Net 60"], ITEMS),
            "quality_score": percent(quality, rng, 16),
            "reliability_score": reliability,
            "risk_rating": np.where(reliability >= 86, "low", np.where(reliability >= 76, "medium", "high")),
        }
    )
    return suppliers, quality


MATERIALS = {  # type: forms, categories, unit, shelf life in days, typical price
    "steel": (["SHEET", "ROD", "COIL"], ["raw"], "kg", 1500, 2.4),
    "aluminum": (["SHEET", "EXTRUSION", "FOIL"], ["raw"], "kg", 1400, 4.6),
    "plastic": (["PELLETS", "FILM", "SHEET"], ["raw", "pack"], "kg", 900, 1.9),
    "glass": (["PANEL", "FIBRE"], ["raw", "component"], "pcs", 1800, 14),
    "textile": (["COTTON", "NYLON", "WEBBING"], ["raw", "consumable"], "meter", 700, 5.5),
    "electronics": (["CONNECTOR", "SENSOR", "PCB"], ["component", "sub-assembly"], "pcs", 540, 21),
    "chem_pack": (["ADHESIVE", "SOLVENT", "COATING"], ["consumable"], "liter", 300, 12),
}
GRADES = {
    "Premium": (1.2, 1.35),
    "Grade A": (0.5, 1.12),
    "Grade B": (-0.3, 0.95),
    "Grade C": (-1.1, 0.75),
}  # quality, price


def make_materials(rng, suppliers):
    kind = rng.choice(list(MATERIALS), ITEMS)
    grade = rng.choice(list(GRADES), ITEMS, p=[0.2, 0.35, 0.3, 0.15])
    quality = np.array([GRADES[g][0] for g in grade]) * 0.7 + noise(rng, ITEMS, 0.7)
    form = [rng.choice(MATERIALS[k][0]) for k in kind]
    number = ids("", ITEMS)
    supplier = rng.integers(0, len(suppliers), ITEMS)
    materials = pd.DataFrame(
        {
            "item_id": ids("MATI", ITEMS),
            "material_id": [f"{k.split('_')[0].upper()}-{f}-{n}" for k, f, n in zip(kind, form, number)],
            "material_type": kind,
            "form": [f.lower() for f in form],
            "spec_grade": grade,
            "category": [rng.choice(MATERIALS[k][1]) for k in kind],
            "unit": [MATERIALS[k][2] for k in kind],
            "supplier_id": suppliers["item_id"].to_numpy()[supplier],
            "lead_time_days": np.round(
                np.clip(suppliers["lead_time_days"].to_numpy()[supplier] + noise(rng, ITEMS, 3), 1, 80), 1
            ),
            "min_order_qty": np.clip(rng.lognormal(3.6, 0.7, ITEMS), 1, 4000).astype(int),
            "price_per_unit": np.round(
                [MATERIALS[k][4] * GRADES[g][1] * rng.lognormal(0, 0.25) for k, g in zip(kind, grade)], 2
            ),
            "shelf_life_days": np.round([MATERIALS[k][3] * rng.lognormal(0, 0.15) for k in kind]).astype(int),
        }
    )
    same_kind = materials.groupby("material_type")["material_id"].apply(list)
    materials["substitute_ids"] = [
        "|".join(rng.choice([m for m in same_kind[k] if m != own], int(rng.integers(1, 4)), replace=False))
        for k, own in zip(kind, materials["material_id"])
    ]
    return materials, quality


def make_skus(rng, suppliers, materials):
    quality = noise(rng, ITEMS)
    products = ["PUMP", "VALVE", "MOTOR", "SENSOR", "BEARING", "FILTER", "CABLE", "DRILL", "COMPRESSOR", "GEARBOX"]
    brand = rng.choice(["Astra", "Zenith", "Kite", "Orion", "Nova", "Vertex", "Cobalt"], ITEMS)
    product = rng.choice(products, ITEMS)
    volatility = rng.choice(["low", "medium", "high"], ITEMS, p=[0.4, 0.35, 0.25])
    abc = rng.choice(["A", "B", "C"], ITEMS, p=[0.25, 0.45, 0.3])
    parts = [rng.choice(ITEMS, int(rng.integers(3, 8)), replace=False) for _ in range(ITEMS)]
    supplier = [materials["supplier_id"].iat[p[0]] for p in parts]
    waiting = materials["lead_time_days"].to_numpy()
    order_qty = np.clip(rng.lognormal(2.6, 0.7, ITEMS), 1, 1000).astype(int)
    demand = np.array([{"low": 0.7, "medium": 1.0, "high": 1.4}[v] for v in volatility])
    size = np.array([1 + products.index(p) % 5 for p in product])
    price = (
        np.array([22 + 31 * products.index(p) for p in product])
        * np.array([{"A": 1.3, "B": 1.0, "C": 0.8}[a] for a in abc])
        * rng.lognormal(0, 0.25, ITEMS)
    )
    skus = pd.DataFrame(
        {
            "item_id": ids("SKUI", ITEMS),
            "sku_id": [f"{b.upper()}-{p}-{n}" for b, p, n in zip(brand, product, ids("", ITEMS))],
            "product": [p.lower() for p in product],
            "brand": brand,
            "category": rng.choice(["finished", "kit", "spares", "consumable", "assembly"], ITEMS),
            "subcategory": rng.choice(["standard", "premium", "economy", "industrial", "retail"], ITEMS),
            "unit": np.where(np.isin(product, ["CABLE"]), "meter", "pcs"),
            "lead_time_days": np.round(
                np.clip([waiting[p].mean() * 0.8 for p in parts] * np.exp(-0.2 * quality), 1, 90), 1
            ),
            "min_order_qty": order_qty,
            "reorder_point": np.maximum(1, np.round(order_qty * 0.5 * demand * rng.uniform(0.7, 1.3, ITEMS))).astype(
                int
            ),
            "safety_stock": np.maximum(
                1, np.round(order_qty * 0.25 * demand * np.exp(0.2 * quality) * rng.uniform(0.7, 1.4, ITEMS))
            ).astype(int),
            "weight_kg": np.round(size * rng.lognormal(0.6, 0.5, ITEMS), 1),
            "volume_cbm": np.round(size * rng.lognormal(-3.2, 0.4, ITEMS), 3),
            "supplier_id": supplier,
            "material_ids": ["|".join(materials["material_id"].iloc[p]) for p in parts],
            "abc_class": abc,
            "demand_volatility": volatility,
            "price": np.round(price, 2),
            "cost": np.round(price * np.clip(0.62 - 0.05 * quality + noise(rng, ITEMS, 0.04), 0.35, 0.9), 2),
        }
    )
    used_in = {}
    for sku, p in zip(skus["sku_id"], parts):
        for i in p:
            used_in.setdefault(i, sku)
    materials["bom_parent_sku"] = [used_in.get(i, "") for i in range(ITEMS)]
    return skus, quality


# --- Ratings -------------------------------------------------------------------------------


def make_ratings(rng, items, quality, lower_is_better, business, extra):
    """
    What users thought of the items they worked with. A rating follows the item's hidden quality and how
    well it does on what this user cares about, compared with other items in the same line of business.

    lower_is_better: columns users weigh differently (cost, time)
    business:        columns that make up a user's usual line of business
    extra:           function(items, ratings) -> further columns
    """
    groups = items.groupby(business).indices
    lines = [rows for rows in groups.values() if len(rows) >= 8]
    values = items[lower_is_better].astype(float)
    peers = values.groupby([items[c] for c in business])
    advantage = (
        -((values - peers.transform("mean")) / peers.transform("std").replace(0, np.nan))
        .fillna(0)
        .clip(-2.5, 2.5)
        .to_numpy()
    )

    users, rows, opinions = [], [], []
    for user in ids("U", USERS):
        own = lines[int(rng.integers(len(lines)))]
        usual = min(len(own), int(RATINGS_PER_USER * 0.7))
        seen = np.unique(
            np.concatenate([rng.choice(own, usual, replace=False), rng.choice(len(items), RATINGS_PER_USER - usual)])
        )
        cares_about = rng.dirichlet(np.ones(len(lower_is_better))) * 0.75
        opinion = (
            3.35
            + rng.normal(0, 0.25)
            + 0.85 * quality[seen]
            + advantage[seen] @ cares_about
            + noise(rng, len(seen), 0.4)
        )
        users += [user] * len(seen)
        rows += seen.tolist()
        opinions += opinion.tolist()
    rated = items.iloc[rows].reset_index(drop=True)
    ratings = pd.DataFrame({"user_id": users, "item_id": rated["item_id"], "rating": np.clip(np.round(opinions), 1, 5)})
    for name, column in extra(rated, ratings["rating"].to_numpy()).items():
        ratings[name] = column
    return ratings


def main():
    rng = np.random.default_rng(SEED)

    def count(mean):
        return rng.poisson(np.maximum(mean, 0.1)) + 1

    suppliers, supplier_quality = make_suppliers(rng)
    materials, material_quality = make_materials(rng, suppliers)
    skus, sku_quality = make_skus(rng, suppliers, materials)
    lanes, lane_quality = make_lanes(rng)
    carriers, carrier_quality = make_carriers(rng)
    warehouses, warehouse_quality = make_warehouses(rng)

    datasets = {
        "logistics_carriers": (
            carriers,
            carrier_quality,
            ["cost_per_kg", "avg_transit_days"],
            ["country", "mode"],
            lambda i, r: {
                "shipment_count": (n := count(6 * r)),
                "total_spend": np.round(n * i["cost_per_shipment_base"], 2),
                "transit_days_actual": np.round(i["avg_transit_days"] * rng.uniform(0.9, 1.35 - 0.05 * r), 1),
            },
        ),
        "logistics_lanes": (
            lanes,
            lane_quality,
            ["avg_cost_per_shipment", "transit_days_typical"],
            ["origin_country", "mode"],
            lambda i, r: {
                "frequency": (n := count(2 * r)),
                "volume_shipped": np.round(n * i["typical_volume_teu"], 2),
                "total_spend": np.round(n * i["avg_cost_per_shipment"], 2),
            },
        ),
        "logistics_warehouses": (
            warehouses,
            warehouse_quality,
            ["storage_cost_per_pallet", "lead_time_days_ship"],
            ["country", "temperature_zone"],
            lambda i, r: {
                "orders_fulfilled": count(40 * r),
                "storage_units": count(i["capacity_pallets"] * 0.02),
                "throughput_units": count(i["capacity_pallets"] * 0.01 * r),
            },
        ),
        "supply_chain_suppliers": (
            suppliers,
            supplier_quality,
            ["lead_time_days", "min_order_value"],
            ["category", "country"],
            lambda i, r: {
                "orders_placed": (n := count(3 * r)),
                "total_spend": np.round(n * i["min_order_value"] * 1.2, 2),
                "defect_rate": np.round(np.clip((100 - i["quality_score"]) / 400 * rng.uniform(0.7, 1.3), 0, 0.4), 4),
                "on_time_delivery_pct": np.round(np.clip(i["reliability_score"] + r - 3, 0, 100), 1),
            },
        ),
        "supply_chain_materials": (
            materials,
            material_quality,
            ["price_per_unit", "lead_time_days"],
            ["material_type", "form"],
            lambda i, r: {
                "consumption_qty": count(i["min_order_qty"] * 0.8),
                "orders_placed": count(2 * r),
                "stockouts": rng.poisson(np.maximum(0.1, i["lead_time_days"] / 12)),
                "wastage_rate": np.round(np.clip(0.12 - 0.015 * r + rng.normal(0, 0.01, len(r)), 0, 0.4), 4),
            },
        ),
        "supply_chain_skus": (
            skus,
            sku_quality,
            ["price", "lead_time_days"],
            ["product", "brand"],
            lambda i, r: {
                "demand_qty": count(i["reorder_point"] * 1.5),
                "orders_placed": count(2 * r),
                "stockouts": rng.poisson(np.maximum(0.1, 5 - r)),
                "fill_rate": np.round(np.clip(0.78 + 0.035 * r + rng.normal(0, 0.02, len(r)), 0.4, 0.99), 4),
                "forecast_accuracy": np.round(np.clip(0.66 + 0.04 * r + rng.normal(0, 0.03, len(r)), 0.35, 0.99), 4),
            },
        ),
    }
    for name, (items, quality, lower_is_better, business, extra) in datasets.items():
        ratings = make_ratings(rng, items, quality, lower_is_better, business, extra)
        items.to_csv(OUTPUT_DIR / f"{name}_content.csv", index=False)
        ratings.to_csv(OUTPUT_DIR / f"{name}_interactions.csv", index=False)
        print(f"{name}: {len(items)} items, {len(ratings)} ratings")


if __name__ == "__main__":
    main()
