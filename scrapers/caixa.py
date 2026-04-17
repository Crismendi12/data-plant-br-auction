"""F-102: Caixa Economica Federal scraper — 2-step AJAX flow.

Step 1: POST to carregaPesquisaImoveis.asp with hdn_estado/hdn_cidade
        -> returns hidden inputs with pipe-separated property IDs per page
Step 2: POST to carregaListaImoveis.asp with hdnImov=<ids>
        -> returns HTML cards with property details
"""
import requests
from bs4 import BeautifulSoup
import json
import re
import sys
import time

BASE_URL = "https://venda-imoveis.caixa.gov.br/sistema"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
    "Referer": "https://venda-imoveis.caixa.gov.br/sistema/busca-imovel.asp",
    "Content-Type": "application/x-www-form-urlencoded",
}


def parse_price(text):
    if not text:
        return None
    cleaned = re.sub(r"[^\d,.]", "", str(text))
    if not cleaned:
        return None
    cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def get_property_ids(state, city=""):
    """Step 1: Get all property ID pages for a state/city."""
    resp = requests.post(
        f"{BASE_URL}/carregaPesquisaImoveis.asp",
        data={
            "hdn_estado": state,
            "hdn_cidade": city,
            "hdn_tp_imovel": "",
            "hdn_tp_venda": "0",
            "hdnorigem": "buscaimovel",
            "hdnPagNum": "1",
        },
        headers=HEADERS,
        timeout=30,
    )
    if resp.status_code != 200 or not resp.text:
        return [], 0

    soup = BeautifulSoup(resp.text, "html.parser")

    # Extract total count
    qty_input = soup.find("input", {"name": "hdnQtdRegistros"})
    total = int(qty_input["value"]) if qty_input and qty_input.get("value") else 0

    # Extract property ID pages (hdnImov1, hdnImov2, ...)
    pages = []
    for inp in soup.find_all("input", {"name": re.compile(r"hdnImov\d+")}):
        val = inp.get("value", "")
        if val:
            pages.append(val)

    return pages, total


def get_listings_page(ids_string):
    """Step 2: Get HTML property cards for a page of IDs."""
    resp = requests.post(
        f"{BASE_URL}/carregaListaImoveis.asp",
        data={"hdnImov": ids_string},
        headers=HEADERS,
        timeout=30,
    )
    if resp.status_code != 200 or not resp.text:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    listings = []

    for card in soup.find_all("li", class_="group-block-item"):
        try:
            listing = parse_card(card)
            if listing:
                listings.append(listing)
        except Exception:
            continue

    return listings


def parse_card(card):
    """Parse a single property card HTML into a listing dict.

    Card structure:
    - Header (0.80em font): "CITY - NEIGHBORHOOD | R$ PRICE"
    - Detail (0.75em font): "Type - Area, rooms - Modality\\nAddress..."
    - Modality (14pt): "Leilão Único" / "Venda Direta" / "Licitação Aberta"
    """
    card_html = str(card)

    # Two 0.80em font tags: first = "CITY - NEIGHBORHOOD | R$ PRICE", second may be "Valor de avaliação..."
    header_fonts = card.find_all("font", style=re.compile(r"0\.80em"))
    header_texts = [f.get_text(strip=True) for f in header_fonts]

    city = ""
    neighborhood = ""
    price = None
    reference_value = None
    discount_pct = None

    for ht in header_texts:
        # Pattern 3: "Valor de avaliação: R$ X Valor mínimo de venda: R$ Y (desconto de Z%)"
        eval_match = re.search(r"Valor de avalia[çc][ãa]o:\s*R\$\s*([\d.,]+)", ht)
        min_match = re.search(r"Valor m[ií]nimo[^:]*:\s*R\$\s*([\d.,]+)", ht)
        disc_match = re.search(r"desconto de\s*([\d.,]+)%", ht)
        if eval_match:
            reference_value = parse_price(eval_match.group(1))
        if min_match:
            price = parse_price(min_match.group(1))
        if disc_match:
            discount_pct = float(disc_match.group(1).replace(",", "."))

        # Pattern 1: "CITY - NEIGHBORHOOD | R$ PRICE"
        if "|" in ht and not eval_match:
            loc_part, price_part = ht.split("|", 1)
            price = parse_price(price_part)
            loc_parts = [p.strip() for p in loc_part.strip().split(" - ")]
            if len(loc_parts) >= 2:
                city = loc_parts[0]
                neighborhood = loc_parts[1]
            elif loc_parts:
                city = loc_parts[0]

        # Pattern 2: "CITY - NEIGHBORHOOD" (no price, no eval)
        elif not eval_match and not min_match and " - " in ht:
            loc_parts = [p.strip() for p in ht.split(" - ")]
            if len(loc_parts) >= 2:
                city = loc_parts[0]
                neighborhood = loc_parts[1]
            elif loc_parts:
                city = loc_parts[0]

    # Detail line: "Apartamento - 79,33 m2, 2 quarto(s), 1 vaga(s) - Leilão SFI..."
    detail_match = re.search(r'font-size:0\.75em[^>]*>\s*([^<]+)', card_html)
    detail_text = detail_match.group(1).strip() if detail_match else ""
    detail_lower = detail_text.lower()

    # Property type from detail
    prop_type = ""
    if "apartamento" in detail_lower:
        prop_type = "apartment"
    elif "casa" in detail_lower:
        prop_type = "house"
    elif "terreno" in detail_lower:
        prop_type = "land"
    elif any(x in detail_lower for x in ["comercial", "sala", "loja", "galpão", "galpao"]):
        prop_type = "commercial"

    # Area from detail
    area = None
    area_match = re.search(r"([\d.,]+)\s*m2", detail_text)
    if area_match:
        area = float(area_match.group(1).replace(",", "."))

    # Modality from header span (14pt font)
    modality = ""
    mod_match = re.search(r'14pt[^>]*>\s*<strong>([^<]+)', card_html)
    if mod_match:
        modality = mod_match.group(1).strip()

    # Auction type
    auction_type = "direct_sale"
    mod_lower = modality.lower() + " " + detail_lower
    if "leilão" in mod_lower or "leilao" in mod_lower:
        auction_type = "auction"
    elif "licitação" in mod_lower or "licitacao" in mod_lower:
        auction_type = "bidding"
    elif "venda direta" in mod_lower or "venda online" in mod_lower:
        auction_type = "direct_sale"

    # Property ID for URL
    onclick_match = re.search(r"detalhe_imovel\((\d+)\)", card_html)
    prop_id = onclick_match.group(1) if onclick_match else ""
    url = f"https://venda-imoveis.caixa.gov.br/sistema/detalhe-imovel.asp?hdnimovel={prop_id}" if prop_id else ""

    # Address from detail block (after the main detail line)
    address = ""
    addr_fonts = card.find_all("font", style=re.compile(r"0\.75em"))
    if addr_fonts:
        full_text = addr_fonts[0].get_text("\n", strip=True)
        lines = [l.strip() for l in full_text.split("\n")]
        for line in lines:
            if re.match(r"^[A-Z]{2,}", line) and "," in line and "Número" not in line and "Despesas" not in line:
                address = line.rstrip(",").strip()
                break

    if not price and not prop_id:
        return None

    location_parts = [p for p in [neighborhood, city] if p]
    area_str = f"{area}m2" if area else ""
    title_parts = [p for p in [prop_type.capitalize() if prop_type else "Imovel", area_str, neighborhood or city] if p]

    image_url = f"https://venda-imoveis.caixa.gov.br/fotos/F{prop_id}21.jpg" if prop_id else ""

    return {
        "title": " - ".join(title_parts),
        "price_brl": price,
        "location": ", ".join(location_parts),
        "area_sqm": area,
        "url": url,
        "auction_date": "",
        "auction_type": auction_type,
        "praca": None,
        "modality": modality,
        "address": address,
        "reference_value": reference_value,
        "discount_pct": discount_pct,
        "image_url": image_url,
        "source": "caixa",
        "source_type": "bank",
        "property_type": prop_type,
    }


def scrape_state(state, max_pages=10):
    """Scrape all properties for a given state."""
    pages, total = get_property_ids(state)
    if not pages:
        return []

    print(f"  Caixa {state}: {total} properties across {len(pages)} pages", file=sys.stderr)

    listings = []
    for i, ids in enumerate(pages[:max_pages]):
        page_listings = get_listings_page(ids)
        # Inject state into each listing (Caixa doesn't include it in the HTML)
        for listing in page_listings:
            listing["state"] = state
        listings.extend(page_listings)
        if i < len(pages) - 1:
            time.sleep(0.5)

    return listings


def scrape_all(states=None, max_pages_per_state=10):
    if states is None:
        states = ["SP", "RJ", "MG", "PR", "RS", "BA", "SC", "GO", "DF", "PE"]
    all_listings = []
    for state in states:
        print(f"  Scraping Caixa {state}...", file=sys.stderr)
        try:
            state_listings = scrape_state(state, max_pages_per_state)
            all_listings.extend(state_listings)
            print(f"    -> {len(state_listings)} listings", file=sys.stderr)
        except Exception as e:
            print(f"    Error: {e}", file=sys.stderr)
        time.sleep(1)
    return all_listings


if __name__ == "__main__":
    states = sys.argv[1].split(",") if len(sys.argv) > 1 else ["SP", "RJ", "MG"]
    max_pages = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    results = scrape_all(states, max_pages)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\nTotal: {len(results)} listings scraped", file=sys.stderr)
