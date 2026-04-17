"""Scoring engine — 33/33/33 model.

Three equal dimensions, each 0-100:
  1. Spread (33%): How far below market is the price?
  2. Legal Risk (33%): How clean is the acquisition? (lower risk = higher score)
  3. Hold Value (33%): Will it appreciate? Can it generate income?

Combined score = weighted average, capped at 100.
"""
import json
import re
import sys


def score_spread(listing):
    """How far below market is this price? 0-100.

    Uses true acquisition cost (bid + commission + ITBI + cartorio + arrears)
    when available, so the spread reflects real margin, not nominal discount.
    """
    extra_cost_pct = listing.get("extra_cost_pct", 0)

    # Priority 1: Real discount from property reference value
    discount_pct = listing.get("discount_pct")
    if discount_pct is not None and discount_pct > 0:
        real_discount = max(0, discount_pct - extra_cost_pct)
        score = min(95, 50 + real_discount * 1.1)
        if listing.get("auction_type") == "judicial":
            score += 2
        return max(0, min(100, round(score)))

    # Priority 2: Market comp discount (FIPE ZAP / Caixa comps)
    market_disc = listing.get("market_discount_pct")
    if market_disc is not None and market_disc > 0:
        real_discount = max(0, market_disc - extra_cost_pct)
        score = min(92, 48 + real_discount * 1.0)
        if listing.get("praca") == 2:
            score += 3
        elif listing.get("praca") == 3:
            score += 5
        return max(0, min(100, round(score)))

    # Fallback: heuristic
    score = 50
    praca = listing.get("praca")
    if praca == 3:
        score += 25
    elif praca == 2:
        score += 15
    elif praca == 1:
        score += 5

    source_type = listing.get("source_type", "")
    if source_type == "auction_house":
        score += 5
    elif source_type == "bank":
        score += 3
    elif source_type == "bankruptcy":
        score += 10

    auction_type = listing.get("auction_type", "")
    if auction_type == "judicial":
        score += 5
    elif auction_type == "extrajudicial":
        score += 3

    price = listing.get("price_brl", 0)
    if price:
        if price < 200_000:
            score += 5
        elif price < 400_000:
            score += 3
        elif price > 800_000:
            score -= 3

    price_per_sqm = listing.get("price_per_sqm")
    if price_per_sqm and price_per_sqm < 2000:
        score += 5
    elif price_per_sqm and price_per_sqm < 4000:
        score += 2

    return max(0, min(100, score))


def score_legal_risk(listing):
    """How clean is this acquisition? Higher = less risk = better.

    Signals parsed from listing data:
    - Ownership: "direitos sobre" / "fração ideal" = partial rights (risky)
    - Occupancy: "ocupado" = someone inside (eviction needed)
    - Auction type: judicial = court-ordered (complex), direct_sale = cleanest
    - Praca round: later rounds may signal disputes
    - Source: bank direct sale = cleaner than auction house
    """
    score = 50  # neutral baseline
    title = (listing.get("title") or "").lower()

    # Ownership clarity
    if "direitos sobre" in title or "direito sobre" in title:
        score -= 20  # partial rights = major risk
        listing["legal_flag"] = "partial_rights"
    elif "fração ideal" in title or "fracao ideal" in title:
        score -= 25  # fractional ownership = worst
        listing["legal_flag"] = "fractional"
    else:
        score += 10  # appears to be full ownership
        listing["legal_flag"] = "full_ownership"

    # Occupancy
    if "desocupado" in title or "desocupada" in title:
        score += 15  # vacant = ready to sell
        listing["occupancy"] = "vacant"
    elif "ocupado" in title or "ocupada" in title:
        score -= 15  # occupied = eviction risk (3+ months)
        listing["occupancy"] = "occupied"
    else:
        listing["occupancy"] = "unknown"

    # Auction type complexity
    auction_type = listing.get("auction_type", "")
    if auction_type == "direct_sale":
        score += 15  # bank selling directly = cleanest
    elif auction_type == "bidding":
        score += 10  # licitação = structured
    elif auction_type == "extrajudicial":
        score += 5  # extrajudicial = less court involvement
    elif auction_type == "auction":
        score += 0  # neutral
    elif auction_type == "judicial":
        score -= 10  # court-ordered = complex legal chain

    # Source reliability
    source_type = listing.get("source_type", "")
    if source_type == "bank":
        score += 10  # bank = cleaner title
    elif source_type == "auction_house":
        score += 0

    # Multiple units or combined lots = complexity
    if re.search(r"(lote\s+\d+.*lote\s+\d+|unid.*unid|conjunto|combinad)", title):
        score -= 5

    # Condition rating (from detail scraper)
    condition = listing.get("condition_rating")
    if condition is not None:
        if condition >= 4:
            score += 5
        elif condition <= 2:
            score -= 10
        # condition 3 = neutral, no adjustment

    # Condition flags
    cond_flags = listing.get("condition_flags", [])
    if "avariado" in cond_flags:
        score -= 10
    if "sem_vistoria" in cond_flags:
        score -= 5
    if "nao_averbado" in cond_flags:
        score -= 8

    return max(0, min(100, score))


def score_hold_value(listing):
    """Will this appreciate? Can it generate income? 0-100."""
    score = 40

    # Urban development zone boost (GeoSampa Plano Diretor)
    urban_boost = listing.get("urban_dev_boost", 0)
    if urban_boost > 0:
        score += urban_boost

    # Property type income potential
    if listing.get("property_type") == "commercial":
        score += 15
    asset_class = listing.get("asset_class", "")
    if asset_class == "apartment":
        score += 10
    elif asset_class == "commercial_unit":
        score += 12
    elif asset_class == "warehouse":
        score += 8
    elif asset_class == "house":
        score += 5
    elif asset_class == "land":
        score += 15

    # Location premium
    state = listing.get("state", "")
    if state in ("SP", "RJ"):
        score += 10
    elif state in ("MG", "PR", "RS", "BA", "SC"):
        score += 5
    elif state == "DF":
        score += 8

    # Area bonus
    area = listing.get("area_sqm")
    if area and area > 100:
        score += 5
    if area and area > 500:
        score += 5

    # Market velocity: faster-selling neighborhoods = higher hold value
    months = listing.get("est_months_to_sell")
    if months:
        if months <= 5:
            score += 10  # high liquidity
        elif months <= 7:
            score += 5
        elif months >= 12:
            score -= 5  # illiquid market

    return max(0, min(100, score))


def score_batch(listings):
    for listing in listings:
        listing["spread_score"] = score_spread(listing)
        listing["legal_score"] = score_legal_risk(listing)
        listing["hold_value_score"] = score_hold_value(listing)

        # 33/33/33 combined score
        listing["combined_score"] = round(
            listing["spread_score"] * 0.33
            + listing["legal_score"] * 0.33
            + listing["hold_value_score"] * 0.34
        )

        # Deal classification using all three dimensions
        ss = listing["spread_score"]
        ls = listing["legal_score"]
        hv = listing["hold_value_score"]

        if ss >= 70 and ls >= 60 and hv >= 55:
            listing["deal_class"] = "best"
        elif ss >= 70 and ls >= 50:
            listing["deal_class"] = "flip"
        elif hv >= 60 and ls >= 50:
            listing["deal_class"] = "hold"
        else:
            listing["deal_class"] = "watch"

    return listings


if __name__ == "__main__":
    data = json.load(sys.stdin)
    results = score_batch(data)
    print(json.dumps(results, ensure_ascii=False, indent=2))

    best = sum(1 for r in results if r["deal_class"] == "best")
    flip = sum(1 for r in results if r["deal_class"] == "flip")
    hold = sum(1 for r in results if r["deal_class"] == "hold")
    watch = sum(1 for r in results if r["deal_class"] == "watch")
    avg_s = sum(r["spread_score"] for r in results) / len(results) if results else 0
    avg_l = sum(r["legal_score"] for r in results) / len(results) if results else 0
    avg_h = sum(r["hold_value_score"] for r in results) / len(results) if results else 0

    print(f"\nScored: {len(results)} assets", file=sys.stderr)
    print(f"  Avg spread: {avg_s:.0f} | Avg legal: {avg_l:.0f} | Avg hold: {avg_h:.0f}", file=sys.stderr)
    print(f"  Best: {best} | Flip: {flip} | Hold: {hold} | Watch: {watch}", file=sys.stderr)
