"""E-204: Urban Development Enrichment — flags properties inside Plano Diretor zones.

Uses GeoSampa WFS (São Paulo) to check if properties fall within
Eixos de Estruturação da Transformação Urbana (urban transformation axes).
Properties in these zones have higher development potential and upside.

Data flow:
1. Extract neighborhood from title
2. Geocode neighborhood via Nominatim (OSM, free, cached)
3. Fetch GeoSampa transformation axes as GeoJSON
4. Point-in-polygon: neighborhood centroid vs zone polygons
5. Tag deals with zone info and development score boost
"""
import json
import os
import re
import time
import urllib.request
import urllib.parse
from math import radians, cos, sin, asin, sqrt
from typing import Optional

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
GEOCODE_CACHE_FILE = os.path.join(DATA_DIR, "geocode_cache.json")
GEOSAMPA_CACHE_FILE = os.path.join(DATA_DIR, "geosampa_eixos.json")

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
GEOSAMPA_WFS = "http://wfs.geosampa.prefeitura.sp.gov.br/geoserver/ows"

# Key GeoSampa layers for urban development
GEOSAMPA_LAYERS = {
    "eixos_transformacao": {
        "layer": "geoportal:pde2014_v_eetr_03_map",
        "label": "Eixo de Estruturação da Transformação",
        "score_boost": 15,
    },
    "eixos_ativados": {
        "layer": "geoportal:eixo_ativado_decreto",
        "label": "Eixo Ativado por Decreto",
        "score_boost": 12,
    },
}


def extract_neighborhood(title: str, city: str) -> Optional[str]:
    """Pull neighborhood name from auction listing titles."""
    if not title:
        return None

    # Pattern 1: "X m² - NEIGHBORHOOD - CITY - STATE"
    m = re.search(r"-\s+([^-]+?)\s+-\s+" + re.escape(city) + r"\s*-?\s*\w{2}", title)
    if m:
        nbhd = m.group(1).strip()
        # Filter out descriptors that aren't neighborhoods
        if len(nbhd) > 2 and not re.match(r"^(Lote|Unid|Apto|Casa|Sala|Vaga)\b", nbhd, re.I):
            return nbhd

    # Pattern 2: title contains "(Condomínio X) - NEIGHBORHOOD"
    m2 = re.search(r"\)\s*-\s+([^-]+?)\s+-\s+", title)
    if m2:
        nbhd = m2.group(1).strip()
        if len(nbhd) > 2:
            return nbhd

    # Pattern 3: "na Avenida X - NEIGHBORHOOD"
    m3 = re.search(r"(?:na|no|em)\s+((?:Avenida|Rua|Alameda)\s+[^-]+)", title)
    if m3:
        return m3.group(1).strip()

    return None


def load_geocode_cache() -> dict:
    if os.path.exists(GEOCODE_CACHE_FILE):
        with open(GEOCODE_CACHE_FILE) as f:
            return json.load(f)
    return {}


def save_geocode_cache(cache: dict):
    with open(GEOCODE_CACHE_FILE, "w") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def geocode_neighborhood(neighborhood: str, city: str, state: str, cache: dict) -> Optional[tuple]:
    """Geocode a neighborhood using Nominatim. Returns (lat, lng) or None."""
    cache_key = f"{neighborhood}, {city}, {state}"
    if cache_key in cache:
        val = cache[cache_key]
        return (val["lat"], val["lng"]) if val else None

    query = f"{neighborhood}, {city}, {state}, Brazil"
    params = urllib.parse.urlencode({
        "q": query,
        "format": "json",
        "limit": 1,
        "countrycodes": "br",
    })
    url = f"{NOMINATIM_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "LeilaoAI/1.0 (real-estate-research)",
        })
        resp = urllib.request.urlopen(req, timeout=10)
        results = json.loads(resp.read())

        if results:
            lat = float(results[0]["lat"])
            lng = float(results[0]["lon"])
            cache[cache_key] = {"lat": lat, "lng": lng}
            return (lat, lng)
        else:
            cache[cache_key] = None
            return None
    except Exception as e:
        print(f"    Geocode error for '{query}': {e}")
        cache[cache_key] = None
        return None
    finally:
        time.sleep(1.1)  # Nominatim rate limit: 1 req/sec


def fetch_geosampa_layer(layer_name: str) -> list[dict]:
    """Fetch GeoSampa WFS layer as GeoJSON features in EPSG:4326."""
    if os.path.exists(GEOSAMPA_CACHE_FILE):
        with open(GEOSAMPA_CACHE_FILE) as f:
            cached = json.load(f)
        if layer_name in cached:
            return cached[layer_name]
    else:
        cached = {}

    params = urllib.parse.urlencode({
        "service": "wfs",
        "version": "1.0.0",
        "request": "GetFeature",
        "typeName": layer_name,
        "outputFormat": "application/json",
        "srsName": "EPSG:4326",
    })
    url = f"{GEOSAMPA_WFS}?{params}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "LeilaoAI/1.0"})
        resp = urllib.request.urlopen(req, timeout=120)
        data = json.loads(resp.read())
        features = data.get("features", [])
        cached[layer_name] = features
        with open(GEOSAMPA_CACHE_FILE, "w") as f:
            json.dump(cached, f)
        return features
    except Exception as e:
        print(f"    GeoSampa fetch error for {layer_name}: {e}")
        return []


def haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distance in km between two points."""
    lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlng / 2) ** 2
    return 2 * 6371 * asin(sqrt(a))


def point_in_polygon(lat: float, lng: float, polygon_coords: list) -> bool:
    """Ray-casting point-in-polygon for a single ring. Coords are [lng, lat] pairs."""
    n = len(polygon_coords)
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = polygon_coords[i][0], polygon_coords[i][1]  # lng, lat
        xj, yj = polygon_coords[j][0], polygon_coords[j][1]
        if ((yi > lat) != (yj > lat)) and (lng < (xj - xi) * (lat - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def point_near_polygon(lat: float, lng: float, polygon_coords: list, threshold_km: float = 1.0) -> Optional[float]:
    """Check if point is within threshold_km of any polygon vertex. Returns distance or None."""
    min_dist = float("inf")
    for coord in polygon_coords:
        d = haversine(lat, lng, coord[1], coord[0])
        if d < min_dist:
            min_dist = d
    return min_dist if min_dist <= threshold_km else None


def check_in_zone(lat: float, lng: float, features: list) -> Optional[dict]:
    """Check if a point is inside or near any zone polygon."""
    for feat in features:
        geom = feat.get("geometry", {})
        geom_type = geom.get("type", "")
        coords = geom.get("coordinates", [])

        rings = []
        if geom_type == "Polygon":
            rings = [coords[0]] if coords else []
        elif geom_type == "MultiPolygon":
            rings = [poly[0] for poly in coords]

        for ring in rings:
            if point_in_polygon(lat, lng, ring):
                return {"inside": True, "distance_km": 0, "properties": feat.get("properties", {})}

    # Not inside any polygon -- check proximity (within 1km)
    best_dist = float("inf")
    best_props = None
    for feat in features:
        geom = feat.get("geometry", {})
        geom_type = geom.get("type", "")
        coords = geom.get("coordinates", [])

        rings = []
        if geom_type == "Polygon":
            rings = [coords[0]] if coords else []
        elif geom_type == "MultiPolygon":
            rings = [poly[0] for poly in coords]

        for ring in rings:
            dist = point_near_polygon(lat, lng, ring, threshold_km=1.0)
            if dist is not None and dist < best_dist:
                best_dist = dist
                best_props = feat.get("properties", {})

    if best_dist < float("inf"):
        return {"inside": False, "distance_km": round(best_dist, 2), "properties": best_props}

    return None


def enrich_with_urban(listings: list) -> tuple:
    """Enrich listings with urban development zone data.

    Returns (enriched_listings, count_enriched).
    """
    geocode_cache = load_geocode_cache()
    enriched_count = 0

    # Step 1: Extract geocodable location for SP deals
    to_geocode = {}
    for listing in listings:
        city = listing.get("city", "")
        state = listing.get("state", "")

        # Match São Paulo city (handles "São Paulo", "SAO PAULO", "Sao Paulo")
        is_sp_city = state == "SP" and re.search(r"(?i)s[aã]o\s*paulo", city)
        if not is_sp_city:
            continue

        # Try neighborhood from title first (Mega Leiloes pattern)
        nbhd = extract_neighborhood(listing.get("title", ""), city)

        # For Caixa: neighborhood field is populated from location parsing
        if not nbhd and listing.get("neighborhood"):
            nbhd = listing["neighborhood"]

        # Use street address for geocoding if available
        address = listing.get("address", "")
        has_street = bool(address and re.search(r"(?i)(rua|av|aven|alameda|estrada|rodovia|praca|travessa)", address))

        if has_street:
            listing["_geocode_query"] = address + ", São Paulo, SP"
            listing["_geocode_key"] = address
            listing["_neighborhood"] = nbhd or ""
            if address not in to_geocode:
                to_geocode[address] = (address, "São Paulo", "SP")
        elif nbhd:
            listing["_geocode_query"] = f"{nbhd}, São Paulo, SP"
            listing["_geocode_key"] = f"{nbhd}, São Paulo, SP"
            listing["_neighborhood"] = nbhd
            key = f"{nbhd}, São Paulo, SP"
            if key not in to_geocode:
                to_geocode[key] = (nbhd, "São Paulo", "SP")

    print(f"  Geocodable SP deals: {len(to_geocode)} unique locations")

    # Geocode
    geocoded = 0
    for key, (query_name, city, state) in to_geocode.items():
        cache_key = f"{query_name}, {city}, {state}"
        if cache_key not in geocode_cache:
            geocode_neighborhood(query_name, city, state, geocode_cache)
            geocoded += 1

    if geocoded > 0:
        save_geocode_cache(geocode_cache)
        print(f"  Geocoded: {geocoded} new locations ({len(geocode_cache)} total cached)")

    # Step 2: Fetch GeoSampa zones
    all_features = {}
    for zone_key, zone_info in GEOSAMPA_LAYERS.items():
        print(f"  Fetching {zone_key}: {zone_info['layer']}...")
        features = fetch_geosampa_layer(zone_info["layer"])
        print(f"    -> {len(features)} features")
        all_features[zone_key] = features

    # Step 3: Check each deal against zones
    for listing in listings:
        geocode_key = listing.pop("_geocode_key", None)
        geocode_query = listing.pop("_geocode_query", None)
        nbhd = listing.pop("_neighborhood", None)
        if not geocode_key:
            continue

        # Look up coords from cache
        coords = None
        for cache_key_try in [f"{geocode_key}, São Paulo, SP", geocode_key]:
            if cache_key_try in geocode_cache:
                coords = geocode_cache[cache_key_try]
                break
        if not coords:
            continue

        lat, lng = coords["lat"], coords["lng"]
        listing["latitude"] = lat
        listing["longitude"] = lng
        if nbhd:
            listing["neighborhood"] = nbhd

        best_zone = None
        best_boost = 0

        for zone_key, zone_info in GEOSAMPA_LAYERS.items():
            features = all_features.get(zone_key, [])
            if not features:
                continue

            result = check_in_zone(lat, lng, features)
            if result and zone_info["score_boost"] > best_boost:
                best_zone = {
                    "zone_type": zone_key,
                    "zone_label": zone_info["label"],
                    "inside": result["inside"],
                    "distance_km": result["distance_km"],
                }
                best_boost = zone_info["score_boost"]

        if best_zone:
            listing["urban_dev_zone"] = best_zone["zone_type"]
            listing["urban_dev_label"] = best_zone["zone_label"]
            listing["urban_dev_inside"] = best_zone["inside"]
            listing["urban_dev_distance_km"] = best_zone["distance_km"]
            # Boost is higher for inside, reduced by distance for nearby
            if best_zone["inside"]:
                listing["urban_dev_boost"] = best_boost
            else:
                # Linear decay: full boost at 0km, 0 at 1km
                listing["urban_dev_boost"] = round(best_boost * (1 - best_zone["distance_km"]), 1)
            enriched_count += 1

    # Step 4: City-level geocoding fallback for ALL deals without coordinates
    city_geo_count = 0
    city_cache = {}
    for listing in listings:
        if listing.get("latitude") and listing.get("longitude"):
            continue
        city = listing.get("city", "")
        state = listing.get("state", "")
        if not city or not state:
            continue
        city_key = f"{city}, {state}"
        if city_key not in city_cache:
            coords = geocode_neighborhood(city, state, "Brazil", geocode_cache)
            city_cache[city_key] = coords
            time.sleep(1.1)
        else:
            coords = city_cache[city_key]
        if coords:
            listing["latitude"] = coords[0]
            listing["longitude"] = coords[1]
            city_geo_count += 1

    if city_geo_count > 0:
        save_geocode_cache(geocode_cache)
        print(f"  City-level geocoded: {city_geo_count} deals")

    return listings, enriched_count
