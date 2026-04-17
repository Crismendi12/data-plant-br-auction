"""E-205: Market Velocity Enrichment -- estimates time-to-sell per deal.

Uses QuintoAndar listing density + TheLatinvestor sale prices to estimate
how many months it typically takes to sell a property in each neighborhood.

Sources: QuintoAndar (135K active SP listings, 22K RJ), TheLatinvestor, FIPE ZAP.
"""
import json
import os
import re

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
VELOCITY_FILE = os.path.join(DATA_DIR, "market_velocity.json")


def load_velocity_data():
    with open(VELOCITY_FILE) as f:
        return json.load(f)


def normalize_name(name):
    if not name:
        return ""
    name = name.strip().upper()
    replacements = {
        "Á": "A", "À": "A", "Ã": "A", "Â": "A",
        "É": "E", "Ê": "E", "Í": "I", "Ó": "O",
        "Ô": "O", "Õ": "O", "Ú": "U", "Ç": "C",
    }
    for k, v in replacements.items():
        name = name.replace(k, v)
    return name


def find_neighborhood_match(neighborhood, city, state, velocity_data):
    state_data = velocity_data.get(state)
    if not state_data:
        return None

    neighborhoods = state_data.get("neighborhoods", {})
    norm_query = normalize_name(neighborhood)

    # Exact match
    for name, data in neighborhoods.items():
        if normalize_name(name) == norm_query:
            return {"name": name, **data}

    # Partial match (query contains or is contained by a known neighborhood)
    for name, data in neighborhoods.items():
        norm_name = normalize_name(name)
        if norm_name in norm_query or norm_query in norm_name:
            return {"name": name, **data}

    return None


def estimate_from_city_avg(state, velocity_data):
    state_data = velocity_data.get(state)
    if not state_data:
        return None
    return {
        "months_to_sell": state_data.get("city_avg_months_to_sell"),
        "sale_m2": state_data.get("city_avg_sale_m2"),
        "tier": "city_avg",
        "listings": state_data.get("total_active_listings"),
    }


def enrich_with_velocity(listings):
    velocity_data = load_velocity_data()
    enriched = 0

    for listing in listings:
        state = listing.get("state", "")
        city = listing.get("city", "")
        neighborhood = listing.get("neighborhood", "")

        # Try neighborhood match
        match = None
        if neighborhood:
            match = find_neighborhood_match(neighborhood, city, state, velocity_data)

        if not match:
            # Fall back to city average for SP/RJ
            match = estimate_from_city_avg(state, velocity_data)

        if match:
            listing["est_months_to_sell"] = match.get("months_to_sell")
            listing["market_sale_m2"] = match.get("sale_m2")
            listing["neighborhood_tier"] = match.get("tier")
            listing["active_listings_nearby"] = match.get("listings")
            listing["velocity_source"] = "neighborhood" if match.get("name") else "city_avg"
            enriched += 1

    return listings, enriched
