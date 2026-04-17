"""E-201: Property Data Normalizer — unified schema from all sources."""
import re
import hashlib
import json

BRAZILIAN_STATES = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO"
}


def generate_id(source, url, title):
    raw = f"{source}:{url}:{title}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def extract_state(location):
    if not location:
        return ""
    for state in BRAZILIAN_STATES:
        if re.search(rf"\b{state}\b", location.upper()):
            return state
    return ""


def extract_city(location):
    if not location:
        return ""
    parts = [p.strip() for p in location.split(",")]
    for part in parts:
        # Strip trailing " - XX" state suffix (e.g. "São Paulo - SP" -> "São Paulo")
        clean = re.sub(r"\s*-\s*[A-Z]{2}$", "", part).strip()
        if clean.upper() not in BRAZILIAN_STATES and len(clean) > 2:
            return clean
    return parts[0] if parts else ""


def classify_property_type(title, property_type=""):
    text = f"{title} {property_type}".lower()
    commercial_keywords = ["comercial", "sala", "loja", "galpao", "galpão", "escritorio",
                          "escritório", "deposito", "depósito", "barracao", "barracão",
                          "predio comercial", "prédio comercial"]
    residential_keywords = ["casa", "apartamento", "apto", "residencial", "sobrado",
                           "cobertura", "flat", "kitnet", "studio", "loft", "chacara",
                           "chácara", "sitio", "sítio"]

    for kw in commercial_keywords:
        if kw in text:
            return "commercial"
    for kw in residential_keywords:
        if kw in text:
            return "residential"
    if "terreno" in text or "lote" in text:
        return "land"
    return "unknown"


def classify_asset_class(title, property_type=""):
    text = f"{title} {property_type}".lower()
    mapping = {
        "apartment": ["apartamento", "apto", "cobertura", "flat", "kitnet", "studio", "loft"],
        "house": ["casa", "sobrado", "chacara", "chácara", "sitio", "sítio"],
        "commercial_unit": ["sala", "loja", "escritorio", "escritório"],
        "warehouse": ["galpao", "galpão", "deposito", "depósito", "barracao", "barracão"],
        "land": ["terreno", "lote", "gleba"],
        "building": ["predio", "prédio", "edificio", "edifício"],
    }
    for cls, keywords in mapping.items():
        for kw in keywords:
            if kw in text:
                return cls
    return "other"


def normalize(raw_listing):
    source = raw_listing.get("source", "unknown")
    title = raw_listing.get("title", "")
    url = raw_listing.get("url", "")
    location = raw_listing.get("location", "")
    prop_type = raw_listing.get("property_type", "")

    # Use raw address field (street-level) if available, fall back to location (city-level)
    raw_address = raw_listing.get("address", "")
    address = raw_address if raw_address else location

    # State: prefer explicit raw field (Caixa injects it), fall back to location extraction
    state = raw_listing.get("state", "") or extract_state(location)

    # City + neighborhood: for Caixa "NEIGHBORHOOD, CITY" format
    city = extract_city(location)
    neighborhood = ""
    if source == "caixa" and "," in location:
        parts = [p.strip() for p in location.split(",")]
        city = parts[-1]  # City is the last part in Caixa format
        neighborhood = parts[0]  # First part is neighborhood

    normalized = {
        "id": generate_id(source, url, title),
        "source": source,
        "source_type": raw_listing.get("source_type", "unknown"),
        "title": title.strip(),
        "address": address,
        "city": city,
        "state": state,
        "neighborhood": neighborhood,
        "price_brl": raw_listing.get("price_brl"),
        "area_sqm": raw_listing.get("area_sqm"),
        "price_per_sqm": None,
        "property_type": classify_property_type(title, prop_type),
        "asset_class": classify_asset_class(title, prop_type),
        "praca": raw_listing.get("praca"),
        "auction_date": raw_listing.get("auction_date", ""),
        "auction_type": raw_listing.get("auction_type", "unknown"),
        "url": url,
        "image_url": raw_listing.get("image_url", ""),
        "scraped_at": "",
    }

    if normalized["price_brl"] and normalized["area_sqm"] and normalized["area_sqm"] > 0:
        normalized["price_per_sqm"] = round(normalized["price_brl"] / normalized["area_sqm"], 2)

    # Carry through reference value and discount from sources that provide it
    ref = raw_listing.get("reference_value")
    if ref and ref > 0:
        normalized["reference_value"] = ref
        normalized["discount_pct"] = raw_listing.get("discount_pct")
    else:
        normalized["reference_value"] = None
        normalized["discount_pct"] = None

    # Detail page fields (Layer B) — carried through if present
    detail_fields = [
        "description", "seller", "debtor", "auctioneer", "process_number",
        "matricula", "court", "edital_comissao_pct", "edital_payment",
        "condition_flags", "condition_rating", "photos", "edital_url",
        "financing_available", "fgts_eligible", "bedrooms", "parking",
        "modality_detail",
    ]
    for field in detail_fields:
        val = raw_listing.get(field)
        if val is not None:
            normalized[field] = val

    return normalized


def normalize_batch(raw_listings):
    normalized = []
    seen_urls = set()
    for raw in raw_listings:
        n = normalize(raw)
        if n["url"] and n["url"] in seen_urls:
            continue
        if n["url"]:
            seen_urls.add(n["url"])
        normalized.append(n)
    return normalized


def quality_score(normalized_listing):
    """QI instrument: data completeness as percentage."""
    core_fields = ["title", "price_brl", "city", "state", "property_type", "url", "area_sqm"]
    detail_fields = ["description", "seller", "condition_flags", "photos"]
    core_filled = sum(1 for f in core_fields if normalized_listing.get(f))
    detail_filled = sum(1 for f in detail_fields if normalized_listing.get(f))
    # Core fields worth 70%, detail fields worth 30%
    core_pct = (core_filled / len(core_fields)) * 70
    detail_pct = (detail_filled / len(detail_fields)) * 30
    return round(core_pct + detail_pct)


if __name__ == "__main__":
    import sys
    raw = json.load(sys.stdin)
    results = normalize_batch(raw)
    avg_qi = sum(quality_score(r) for r in results) / len(results) if results else 0
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\nNormalized: {len(results)} records | Avg QI: {avg_qi:.0f}%", file=sys.stderr)
