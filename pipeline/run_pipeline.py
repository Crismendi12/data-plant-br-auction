"""Master pipeline runner — chains F-101/102 -> E-201 -> I-301 -> I-302/303."""
import json
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scrapers.mega_leiloes import scrape_all as scrape_mega
from scrapers.superbid import scrape_all as scrape_superbid
from scrapers.caixa import scrape_all as scrape_caixa
from pipeline.normalizer import normalize_batch, quality_score
from pipeline.qualifier import qualify_batch
from pipeline.comps import enrich_with_comps
from pipeline.urban import enrich_with_urban
from pipeline.velocity import enrich_with_velocity
from pipeline.detail_scraper import enrich_with_details
from pipeline.auction_rules import enrich_with_rules
from pipeline.scorer import score_batch
from pipeline.thesis import enrich_with_thesis

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def run(mega_pages=3, superbid_pages=3, caixa_states=None, caixa_max_pages=50):
    if caixa_states is None:
        caixa_states = ["SP", "RJ", "MG", "PR", "RS", "BA", "SC", "GO", "DF", "PE"]

    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    os.makedirs(DATA_DIR, exist_ok=True)

    # Phase 1: Scrape
    print("=" * 50)
    print("PHASE 1: FEED INTAKE")
    print("=" * 50)

    print("\n[F-101a] Mega Leiloes...")
    mega_raw = scrape_mega(mega_pages)
    print(f"  -> {len(mega_raw)} listings")

    print("\n[F-101b] SuperBid...")
    superbid_raw = scrape_superbid(superbid_pages)
    print(f"  -> {len(superbid_raw)} listings")

    print("\n[F-102] Caixa Economica...")
    caixa_raw = scrape_caixa(caixa_states, caixa_max_pages)
    print(f"  -> {len(caixa_raw)} listings")

    all_raw = mega_raw + superbid_raw + caixa_raw
    print(f"\nTotal raw: {len(all_raw)} listings")

    # Save raw
    with open(os.path.join(DATA_DIR, f"raw_{timestamp}.json"), "w") as f:
        json.dump(all_raw, f, ensure_ascii=False, indent=2)

    # Phase 2: Normalize
    print("\n" + "=" * 50)
    print("PHASE 2: NORMALIZATION (E-201)")
    print("=" * 50)

    normalized = normalize_batch(all_raw)
    avg_qi = sum(quality_score(r) for r in normalized) / len(normalized) if normalized else 0
    print(f"  Normalized: {len(normalized)} records")
    print(f"  QI (avg data completeness): {avg_qi:.0f}%")

    # Phase 3: Qualify
    print("\n" + "=" * 50)
    print("PHASE 3: QUALIFICATION (I-301)")
    print("=" * 50)

    qualified, rejected = qualify_batch(normalized)
    print(f"  Qualified: {len(qualified)}/{len(normalized)} ({len(qualified)/len(normalized)*100:.0f}%)")
    flip_count = sum(1 for q in qualified if q.get("strategy") == "flip")
    hold_count = sum(1 for q in qualified if q.get("strategy") == "hold")
    print(f"  Strategy: {flip_count} flip | {hold_count} hold")

    # Phase 3.5: Market Comparables Enrichment
    print("\n" + "=" * 50)
    print("PHASE 3.5: MARKET COMPS (E-202)")
    print("=" * 50)

    qualified, comps_count = enrich_with_comps(qualified)
    print(f"  Enriched: {comps_count}/{len(qualified)} deals with comp data")
    with_market = sum(1 for q in qualified if q.get("market_discount_pct") is not None)
    with_ref = sum(1 for q in qualified if q.get("comp_source") == "property_reference")
    print(f"  Property reference: {with_ref} | City comps: {with_market} | No data: {len(qualified) - comps_count}")

    # Phase 3.7: Urban Development Enrichment
    print("\n" + "=" * 50)
    print("PHASE 3.7: URBAN DEVELOPMENT (E-204)")
    print("=" * 50)

    qualified, urban_count = enrich_with_urban(qualified)
    print(f"  Enriched: {urban_count}/{len(qualified)} deals with urban dev zone data")
    inside_count = sum(1 for q in qualified if q.get("urban_dev_inside"))
    nearby_count = sum(1 for q in qualified if q.get("urban_dev_zone") and not q.get("urban_dev_inside"))
    print(f"  Inside zone: {inside_count} | Near zone (<1km): {nearby_count}")

    # Phase 3.8: Market Velocity Enrichment
    print("\n" + "=" * 50)
    print("PHASE 3.8: MARKET VELOCITY (E-205)")
    print("=" * 50)

    qualified, velocity_count = enrich_with_velocity(qualified)
    print(f"  Enriched: {velocity_count}/{len(qualified)} deals with time-to-sell estimates")
    nbhd_match = sum(1 for q in qualified if q.get("velocity_source") == "neighborhood")
    print(f"  Neighborhood match: {nbhd_match} | City average: {velocity_count - nbhd_match}")

    # Phase 3.9: Detail Page Scraping (Layer B)
    print("\n" + "=" * 50)
    print("PHASE 3.9: DETAIL PAGES (Layer B)")
    print("=" * 50)

    qualified, detail_count = enrich_with_details(qualified, delay=1.5)
    print(f"  Enriched: {detail_count}/{len(qualified)} deals with detail page data")
    with_seller = sum(1 for q in qualified if q.get("seller"))
    with_condition = sum(1 for q in qualified if q.get("condition_flags"))
    with_desc = sum(1 for q in qualified if q.get("description"))
    print(f"  Seller: {with_seller} | Condition: {with_condition} | Description: {with_desc}")

    # Phase 3.95: Auction Rules + True Cost (E-206)
    print("\n" + "=" * 50)
    print("PHASE 3.95: AUCTION RULES + TRUE COST (E-206)")
    print("=" * 50)

    qualified, rules_count = enrich_with_rules(qualified)
    print(f"  Enriched: {rules_count}/{len(qualified)} deals with rules + true cost")
    avg_extra = sum(q.get("extra_cost_pct", 0) for q in qualified) / len(qualified) if qualified else 0
    print(f"  Avg extra cost over bid: {avg_extra:.1f}%")

    # Phase 4: Score
    print("\n" + "=" * 50)
    print("PHASE 4: SCORING (I-302/I-303)")
    print("=" * 50)

    scored = score_batch(qualified)
    best = sum(1 for r in scored if r["deal_class"] == "best")
    flip = sum(1 for r in scored if r["deal_class"] == "flip")
    hold = sum(1 for r in scored if r["deal_class"] == "hold")
    watch = sum(1 for r in scored if r["deal_class"] == "watch")
    avg_spread = sum(r["spread_score"] for r in scored) / len(scored) if scored else 0
    avg_hold = sum(r["hold_value_score"] for r in scored) / len(scored) if scored else 0

    print(f"  Scored: {len(scored)} assets")
    print(f"  Avg spread: {avg_spread:.0f} | Avg hold value: {avg_hold:.0f}")
    print(f"  Best: {best} | Flip: {flip} | Hold: {hold} | Watch: {watch}")

    # Phase 5: Investment Thesis
    print("\n" + "=" * 50)
    print("PHASE 5: DEAL THESIS GENERATION")
    print("=" * 50)

    scored, thesis_count = enrich_with_thesis(scored)
    buy_recs = sum(1 for r in scored if "COMPRAR" in (r.get("thesis", {}).get("recommendation", "")))
    watch_recs = sum(1 for r in scored if "OBSERVAR" in (r.get("thesis", {}).get("recommendation", "")))
    print(f"  Generated: {thesis_count} thesis narratives")
    print(f"  Recommendations: {buy_recs} COMPRAR | {watch_recs} OBSERVAR")

    # Save results
    output_file = os.path.join(DATA_DIR, f"scored_{timestamp}.json")
    with open(output_file, "w") as f:
        json.dump(scored, f, ensure_ascii=False, indent=2)

    # Also save latest for dashboard
    latest_file = os.path.join(DATA_DIR, "latest.json")
    with open(latest_file, "w") as f:
        json.dump(scored, f, ensure_ascii=False, indent=2)

    print(f"\n{'=' * 50}")
    print(f"PIPELINE COMPLETE")
    print(f"{'=' * 50}")
    print(f"Output: {output_file}")
    print(f"Latest: {latest_file}")
    print(f"Total processed: {len(all_raw)} raw -> {len(normalized)} normalized -> {len(qualified)} qualified -> {len(scored)} scored")

    return scored


if __name__ == "__main__":
    results = run()
