"""E-206: Auction Rules Engine — static ruleset (Layer A) + per-listing edital (Layer B).

Layer A: Given auction_type + source + praca, returns the legal rules that apply.
Layer B: Enriches with extracted edital details (commission, payment, deadlines).

Three legal regimes in Brazilian real estate auctions:
  1. Judicial (CPC Art. 879-903) — court-ordered
  2. Extrajudicial (Lei 9.514/97) — bank foreclosure (alienacao fiduciaria)
  3. Direct bank sale — commercial contract, no auction law
"""


# --- Layer A: Static Rules ---

RULES_JUDICIAL = {
    "regime": "judicial",
    "law": "CPC Art. 879-903",
    "min_bid_1a": "Valor de avaliacao (appraised value)",
    "min_bid_2a": "50% do valor de avaliacao (nao pode ser preco vil)",
    "min_bid_3a": "Definido pelo juiz, geralmente 40-50%",
    "comissao_leiloeiro_pct": 5.0,
    "comissao_payer": "buyer",
    "itbi_pct": 3.0,
    "cartorio_pct": 1.0,
    "payment_terms": "A vista em 24h ou parcelamento definido no edital (30% entrada + parcelas)",
    "challenge_window": "Embargos a arrematacao: ate a assinatura do auto de arrematacao",
    "eviction_process": "Imissao na posse via mandado judicial (3-12 meses se ocupado)",
    "debt_liability": "Comprador assume IPTU e condominio em atraso (sub-rogacao)",
    "title_transfer": "Carta de arrematacao expedida pelo juiz (substitui escritura)",
    "risks": [
        "Embargos do devedor podem anular o leilao",
        "Debitos condominiais e IPTU transferem ao comprador",
        "Imovel pode estar ocupado (custo e tempo de desocupacao)",
        "Direitos sobre imovel (propriedade parcial) reduz valor",
        "Processo judicial pode ter outras penhoras/gravames",
    ],
    "advantages": [
        "Maiores descontos (especialmente em 2a/3a praca)",
        "Carta de arrematacao tem forca de escritura publica",
        "Juiz pode determinar desocupacao compulsoria",
    ],
}

RULES_EXTRAJUDICIAL = {
    "regime": "extrajudicial",
    "law": "Lei 9.514/97 (Alienacao Fiduciaria)",
    "min_bid_1a": "Valor da divida (saldo devedor + encargos)",
    "min_bid_2a": "Valor de avaliacao do imovel",
    "min_bid_3a": None,
    "comissao_leiloeiro_pct": 5.0,
    "comissao_payer": "buyer",
    "itbi_pct": 3.0,
    "cartorio_pct": 1.0,
    "payment_terms": "Definido no edital, geralmente a vista ou 30% + parcelas",
    "challenge_window": "Devedor pode purgar a mora ate o 2o leilao (pagar divida integral)",
    "eviction_process": "Notificacao extrajudicial + acao de reintegracao de posse (3-8 meses)",
    "debt_liability": "Banco geralmente quita debitos anteriores (verificar edital)",
    "title_transfer": "Escritura publica de compra e venda (processo padrao)",
    "risks": [
        "Devedor pode purgar a mora e cancelar o leilao",
        "Questionamento judicial da consolidacao da propriedade",
        "Imovel pode estar ocupado pelo devedor",
        "Debitos de condominio podem ou nao ser quitados (depende do edital)",
    ],
    "advantages": [
        "Titulo mais limpo (propriedade fiduciaria ja consolidada no banco)",
        "Processo mais rapido que judicial",
        "Banco tem interesse em vender rapido (menor burocracia)",
    ],
}

RULES_DIRECT_SALE = {
    "regime": "direct_sale",
    "law": "Contrato particular de compra e venda (Codigo Civil)",
    "min_bid_1a": "Preco fixo definido pelo banco",
    "min_bid_2a": None,
    "min_bid_3a": None,
    "comissao_leiloeiro_pct": 0.0,
    "comissao_payer": None,
    "itbi_pct": 3.0,
    "cartorio_pct": 1.0,
    "payment_terms": "A vista ou financiamento bancario (Caixa aceita FGTS)",
    "challenge_window": "Nenhum (compra direta, sem leilao)",
    "eviction_process": "Acao de reintegracao de posse se ocupado (6-18 meses)",
    "debt_liability": "Banco geralmente entrega imovel livre de debitos",
    "title_transfer": "Escritura publica + registro no cartorio (processo padrao)",
    "risks": [
        "Imovel pode estar ocupado (desocupacao por conta do comprador)",
        "Condicao do imovel pode ser precaria (sem vistoria previa em alguns casos)",
        "Processo de financiamento pode ser demorado",
    ],
    "advantages": [
        "Menor risco juridico (compra direta do proprietario/banco)",
        "Possibilidade de financiamento e uso de FGTS",
        "Sem comissao de leiloeiro",
        "Titulo limpo na maioria dos casos",
        "Desconto ja aplicado no preco de venda",
    ],
}

RULES_BIDDING = {
    "regime": "bidding",
    "law": "Licitacao publica (Lei 8.666 ou edital proprio do banco)",
    "min_bid_1a": "Valor minimo definido no edital",
    "min_bid_2a": None,
    "min_bid_3a": None,
    "comissao_leiloeiro_pct": 0.0,
    "comissao_payer": None,
    "itbi_pct": 3.0,
    "cartorio_pct": 1.0,
    "payment_terms": "Definido no edital (geralmente a vista)",
    "challenge_window": "Prazo de recurso do edital (geralmente 5 dias uteis)",
    "eviction_process": "Acao de reintegracao de posse se ocupado",
    "debt_liability": "Definido no edital",
    "title_transfer": "Escritura publica apos homologacao",
    "risks": [
        "Concorrencia pode elevar preco acima do mercado",
        "Processo burocratico (documentacao exigida no edital)",
    ],
    "advantages": [
        "Transparencia no processo",
        "Sem comissao de leiloeiro",
    ],
}

# Source-specific adjustments
SOURCE_NOTES = {
    "caixa": {
        "financing": "Caixa oferece financiamento proprio com uso de FGTS",
        "condition_policy": "Imovel vendido no estado em que se encontra (sem garantia de condicao)",
        "visit_policy": "Visita externa permitida; interna depende da ocupacao",
        "documentation": "Edital disponivel no site venda-imoveis.caixa.gov.br",
        "typical_discount": "10-50% abaixo do valor de avaliacao",
    },
    "banco_do_brasil": {
        "financing": "Financiamento disponivel via BB",
        "condition_policy": "Venda no estado, sem garantia",
        "visit_policy": "Verificar no edital",
        "typical_discount": "10-40%",
    },
    "itau": {
        "financing": "Financiamento via Itau para imoveis selecionados",
        "condition_policy": "Venda no estado",
        "visit_policy": "Verificar no edital",
        "typical_discount": "15-35%",
    },
    "santander": {
        "financing": "Financiamento disponivel",
        "condition_policy": "Venda no estado",
        "visit_policy": "Verificar no edital",
        "typical_discount": "10-30%",
    },
    "mega_leiloes": {
        "financing": "Depende do edital de cada leilao",
        "condition_policy": "Verificar edital e matricula do imovel",
        "visit_policy": "Geralmente permitida visita externa",
        "auctioneer": "Mega Leiloes Leiloeiro Oficial",
        "typical_discount": "20-60% em 2a/3a praca",
    },
    "superbid": {
        "financing": "Depende do edital",
        "condition_policy": "Verificar edital",
        "visit_policy": "Verificar edital",
        "auctioneer": "SuperBid Exchange",
        "typical_discount": "15-50%",
    },
}

# ITBI rates by major city (varies by municipality)
ITBI_RATES = {
    "SAO PAULO": 3.0,
    "RIO DE JANEIRO": 3.0,
    "BELO HORIZONTE": 3.0,
    "CURITIBA": 2.7,
    "PORTO ALEGRE": 3.0,
    "SALVADOR": 3.0,
    "BRASILIA": 3.0,
    "RECIFE": 3.0,
    "GOIANIA": 3.0,
    "FLORIANOPOLIS": 2.0,
    "CAMPINAS": 3.0,
    "GUARULHOS": 2.0,
}
DEFAULT_ITBI = 3.0


def get_rules(auction_type, source=None):
    """Layer A: Return static rules for an auction type."""
    rules_map = {
        "judicial": RULES_JUDICIAL,
        "extrajudicial": RULES_EXTRAJUDICIAL,
        "direct_sale": RULES_DIRECT_SALE,
        "bidding": RULES_BIDDING,
        "auction": RULES_JUDICIAL,  # generic "auction" defaults to judicial
    }
    rules = dict(rules_map.get(auction_type, RULES_JUDICIAL))

    if source and source in SOURCE_NOTES:
        rules["source_notes"] = SOURCE_NOTES[source]

    return rules


def get_itbi_rate(city):
    if not city:
        return DEFAULT_ITBI
    import unicodedata
    normalized = unicodedata.normalize("NFKD", city.upper())
    clean = "".join(c for c in normalized if not unicodedata.combining(c))
    return ITBI_RATES.get(clean, DEFAULT_ITBI)


# --- True Cost Calculator ---

def calculate_true_cost(listing):
    """Calculate total acquisition cost beyond the bid price.

    Returns dict with breakdown and total.
    """
    price = listing.get("price_brl")
    if not price or price <= 0:
        return None

    auction_type = listing.get("auction_type", "unknown")
    source = listing.get("source", "")
    city = listing.get("city", "")

    rules = get_rules(auction_type, source)

    # Commission
    comissao_pct = rules.get("comissao_leiloeiro_pct", 0)
    # Layer B override: if edital specifies different commission
    edital_comissao = listing.get("edital_comissao_pct")
    if edital_comissao is not None:
        comissao_pct = edital_comissao
    comissao_brl = price * (comissao_pct / 100)

    # ITBI
    itbi_pct = get_itbi_rate(city)
    itbi_brl = price * (itbi_pct / 100)

    # Cartorio (registry)
    cartorio_pct = rules.get("cartorio_pct", 1.0)
    cartorio_brl = price * (cartorio_pct / 100)

    # Estimated arrears (IPTU + condominio) — heuristic
    arrears_brl = 0
    if auction_type in ("judicial", "auction"):
        # Judicial: buyer typically inherits arrears. Estimate 1-2% of price
        arrears_brl = price * 0.015
    elif auction_type == "extrajudicial":
        # Extrajudicial: depends on edital, estimate 0.5%
        arrears_brl = price * 0.005

    # Eviction cost estimate (if occupied)
    eviction_brl = 0
    occupancy = listing.get("occupancy", "unknown")
    if occupancy == "occupied":
        eviction_brl = 8000  # legal fees + officer + locksmith avg

    # Total
    total_extra = comissao_brl + itbi_brl + cartorio_brl + arrears_brl + eviction_brl
    total_cost = price + total_extra

    return {
        "bid_price": price,
        "comissao_pct": comissao_pct,
        "comissao_brl": round(comissao_brl, 2),
        "itbi_pct": itbi_pct,
        "itbi_brl": round(itbi_brl, 2),
        "cartorio_pct": cartorio_pct,
        "cartorio_brl": round(cartorio_brl, 2),
        "arrears_est_brl": round(arrears_brl, 2),
        "eviction_est_brl": round(eviction_brl, 2),
        "total_extra_cost": round(total_extra, 2),
        "total_acquisition_cost": round(total_cost, 2),
        "extra_cost_pct": round((total_extra / price) * 100, 1),
    }


def enrich_with_rules(listings):
    """Add auction rules + true cost to each listing."""
    enriched_count = 0
    for listing in listings:
        auction_type = listing.get("auction_type", "unknown")
        source = listing.get("source", "")

        # Attach rules summary
        rules = get_rules(auction_type, source)
        listing["auction_regime"] = rules["regime"]
        listing["auction_law"] = rules["law"]
        listing["payment_terms"] = rules["payment_terms"]
        listing["challenge_window"] = rules["challenge_window"]
        listing["eviction_process"] = rules["eviction_process"]
        listing["debt_liability"] = rules["debt_liability"]
        listing["title_transfer"] = rules["title_transfer"]
        listing["auction_risks"] = rules["risks"]
        listing["auction_advantages"] = rules["advantages"]

        # Source-specific notes
        if source in SOURCE_NOTES:
            notes = SOURCE_NOTES[source]
            listing["financing_available"] = notes.get("financing", "")
            listing["condition_policy"] = notes.get("condition_policy", "")
            listing["visit_policy"] = notes.get("visit_policy", "")

        # True cost
        cost = calculate_true_cost(listing)
        if cost:
            listing["true_cost"] = cost
            listing["total_acquisition_cost"] = cost["total_acquisition_cost"]
            listing["extra_cost_pct"] = cost["extra_cost_pct"]
            enriched_count += 1

    return listings, enriched_count
