"""F-101b: SuperBid scraper — Next.js SPA with __NEXT_DATA__ JSON embedded."""
import requests
from bs4 import BeautifulSoup
import json
import time
import re
import sys

BASE_URL = "https://exchange.superbid.net/categorias/imoveis"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def parse_price(val):
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = re.sub(r"[^\d,.]", "", val)
        if not cleaned:
            return None
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def scrape_page(page_num, page_size=30):
    url = f"{BASE_URL}?pageNumber={page_num}&pageSize={page_size}&orderBy=score:desc"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script:
        return []

    try:
        data = json.loads(script.string)
    except (json.JSONDecodeError, TypeError):
        return []

    listings = []
    props = data.get("props", {}).get("pageProps", {})

    offers = props.get("offersList", {}).get("offers", [])
    if not offers:
        return []

    for item in offers:
        if not isinstance(item, dict):
            continue
        try:
            product = item.get("product", {})
            detail = item.get("offerDetail", {})
            auction = item.get("auction", {})
            location = product.get("location", {})

            # Title from shortDesc: "Casa 140.0 m2, MARACANAÚ / CE"
            short_desc = product.get("shortDesc", "")

            # Price: use initialBidValue (starting bid) as the relevant price
            price = detail.get("initialBidValue") or item.get("price")

            # Area from shortDesc
            area = None
            area_match = re.search(r"([\d.,]+)\s*m2", short_desc)
            if area_match:
                area = float(area_match.group(1).replace(",", "."))

            # Location
            city = location.get("city", "")
            state = location.get("state", "")
            street = location.get("street", "")
            neighborhood = location.get("neighborhood", "")
            loc_parts = [p for p in [street, neighborhood, city, state] if p]

            # Praca from auction
            praca = None
            judicial = product.get("judicial", {})
            if isinstance(judicial, dict):
                praca_val = judicial.get("praca") or auction.get("judicialPraca")
                if praca_val:
                    try:
                        praca = int(praca_val)
                    except (ValueError, TypeError):
                        pass

            # Auction type
            auction_type = "unknown"
            modality = auction.get("modalityDesc", "").lower()
            if "judicial" in modality or "leilão" in modality:
                auction_type = "judicial"
            elif "tomada" in modality or "balcão" in modality:
                auction_type = "extrajudicial"

            # Reference value (appraised market value) — real spread when available
            ref_value = detail.get("referenceValue")
            discount_pct = None
            if ref_value and price and ref_value > 0 and parse_price(price):
                p = parse_price(price)
                if p > 0:
                    discount_pct = round((1 - p / ref_value) * 100, 1)

            thumbnail = product.get("thumbnailUrl", "")

            listing = {
                "title": short_desc,
                "price_brl": parse_price(price),
                "location": ", ".join(loc_parts),
                "area_sqm": area,
                "url": f"https://exchange.superbid.net/offer/{item.get('id', '')}",
                "auction_date": item.get("endDate", ""),
                "auction_type": auction_type,
                "praca": praca,
                "reference_value": ref_value if ref_value and ref_value > 0 else None,
                "discount_pct": discount_pct,
                "image_url": thumbnail,
                "source": "superbid",
                "source_type": "auction_house",
            }

            listings.append(listing)
        except Exception:
            continue

    return listings


def scrape_all(max_pages=5):
    all_listings = []
    for page in range(1, max_pages + 1):
        print(f"  Scraping SuperBid page {page}/{max_pages}...", file=sys.stderr)
        try:
            page_listings = scrape_page(page)
            all_listings.extend(page_listings)
            if not page_listings:
                break
            time.sleep(1)
        except Exception as e:
            print(f"  Error on page {page}: {e}", file=sys.stderr)
            break
    return all_listings


if __name__ == "__main__":
    max_pages = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    results = scrape_all(max_pages)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\nTotal: {len(results)} listings scraped", file=sys.stderr)
