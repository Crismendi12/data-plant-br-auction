"""Layer B: Detail page scraper — extracts condition, seller, edital info.

Runs AFTER qualification (I-301) to only hit detail pages for deals worth investigating.
Extracts: property condition, seller/creditor identity, edital terms, photos, process info.
"""
import requests
from bs4 import BeautifulSoup
import json
import re
import time
import sys

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


# --- Mega Leiloes Detail ---

def scrape_mega_detail(url):
    """Extract detail info from a Mega Leiloes listing page."""
    if not url or "megaleiloes" not in url:
        return {}
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return {}
        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True).lower()
        detail = {}

        # Description / condition
        desc_el = soup.select_one("[class*='descricao'], [class*='description'], .lote-description")
        if desc_el:
            detail["description"] = desc_el.get_text(strip=True)[:1000]

        # Seller / comitente (creditor)
        comitente_match = re.search(r"comitente[:\s]*([^,\n]+)", text)
        if comitente_match:
            detail["seller"] = comitente_match.group(1).strip().title()

        # Leiloeiro (auctioneer)
        leiloeiro_match = re.search(r"leiloeiro[:\s]*([^,\n]+)", text)
        if leiloeiro_match:
            detail["auctioneer"] = leiloeiro_match.group(1).strip().title()

        # Process number (judicial)
        proc_match = re.search(r"processo[:\s]*([\d.\-/]+)", text)
        if proc_match:
            detail["process_number"] = proc_match.group(1)

        # Matricula (property registration)
        mat_match = re.search(r"matr[ií]cula[:\s]*([\d.]+)", text)
        if mat_match:
            detail["matricula"] = mat_match.group(1)

        # Commission from edital text
        com_match = re.search(r"comiss[ãa]o[^%]*?(\d+(?:[.,]\d+)?)\s*%", text)
        if com_match:
            detail["edital_comissao_pct"] = float(com_match.group(1).replace(",", "."))

        # Payment terms from edital
        pagamento_match = re.search(r"pagamento[:\s]*([^.]+\.)", text)
        if pagamento_match:
            detail["edital_payment"] = pagamento_match.group(1).strip()[:300]

        # Condition keywords
        detail["condition_flags"] = extract_condition_flags(text)

        # Photos
        photos = []
        for img in soup.select("img[src*='foto'], img[src*='photo'], img[src*='imagem'], img[data-src]"):
            src = img.get("data-src") or img.get("src") or ""
            if src and "thumb" not in src.lower() and "icon" not in src.lower():
                if not src.startswith("http"):
                    src = f"https://www.megaleiloes.com.br{src}"
                photos.append(src)
        if photos:
            detail["photos"] = photos[:10]

        # Edital PDF link
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "edital" in href.lower() or href.endswith(".pdf"):
                if not href.startswith("http"):
                    href = f"https://www.megaleiloes.com.br{href}"
                detail["edital_url"] = href
                break

        return detail
    except Exception as e:
        print(f"  [Detail] Mega error: {e}", file=sys.stderr)
        return {}


# --- SuperBid Detail ---

def scrape_superbid_detail(url):
    """Extract detail info from a SuperBid listing page."""
    if not url or "superbid" not in url:
        return {}
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        if resp.status_code != 200:
            return {}
        soup = BeautifulSoup(resp.text, "html.parser")
        detail = {}

        # SuperBid embeds data in __NEXT_DATA__
        script = soup.find("script", id="__NEXT_DATA__")
        if script:
            try:
                data = json.loads(script.string)
                props = data.get("props", {}).get("pageProps", {})
                offer = props.get("offer", {})
                product = offer.get("product", {})
                judicial = product.get("judicial", {})
                auction = offer.get("auction", {})

                # Description
                desc = product.get("description", "")
                if desc:
                    detail["description"] = desc[:1000]

                # Seller / creditor
                creditor = judicial.get("creditor") or auction.get("auctioneer", {}).get("name")
                if creditor:
                    detail["seller"] = creditor

                # Debtor
                debtor = judicial.get("debtor")
                if debtor:
                    detail["debtor"] = debtor

                # Process number
                proc = judicial.get("processNumber")
                if proc:
                    detail["process_number"] = proc

                # Court
                court = judicial.get("court") or judicial.get("courtName")
                if court:
                    detail["court"] = court

                # Auctioneer
                auc_info = auction.get("auctioneer", {})
                if auc_info.get("name"):
                    detail["auctioneer"] = auc_info["name"]

                # Commission
                com = offer.get("offerDetail", {}).get("auctioneerCommission")
                if com:
                    detail["edital_comissao_pct"] = float(com)

                # Photos
                images = product.get("images", [])
                if images:
                    detail["photos"] = [img.get("url") or img.get("imageUrl") for img in images[:10] if img.get("url") or img.get("imageUrl")]

                # Edital
                docs = product.get("documents", []) or offer.get("documents", [])
                for doc in docs:
                    name = (doc.get("name") or doc.get("title") or "").lower()
                    if "edital" in name:
                        detail["edital_url"] = doc.get("url")
                        break

            except (json.JSONDecodeError, TypeError):
                pass

        text = soup.get_text(" ", strip=True).lower()
        detail["condition_flags"] = extract_condition_flags(text)

        return detail
    except Exception as e:
        print(f"  [Detail] SuperBid error: {e}", file=sys.stderr)
        return {}


# --- Caixa Detail ---

def scrape_caixa_detail(url):
    """Extract detail info from a Caixa property detail page."""
    if not url or "caixa.gov.br" not in url:
        return {}
    try:
        # Extract property ID
        id_match = re.search(r"hdnimovel=(\d+)", url)
        if not id_match:
            return {}
        prop_id = id_match.group(1)

        resp = requests.get(url, headers={
            **HEADERS,
            "Referer": "https://venda-imoveis.caixa.gov.br/sistema/busca-imovel.asp",
        }, timeout=30)
        if resp.status_code != 200:
            return {}

        soup = BeautifulSoup(resp.text, "html.parser")
        text = soup.get_text(" ", strip=True)
        text_lower = text.lower()
        detail = {}

        # Seller is always Caixa for direct sales
        detail["seller"] = "Caixa Economica Federal"

        # Description (property details section)
        desc_el = soup.select_one("[class*='detalhe'], [class*='descricao']")
        if desc_el:
            detail["description"] = desc_el.get_text(strip=True)[:1000]

        # Rooms, parking, area details from structured fields
        quartos_match = re.search(r"(\d+)\s*quarto", text_lower)
        if quartos_match:
            detail["bedrooms"] = int(quartos_match.group(1))

        vagas_match = re.search(r"(\d+)\s*vaga", text_lower)
        if vagas_match:
            detail["parking"] = int(vagas_match.group(1))

        # Payment / financing info
        if "financiamento" in text_lower or "fgts" in text_lower:
            detail["financing_available"] = True
        if "fgts" in text_lower:
            detail["fgts_eligible"] = True

        # Condition keywords
        detail["condition_flags"] = extract_condition_flags(text_lower)

        # Modality details
        mod_match = re.search(r"modalidade[:\s]*([^,\n]+)", text_lower)
        if mod_match:
            detail["modality_detail"] = mod_match.group(1).strip()

        # Photos (Caixa uses predictable URL pattern)
        photos = []
        for i in range(1, 6):
            photo_url = f"https://venda-imoveis.caixa.gov.br/fotos/F{prop_id}{i:02d}.jpg"
            photos.append(photo_url)
        detail["photos"] = photos

        # Edital PDF
        for a in soup.find_all("a", href=True):
            href = a["href"].lower()
            if "edital" in href or ".pdf" in href:
                full_url = a["href"]
                if not full_url.startswith("http"):
                    full_url = f"https://venda-imoveis.caixa.gov.br{full_url}"
                detail["edital_url"] = full_url
                break

        return detail
    except Exception as e:
        print(f"  [Detail] Caixa error: {e}", file=sys.stderr)
        return {}


# --- Condition Flag Extraction ---

CONDITION_KEYWORDS = {
    "bom_estado": ["bom estado", "bem conservado", "conservado", "otimo estado", "excelente estado"],
    "necessita_reforma": ["necessita reforma", "precisa de reforma", "reformar", "necessidade de reparos"],
    "novo": ["novo", "nunca habitado", "na planta"],
    "avariado": ["avariado", "danificado", "depredado", "vandalizado"],
    "em_construcao": ["em construcao", "em obra", "inacabado", "nao concluido"],
    "ocupado": ["ocupado", "ocupada", "com morador", "inquilino"],
    "desocupado": ["desocupado", "desocupada", "vazio", "livre"],
    "sem_vistoria": ["sem vistoria", "venda no estado", "as is", "sem garantia"],
    "com_mobilia": ["mobiliado", "com mobilia", "mobilia inclusa"],
    "terreno_vazio": ["terreno vazio", "lote vazio", "sem construcao"],
    "condominio": ["condominio", "condomínio", "taxa condominial"],
    "averbado": ["averbado", "averbacao regular"],
    "nao_averbado": ["nao averbado", "sem averbacao", "averbacao pendente"],
}


def extract_condition_flags(text):
    """Extract property condition flags from text."""
    if not text:
        return []
    text = text.lower()
    flags = []
    for flag, keywords in CONDITION_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                flags.append(flag)
                break
    return flags


def infer_condition_rating(flags):
    """Infer a 1-5 condition rating from flags. 5=best."""
    if not flags:
        return 3  # unknown defaults to average

    score = 3.0
    if "novo" in flags:
        score += 2
    if "bom_estado" in flags:
        score += 1
    if "avariado" in flags:
        score -= 2
    if "necessita_reforma" in flags:
        score -= 1
    if "em_construcao" in flags:
        score -= 1
    if "desocupado" in flags:
        score += 0.5
    if "ocupado" in flags:
        score -= 0.5
    if "sem_vistoria" in flags:
        score -= 0.5

    return max(1, min(5, round(score)))


# --- Main Enrichment ---

DETAIL_SCRAPERS = {
    "mega_leiloes": scrape_mega_detail,
    "superbid": scrape_superbid_detail,
    "caixa": scrape_caixa_detail,
}


def enrich_with_details(listings, delay=1.5):
    """Scrape detail pages for qualified listings. Call AFTER qualify_batch."""
    enriched_count = 0
    total = len(listings)

    for i, listing in enumerate(listings):
        source = listing.get("source", "")
        url = listing.get("url", "")
        scraper = DETAIL_SCRAPERS.get(source)

        if not scraper or not url:
            continue

        print(f"  [Detail] {i+1}/{total} — {source}: {url[:60]}...", file=sys.stderr)

        detail = scraper(url)
        if detail:
            # Merge detail fields into listing
            for key, value in detail.items():
                if value:
                    listing[key] = value

            # Infer condition rating
            flags = detail.get("condition_flags", [])
            listing["condition_rating"] = infer_condition_rating(flags)
            enriched_count += 1

        if i < total - 1:
            time.sleep(delay)

    return listings, enriched_count


if __name__ == "__main__":
    data = json.load(sys.stdin)
    results, count = enrich_with_details(data)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\nEnriched: {count}/{len(data)} listings with detail page data", file=sys.stderr)
