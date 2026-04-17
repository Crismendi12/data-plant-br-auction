# Equipment Specifications

## F-101: Auction House Scraper

| Field | Value |
|---|---|
| Tag | F-101 |
| Name | Auction House Scraper |
| Platform | Firecrawl + Python |
| Cost/mo | ~$19 (Firecrawl Pro) |
| Input | HTML pages from Mega Leiloes, Super Bid, Sodre Santoro |
| Output | JSON: price, address, praca round, photos, auction date, auctioneer |
| Capacity | ~500 listings/day across 3 sites |
| Notes | 3a praca listings are highest priority (no minimum floor). Sites may use JavaScript rendering — Firecrawl handles this. Check for anti-bot measures on each site. |

## F-102: Bank Direct Sales Scraper

| Field | Value |
|---|---|
| Tag | F-102 |
| Name | Bank Listings Scraper |
| Platform | Firecrawl + Python |
| Cost/mo | Included in Firecrawl plan |
| Input | HTML pages from Caixa Economica, Banco do Brasil, Itau, Santander |
| Output | JSON: price, address, property type, condition, bank contact |
| Capacity | ~200 listings/day across 4 banks |
| Notes | Caixa has the most volume (largest mortgage portfolio in Brazil). Bank pages tend to be simpler HTML. Some may have structured APIs behind their search pages. |

## F-103: Bankruptcy Filings Monitor

| Field | Value |
|---|---|
| Tag | F-103 |
| Name | Bankruptcy Filings Monitor |
| Platform | Firecrawl + RSS |
| Cost/mo | Included in Firecrawl plan |
| Input | Diario Oficial publications, local news RSS feeds |
| Output | JSON: court order reference, property details, deadlines, judge/court |
| Capacity | ~50 filings/week |
| Notes | Diario Oficial is the hardest to parse — PDFs with inconsistent formatting. Local news is supplementary signal. May need NLP extraction for unstructured court documents. |

## E-201: Property Data Normalizer

| Field | Value |
|---|---|
| Tag | E-201 |
| Name | Property Data Normalizer |
| Platform | Python script (self-hosted) |
| Cost/mo | Free |
| Input | Raw JSON from F-101, F-102, F-103 (3 different schemas) |
| Output | Unified JSON: id, source, address, city, state, price_brl, area_sqm, property_type, asset_class, praca, auction_date, url |
| Capacity | ~750 records/day |
| Notes | Address normalization is critical — Brazilian addresses have multiple formats (CEP, bairro, logradouro). Consider using a geocoding API (Google Maps or OpenStreetMap) for standardization. |

## E-202: Market Comparables

| Field | Value |
|---|---|
| Tag | E-202 |
| Name | Market Comparables Lookup |
| Platform | QuintoAndar API / Agent site scraping |
| Cost/mo | TBD — check QuintoAndar API pricing or trial access |
| Input | Normalized property address + type |
| Output | JSON: avg_price_sqm, days_on_market, price_trend_12m, comparable_listings[] |
| Capacity | ~100 lookups/day (rate-limited) |
| Notes | QuintoAndar is the #1 priority. If no API, scrape their search results. Fallback: ZAP Imoveis, Viva Real, OLX Imoveis. This is the enrichment bottleneck for MVP. |

## E-203: Cartorio Transaction Registry

| Field | Value |
|---|---|
| Tag | E-203 |
| Name | Cartorio Transaction History |
| Platform | Cartorio data API or scraper |
| Cost/mo | TBD — explore free trial options |
| Input | Property registration number (matricula) or address |
| Output | JSON: past_sales[], ownership_chain[], liens[], encumbrances[], legal_status |
| Capacity | ~50 lookups/day |
| Notes | Brazil has ~13,000 cartorios. No single unified API. Explore: Registradores.onr.org.br (SREI/ONR system), or private providers like InfoSimples, BigDataCorp. Free trial is the first step. Can be deferred to v2 if no easy access found for MVP. |

## E-204: City Development Plans

| Field | Value |
|---|---|
| Tag | E-204 |
| Name | City Development Intel |
| Platform | Municipal government sites / PDF parsing |
| Cost/mo | Free (all public data) |
| Input | Property lat/lng or neighborhood |
| Output | JSON: nearby_projects[], zoning_changes[], infrastructure_plans[], distance_km |
| Capacity | Updated weekly per municipality |
| Notes | Start with Sao Paulo and Rio de Janeiro (largest markets). Plano Diretor PDFs can be parsed with AI. This is the alpha source — nobody aggregates this. Manual curation acceptable for MVP. |

## I-301: Asset Qualifier

| Field | Value |
|---|---|
| Tag | I-301 |
| Name | Asset Qualifier |
| Platform | Python rules engine |
| Cost/mo | Free |
| Input | Enriched property records |
| Output | Qualified records with strategy label (hold/flip) |
| Capacity | All records, real-time |
| Notes | Hard filters: price 100K-1M BRL, commercial or residential only. Strategy classification uses heuristics: 3a praca + high spread = flip candidate; near dev plan = hold candidate. No repair strategy — flip means buy and resell as-is. |

## I-302: Spread Scorer

| Field | Value |
|---|---|
| Tag | I-302 |
| Name | Spread Scorer |
| Platform | Python + OpenAI (GPT-4o-mini) |
| Cost/mo | ~$5 (OpenAI API) |
| Input | Auction price + market comps (E-202) + cartorio history (E-203) |
| Output | spread_score (0-100), estimated_profit_margin_pct, confidence_level, clean_title_flag |
| Capacity | All qualified assets |
| Notes | Score formula: base = (market_price - auction_price) / market_price * 100. Adjustments: +10 for clean title, -20 for liens, +5 for 3a praca. AI used for edge cases where comps are scarce. |

## I-303: Long-term Value Scorer

| Field | Value |
|---|---|
| Tag | I-303 |
| Name | Long-term Value Scorer |
| Platform | Python + OpenAI (GPT-4o-mini) |
| Cost/mo | Included in OpenAI budget |
| Input | Property location + city dev plans (E-204) + market trends (E-202) |
| Output | hold_value_score (0-100), appreciation_forecast, lease_potential_brl_mo, dev_plan_proximity_km |
| Capacity | All qualified assets |
| Notes | Hardest scorer to calibrate. For MVP, use simple proximity heuristic: closer to planned infrastructure = higher score. AI generates the narrative explanation. Weight mix between spread and hold value is TBD — keep both visible. |

## D-401: Deal Dashboard

| Field | Value |
|---|---|
| Tag | D-401 |
| Name | Deal Dashboard |
| Platform | Static HTML/CSS/JS + Google Sheets (GViz API) |
| Cost/mo | Free (Vercel hosting + public Sheets) |
| Input | All scored property records |
| Output | Interactive web dashboard with filters, scores, links |
| Capacity | Unlimited |
| Notes | Same architecture as MOAT Labs dashboard — proven pattern. Google Sheets as read-only backend. No build tools needed. |

## D-402: Hot Deal Alerts

| Field | Value |
|---|---|
| Tag | D-402 |
| Name | Hot Deal Alerts |
| Platform | Make.com + Gmail / WhatsApp |
| Cost/mo | Make free tier |
| Input | Properties with spread_score > 80 or dev_plan_proximity < 2km |
| Output | Email/WhatsApp notification with deal summary |
| Capacity | ~10 alerts/day |
| Notes | Threshold is configurable. Start with email only; add WhatsApp in v2. |

## D-403: Deal Analysis Report

| Field | Value |
|---|---|
| Tag | D-403 |
| Name | Deal Analysis Report |
| Platform | OpenAI + Python (PDF generation) |
| Cost/mo | ~$0.02/report |
| Input | Single property with full enrichment data |
| Output | 1-page PDF: summary, comps, spread, cartorio, dev plan, recommendation |
| Capacity | On-demand |
| Notes | Uses reportlab or weasyprint for PDF generation. OpenAI writes the narrative. Template-based for consistency. |

## D-404: Data API / Export

| Field | Value |
|---|---|
| Tag | D-404 |
| Name | Data API / Export |
| Platform | REST API (FastAPI) or CSV export |
| Cost/mo | Free (self-hosted) |
| Input | Full enriched + scored dataset |
| Output | JSON API endpoints or downloadable CSV |
| Capacity | Full dataset |
| Notes | This is the "sell the data" play. No Capolo/Clay equivalent exists for Brazil. The enrichment itself is the product. Pricing model TBD. |
