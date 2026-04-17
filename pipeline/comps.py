"""E-202: Market Comparables Enrichment — calculates real spread using comp data.

Uses multiple comp sources in priority order:
1. Property's own reference_value (from SuperBid or Caixa) — most accurate
2. City-level comps from Caixa appraised values — good approximation
3. State-level average — fallback
"""
import json
import os
import re
from collections import defaultdict

COMPS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "comps_caixa.json")
FIPEZAP_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "fipezap_prices.json")


def load_comps():
    if not os.path.exists(COMPS_FILE):
        return {}
    with open(COMPS_FILE) as f:
        return json.load(f)


def load_fipezap():
    if not os.path.exists(FIPEZAP_FILE):
        return {}
    with open(FIPEZAP_FILE) as f:
        return json.load(f)


def normalize_city_name(city):
    """Normalize city names for matching (uppercase, strip accents, remove suffixes)."""
    if not city:
        return ""
    name = city.upper().strip()
    name = re.sub(r"\s*-\s*[A-Z]{2}$", "", name)
    # Common accent replacements
    for a, b in [("Á", "A"), ("À", "A"), ("Ã", "A"), ("Â", "A"),
                 ("É", "E"), ("Ê", "E"), ("Í", "I"), ("Ó", "O"),
                 ("Ô", "O"), ("Õ", "O"), ("Ú", "U"), ("Ü", "U"),
                 ("Ç", "C")]:
        name = name.replace(a, b)
    return name.strip()


def find_comp(city, state, comps_db):
    """Find the best comp match for a city+state, trying fuzzy matching."""
    if not comps_db:
        return None

    norm_city = normalize_city_name(city)
    norm_state = state.upper().strip() if state else ""

    # Exact match: "CITY, STATE"
    for key, data in comps_db.items():
        parts = key.rsplit(",", 1)
        comp_city = normalize_city_name(parts[0]) if parts else ""
        comp_state = parts[1].strip().upper() if len(parts) > 1 else ""
        if comp_city == norm_city and comp_state == norm_state:
            return data

    # Fuzzy: city name contained in comp key
    for key, data in comps_db.items():
        comp_city = normalize_city_name(key.rsplit(",", 1)[0])
        if norm_city and norm_city in comp_city or comp_city in norm_city:
            comp_state = key.rsplit(",", 1)[1].strip().upper() if "," in key else ""
            if comp_state == norm_state:
                return data

    # State-level fallback: average all cities in same state
    state_prices = []
    for key, data in comps_db.items():
        comp_state = key.rsplit(",", 1)[1].strip().upper() if "," in key else ""
        if comp_state == norm_state:
            state_prices.extend([data["avg_sqm"]] * data["count"])
    if state_prices:
        avg = sum(state_prices) / len(state_prices)
        return {"avg_sqm": round(avg, 2), "count": len(state_prices), "source": "state_avg"}

    return None


def find_fipezap_match(city, fipezap_db):
    """Match a city name against FIPE ZAP database (fuzzy matching)."""
    if not fipezap_db or not city:
        return None

    norm = normalize_city_name(city)

    for fipe_city, price in fipezap_db.items():
        if fipe_city == "Índice FipeZAP":
            continue
        if normalize_city_name(fipe_city) == norm:
            return price

    # Partial match
    for fipe_city, price in fipezap_db.items():
        if fipe_city == "Índice FipeZAP":
            continue
        fn = normalize_city_name(fipe_city)
        if norm and (norm in fn or fn in norm):
            return price

    return None


def enrich_with_comps(listings):
    """Add market comp data and real spread calculation to each listing.

    Priority order:
    1. Property's own reference_value (most accurate)
    2. FIPE ZAP city-level price (official index, 57 cities)
    3. Caixa city-level appraised values (146 cities)
    4. State-level average from Caixa
    """
    comps_db = load_comps()
    fipezap_db = load_fipezap()
    enriched_count = 0

    for listing in listings:
        # Priority 1: Property already has its own reference value
        if listing.get("discount_pct") is not None:
            listing["comp_source"] = "property_reference"
            listing["comp_sqm"] = None
            enriched_count += 1
            continue

        city = listing.get("city", "")
        state = listing.get("state", "")
        price_sqm = listing.get("price_per_sqm")

        if not price_sqm:
            listing["comp_sqm"] = None
            listing["comp_source"] = None
            listing["market_discount_pct"] = None
            continue

        # Priority 2: FIPE ZAP (official market index)
        fipezap_price = find_fipezap_match(city, fipezap_db)
        if fipezap_price:
            real_discount = round((1 - price_sqm / fipezap_price) * 100, 1)
            listing["comp_sqm"] = fipezap_price
            listing["comp_source"] = "fipezap"
            listing["market_discount_pct"] = real_discount
            enriched_count += 1
            continue

        # Priority 3+4: Caixa comps (city or state level)
        comp = find_comp(city, state, comps_db)
        if comp:
            market_sqm = comp["avg_sqm"]
            if market_sqm > 0:
                real_discount = round((1 - price_sqm / market_sqm) * 100, 1)
                listing["comp_sqm"] = market_sqm
                listing["comp_source"] = comp.get("source", "city_caixa")
                listing["market_discount_pct"] = real_discount
                enriched_count += 1
                continue

        listing["comp_sqm"] = None
        listing["comp_source"] = None
        listing["market_discount_pct"] = None

    return listings, enriched_count


if __name__ == "__main__":
    import sys
    data = json.load(sys.stdin)
    enriched, count = enrich_with_comps(data)
    print(json.dumps(enriched, ensure_ascii=False, indent=2))
    print(f"\nEnriched: {count}/{len(data)} deals with comp data", file=sys.stderr)
