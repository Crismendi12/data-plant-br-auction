"""F-101a: Mega Leiloes scraper — server-rendered HTML, paginated."""
import requests
from bs4 import BeautifulSoup
import json
import time
import re
import sys

BASE_URL = "https://www.megaleiloes.com.br/imoveis"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}


def parse_price(text):
    if not text:
        return None
    cleaned = re.sub(r"[^\d,]", "", text.strip())
    if not cleaned:
        return None
    return float(cleaned.replace(",", "."))


def parse_area(text):
    if not text:
        return None
    match = re.search(r"([\d.,]+)\s*m", text)
    if match:
        return float(match.group(1).replace(",", "."))
    return None


def scrape_page(page_num):
    url = f"{BASE_URL}?pagina={page_num}"
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    listings = []
    cards = soup.select(".card-lote, .card-product, [class*='card']")

    if not cards:
        cards = soup.find_all("a", href=re.compile(r"/lote/"))

    for card in cards:
        try:
            listing = {}

            title_el = card.select_one("h2, h3, .card-title, [class*='title']")
            listing["title"] = title_el.get_text(strip=True) if title_el else ""

            price_el = card.select_one("[class*='price'], [class*='valor'], [class*='lance']")
            listing["price_brl"] = parse_price(price_el.get_text()) if price_el else None

            location_el = card.select_one("[class*='location'], [class*='cidade'], [class*='local']")
            listing["location"] = location_el.get_text(strip=True) if location_el else ""

            area_text = card.get_text()
            listing["area_sqm"] = parse_area(area_text)

            link = card.get("href") or ""
            if not link:
                link_el = card.find("a", href=True)
                link = link_el["href"] if link_el else ""
            if link and not link.startswith("http"):
                link = f"https://www.megaleiloes.com.br{link}"
            listing["url"] = link

            date_el = card.select_one("[class*='date'], [class*='data']")
            listing["auction_date"] = date_el.get_text(strip=True) if date_el else ""

            text = card.get_text().lower()
            if "judicial" in text:
                listing["auction_type"] = "judicial"
            elif "extrajudicial" in text:
                listing["auction_type"] = "extrajudicial"
            else:
                listing["auction_type"] = "unknown"

            praca_match = re.search(r"(\d)[ªa]\s*pra[cç]a", text)
            listing["praca"] = int(praca_match.group(1)) if praca_match else None

            listing["source"] = "mega_leiloes"
            listing["source_type"] = "auction_house"

            if listing.get("title") or listing.get("price_brl"):
                listings.append(listing)
        except Exception:
            continue

    return listings


def scrape_all(max_pages=5):
    all_listings = []
    for page in range(1, max_pages + 1):
        print(f"  Scraping Mega Leiloes page {page}/{max_pages}...", file=sys.stderr)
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
