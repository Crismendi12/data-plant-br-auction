"""I-301: Asset Qualifier — filters by price, type, and classifies strategy."""
import json
import sys

MIN_PRICE = 100_000
MAX_PRICE = 1_000_000
VALID_TYPES = {"commercial", "residential"}


def qualify(listing):
    """Returns (qualified: bool, reason: str, strategy: str)."""
    price = listing.get("price_brl")
    prop_type = listing.get("property_type", "unknown")

    if not price:
        return False, "no_price", None

    if price < MIN_PRICE:
        return False, f"price_below_min ({price:,.0f} < {MIN_PRICE:,.0f})", None

    if price > MAX_PRICE:
        return False, f"price_above_max ({price:,.0f} > {MAX_PRICE:,.0f})", None

    if prop_type not in VALID_TYPES:
        return False, f"invalid_type ({prop_type})", None

    # Strategy classification (hold vs flip)
    strategy = classify_strategy(listing)

    return True, "qualified", strategy


def classify_strategy(listing):
    """Classify as 'hold' or 'flip' based on heuristics.
    No repair strategy — flip means buy and resell as-is.
    """
    praca = listing.get("praca")
    source_type = listing.get("source_type", "")
    price = listing.get("price_brl", 0)

    flip_score = 0
    hold_score = 0

    # 3a praca = deep discount = flip candidate
    if praca == 3:
        flip_score += 3
    elif praca == 2:
        flip_score += 2
    elif praca == 1:
        hold_score += 1

    # Bank direct sales tend to be more stable = hold
    if source_type == "bank":
        hold_score += 2

    # Auction house = more likely flip opportunity
    if source_type == "auction_house":
        flip_score += 1

    # Lower price = easier to flip
    if price and price < 300_000:
        flip_score += 1
    elif price and price > 600_000:
        hold_score += 1

    # Commercial properties lean toward hold (rental income)
    if listing.get("property_type") == "commercial":
        hold_score += 1

    return "flip" if flip_score > hold_score else "hold"


def qualify_batch(listings):
    qualified = []
    rejected = []
    for listing in listings:
        is_qualified, reason, strategy = qualify(listing)
        listing["qualified"] = is_qualified
        listing["qualification_reason"] = reason
        listing["strategy"] = strategy
        if is_qualified:
            qualified.append(listing)
        else:
            rejected.append(listing)
    return qualified, rejected


if __name__ == "__main__":
    data = json.load(sys.stdin)
    qualified, rejected = qualify_batch(data)

    print(json.dumps(qualified, ensure_ascii=False, indent=2))

    total = len(data)
    q_count = len(qualified)
    r_count = len(rejected)
    flip_count = sum(1 for q in qualified if q.get("strategy") == "flip")
    hold_count = sum(1 for q in qualified if q.get("strategy") == "hold")

    print(f"\nQualification: {q_count}/{total} passed ({q_count/total*100:.0f}%)", file=sys.stderr)
    print(f"  Flip: {flip_count} | Hold: {hold_count}", file=sys.stderr)
    if rejected:
        reasons = {}
        for r in rejected:
            reason = r["qualification_reason"].split(" (")[0]
            reasons[reason] = reasons.get(reason, 0) + 1
        print(f"  Rejected reasons: {reasons}", file=sys.stderr)
