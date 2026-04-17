"""Deal Thesis Generator — explains WHY each deal is good (or not).

Reads all enrichment layers and produces a structured investment thesis:
  - Headline (one-line verdict)
  - Strengths (bullet points)
  - Risks (bullet points)
  - True cost breakdown (narrative)
  - Recommendation (buy/watch/skip)
"""


def generate_thesis(listing):
    """Generate investment thesis for a single listing."""
    thesis = {
        "headline": "",
        "strengths": [],
        "risks": [],
        "cost_narrative": "",
        "recommendation": "",
        "confidence": "",
    }

    price = listing.get("price_brl", 0) or 0
    spread = listing.get("spread_score", 0)
    legal = listing.get("legal_score", 0)
    hold = listing.get("hold_value_score", 0)
    combined = listing.get("combined_score", 0)
    deal_class = listing.get("deal_class", "watch")
    auction_type = listing.get("auction_type", "unknown")
    regime = listing.get("auction_regime", "")
    true_cost = listing.get("true_cost", {})
    condition = listing.get("condition_rating", 3)
    occupancy = listing.get("occupancy", "unknown")
    flags = listing.get("condition_flags", [])
    seller = listing.get("seller", "")
    city = listing.get("city", "")
    state = listing.get("state", "")
    neighborhood = listing.get("neighborhood", "")
    area = listing.get("area_sqm", 0) or 0

    # --- Headline ---
    discount_pct = listing.get("discount_pct") or listing.get("market_discount_pct") or 0
    extra_cost_pct = listing.get("extra_cost_pct", 0)
    real_discount = max(0, discount_pct - extra_cost_pct)

    if deal_class == "best":
        thesis["headline"] = f"Oportunidade excepcional: {real_discount:.0f}% desconto real apos custos"
    elif deal_class == "flip":
        thesis["headline"] = f"Flip rapido: {real_discount:.0f}% margem liquida estimada"
    elif deal_class == "hold":
        thesis["headline"] = f"Ativo de renda: potencial de valorizacao em {city or state}"
    else:
        thesis["headline"] = f"Em observacao: avaliar riscos antes de agir"

    # --- Strengths ---

    # Price / spread
    if discount_pct > 40:
        thesis["strengths"].append(f"Desconto de {discount_pct:.0f}% sobre valor de mercado")
    elif discount_pct > 20:
        thesis["strengths"].append(f"Preco {discount_pct:.0f}% abaixo do mercado")

    if price and area and area > 0:
        psqm = price / area
        if psqm < 2000:
            thesis["strengths"].append(f"R${psqm:,.0f}/m2 — muito abaixo da media regional")
        elif psqm < 4000:
            thesis["strengths"].append(f"R${psqm:,.0f}/m2 — preco competitivo para a regiao")

    # Legal
    legal_flag = listing.get("legal_flag", "")
    if legal_flag == "full_ownership":
        thesis["strengths"].append("Propriedade plena (sem fracao ideal ou direitos parciais)")
    if occupancy == "vacant":
        thesis["strengths"].append("Imovel desocupado — posse imediata, sem custo de desocupacao")

    # Auction regime
    if regime == "direct_sale":
        thesis["strengths"].append("Venda direta do banco — menor risco juridico, sem leiloeiro")
    elif regime == "extrajudicial":
        thesis["strengths"].append("Leilao extrajudicial (Lei 9.514) — titulo mais limpo que judicial")

    # Financing
    financing = listing.get("financing_available", "")
    if financing and ("financiamento" in financing.lower() or "fgts" in financing.lower()):
        thesis["strengths"].append("Financiamento disponivel" + (" com FGTS" if listing.get("fgts_eligible") else ""))

    # Location
    urban_boost = listing.get("urban_dev_boost", 0)
    if urban_boost > 0:
        zone = listing.get("urban_dev_zone", "zona de transformacao")
        thesis["strengths"].append(f"Dentro de {zone} (Plano Diretor) — potencial de valorizacao acelerada")

    velocity_months = listing.get("est_months_to_sell")
    if velocity_months and velocity_months <= 5:
        thesis["strengths"].append(f"Alta liquidez: imoveis no bairro vendem em ~{velocity_months} meses")

    # Condition
    if "bom_estado" in flags or "novo" in flags:
        thesis["strengths"].append("Bom estado de conservacao (sem necessidade de reforma)")
    if condition >= 4:
        thesis["strengths"].append(f"Condicao do imovel: {condition}/5")

    # Praca advantage
    praca = listing.get("praca")
    if praca and praca >= 2:
        thesis["strengths"].append(f"{praca}a praca — lance minimo reduzido (maior margem de desconto)")

    # --- Risks ---

    if occupancy == "occupied":
        eviction = listing.get("eviction_process", "")
        thesis["risks"].append(f"Imovel OCUPADO — necessaria desocupacao ({eviction or '3-18 meses'})")

    if legal_flag == "partial_rights":
        thesis["risks"].append("Direitos sobre imovel (propriedade parcial) — risco de disputa")
    elif legal_flag == "fractional":
        thesis["risks"].append("Fracao ideal — propriedade compartilhada, complexidade alta")

    if "avariado" in flags or "necessita_reforma" in flags:
        thesis["risks"].append("Imovel pode necessitar reforma (custo adicional nao computado)")

    if "sem_vistoria" in flags:
        thesis["risks"].append("Sem vistoria interna — condicao real desconhecida")

    if "nao_averbado" in flags:
        thesis["risks"].append("Averbacao pendente — custo extra para regularizacao")

    challenge = listing.get("challenge_window", "")
    if regime == "judicial" and challenge:
        thesis["risks"].append(f"Risco de impugnacao: {challenge}")

    if regime == "extrajudicial":
        thesis["risks"].append("Devedor pode purgar a mora e cancelar o leilao antes da arrematacao")

    debt = listing.get("debt_liability", "")
    if "assume" in debt.lower() or "comprador" in debt.lower():
        thesis["risks"].append(f"Debitos: {debt}")

    if condition <= 2:
        thesis["risks"].append(f"Condicao do imovel: {condition}/5 — avaliar custo de recuperacao")

    # --- Cost Narrative ---
    if true_cost:
        tc = true_cost
        parts = [f"Lance: R${tc['bid_price']:,.0f}"]
        if tc.get("comissao_brl", 0) > 0:
            parts.append(f"Comissao leiloeiro ({tc['comissao_pct']}%): R${tc['comissao_brl']:,.0f}")
        parts.append(f"ITBI ({tc['itbi_pct']}%): R${tc['itbi_brl']:,.0f}")
        parts.append(f"Cartorio ({tc['cartorio_pct']}%): R${tc['cartorio_brl']:,.0f}")
        if tc.get("arrears_est_brl", 0) > 0:
            parts.append(f"Debitos estimados: R${tc['arrears_est_brl']:,.0f}")
        if tc.get("eviction_est_brl", 0) > 0:
            parts.append(f"Custo desocupacao est.: R${tc['eviction_est_brl']:,.0f}")
        parts.append(f"TOTAL AQUISICAO: R${tc['total_acquisition_cost']:,.0f} (+{tc['extra_cost_pct']}%)")
        thesis["cost_narrative"] = " | ".join(parts)

    # --- Recommendation ---
    if deal_class == "best" and legal >= 60:
        thesis["recommendation"] = "COMPRAR — oportunidade rara, agir rapido"
        thesis["confidence"] = "alta" if spread >= 75 and legal >= 70 else "media"
    elif deal_class == "flip" and occupancy != "occupied":
        thesis["recommendation"] = "COMPRAR PARA FLIP — margem boa, liquidez favoravel"
        thesis["confidence"] = "media"
    elif deal_class == "flip" and occupancy == "occupied":
        thesis["recommendation"] = "AVALIAR — boa margem mas imovel ocupado (custo/tempo de desocupacao)"
        thesis["confidence"] = "baixa"
    elif deal_class == "hold":
        thesis["recommendation"] = "COMPRAR PARA RENDA — bom ativo de longo prazo"
        thesis["confidence"] = "media" if legal >= 55 else "baixa"
    else:
        thesis["recommendation"] = "OBSERVAR — monitorar evolucao do preco e condicoes"
        thesis["confidence"] = "baixa"

    # Add who you're buying from
    if seller:
        thesis["seller_context"] = f"Vendedor: {seller}"
        if "caixa" in seller.lower():
            thesis["seller_context"] += " (banco publico federal — processo mais transparente)"
        elif any(b in seller.lower() for b in ["itau", "bradesco", "santander", "bb", "banco do brasil"]):
            thesis["seller_context"] += " (banco privado — verificar condicoes do edital)"

    return thesis


def enrich_with_thesis(listings):
    """Add investment thesis to each scored listing."""
    count = 0
    for listing in listings:
        listing["thesis"] = generate_thesis(listing)
        count += 1
    return listings, count
