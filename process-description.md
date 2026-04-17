# BR Auction Intel — Process Description

**P&ID Rev. 01 | April 2026**

## Overview

The BR Auction Intel plant ingests property listings from three Brazilian data source types (auction houses, bank direct sales, bankruptcy filings), normalizes them into a unified schema, enriches each record with market comparables, notary transaction history, and city development intelligence, then scores every asset on two axes — immediate spread (buy-vs-market gap) and long-term hold value (infrastructure appreciation). Outputs flow to a deal dashboard, hot deal alerts, per-asset PDF reports, and a data API for external sale.

## Section A: Feed Sources

### F-101 — Auction House Scraper
Scrapes property listings from Brazil's three major auction platforms: Mega Leiloes, Super Bid, and Sodre Santoro. These are licensed marketplaces that run public auctions on behalf of banks and courts. Each listing includes: property address, asking price, auction round (1a/2a/3a praca), photos, auction date, and auctioneer. The 3a praca is the highest-value target — since the law changed, there is no minimum price floor.

**Feed rate**: ~500 listings/day across all three sites.
**Format**: HTML scrape via Firecrawl, parsed to JSON.

### F-102 — Bank Direct Sales Scraper
Scrapes property pages from four major banks: Caixa Economica Federal, Banco do Brasil, Itau, and Santander. These are repossessed properties the banks want to sell directly (not through auction houses). Listings include: price, location, property type, condition notes, and contact info.

**Feed rate**: ~200 listings/day across four banks.
**Format**: HTML scrape via Firecrawl, parsed to JSON.

### F-103 — Bankruptcy Filings Monitor
Monitors two source types for Chapter 11 / recuperacao judicial filings that include real estate assets. Primary source is the Diario Oficial (official public journal) where judges publish mandated property listings. Secondary sources are local news outlets and general news RSS feeds that report on corporate bankruptcies involving real estate.

**Feed rate**: ~50 filings/week.
**Format**: RSS feeds + HTML scrape, parsed to JSON.

## Section B: Enrichment & Transform

### E-201 — Property Data Normalizer
All three feeds arrive in different formats with different field names, currencies, and address conventions. The normalizer merges them into a single schema:

| Field | Description |
|---|---|
| id | Unique hash (source + original ID) |
| source | auction_house / bank / bankruptcy |
| source_name | Specific platform (e.g., "Mega Leiloes", "Caixa") |
| address | Normalized street address |
| city | City name |
| state | Brazilian state code (SP, RJ, MG, etc.) |
| neighborhood | Bairro |
| price_brl | Asking price in BRL |
| price_sqm | Price per square meter (if area available) |
| area_sqm | Total area in square meters |
| property_type | commercial / residential |
| asset_class | apartment / house / land / commercial_unit / warehouse |
| praca | 1 / 2 / 3 / na (for bank sales) |
| auction_date | Date of next auction (if applicable) |
| url | Original listing URL |
| scraped_at | Timestamp of scrape |

**Instrument QI** measures data completeness — what percentage of fields are populated after normalization. Target: >80%.

### E-202 — Market Comparables (QuintoAndar + Agent Sites)
For each normalized property, looks up comparable sales in the same neighborhood. Primary source is QuintoAndar (Brazil's largest real estate broker). Fallback: scrape regional real estate agent websites. Returns: average price/sqm in the area, days on market for similar properties, price trend (up/down/flat over 12 months).

**Capacity**: ~100 lookups/day (rate-limited by QuintoAndar).
**Cost**: TBD — need to verify QuintoAndar API/trial access.

### E-203 — Cartorio Transaction Registry
Queries Brazilian notary registries (cartorios) for each property's transaction history. Returns: past sale prices, ownership chain, existing liens or encumbrances, legal status. This is the "title search" equivalent — critical for identifying properties with clean titles vs. legal complications.

**Capacity**: ~50 lookups/day.
**Cost**: TBD — exploring free trial options for cartorio data providers.

### E-204 — City Development Plans
Cross-references each property's location against public municipal development plans. Sources: city government websites, published PDFs of master plans (plano diretor), infrastructure project announcements. Returns: proximity to planned roads, metro lines, shopping malls, hospitals, schools, zoning changes.

This is the **alpha source** — the information that locals have intuitively but nobody aggregates. Example from the meeting: a property bought for R$200K near a planned shopping mall, leased to an incoming tenant on a 30-year lease.

**Capacity**: Updated weekly per municipality.
**Cost**: Free (all public data).

## Section C: Intelligence & Logic

### I-301 — Asset Qualifier
Hard filter that gates which properties proceed to scoring. Rules:

1. **Price range**: R$100K — R$1M only (below 1M as specified)
2. **Property type**: Commercial or residential real estate only (no rural land, no industrial)
3. **Strategy classification**: Labels each asset as `hold` (long-term rental/appreciation) or `flip` (buy and sell within 6 months). Does NOT include repair — the strategy is flip-to-hold and flip-to-sale only.

**Instrument QC** (Quality Controller) enforces the gate — assets outside range are rejected and logged but not scored.

### I-302 — Spread Scorer
For each qualified asset, calculates the gap between the auction/bank asking price and the estimated market value from E-202 comps. Output is a spread score (0-100):

- **90-100**: Auction price is 40%+ below market (3a praca territory)
- **70-89**: 20-40% below market (strong flip candidate)
- **50-69**: 10-20% below market (marginal spread)
- **<50**: Less than 10% below market (not attractive for flip)

Also factors in E-203 cartorio data — properties with clean title chains score higher; those with liens or encumbrances are penalized.

**Instrument TI** (Temperature Indicator) reads the spread score — higher temperature = hotter deal.

### I-303 — Long-term Value Scorer
For each qualified asset, scores the long-term appreciation potential based on:

1. **Development plan proximity** (from E-204): How close is the property to planned infrastructure?
2. **Market trend** (from E-202): Is the neighborhood appreciating or declining?
3. **Lease potential**: Based on property type and location, could it generate rental income?

Output is a hold value score (0-100). Combined with the spread score, this creates a 2D scoring matrix:
- High spread + high hold value = best deals (buy cheap, holds value)
- High spread + low hold value = pure flip plays
- Low spread + high hold value = long-term investment at fair price
- Low spread + low hold value = skip

## Section D: Delivery & Output

### D-401 — Deal Dashboard
Static HTML/CSS/JS dashboard (same architecture as the MOAT Labs dashboard). Shows all qualified, scored properties with:
- Filterable list view (by city, price range, property type, score)
- Score cards showing spread score and hold value score
- Source badges (auction house / bank / bankruptcy)
- Direct links to original listings

Backend: Google Sheets via GViz API (read-only).

### D-402 — Hot Deal Alerts
Triggered when a property's spread score exceeds 80 OR when a development plan creates a proximity event. Sends instant notifications via Gmail or WhatsApp with: property summary, scores, link to dashboard, link to original listing.

Built as a Make scenario monitoring the Sheets data.

### D-403 — Deal Analysis Report
On-demand, per-asset PDF report generated via OpenAI. Contains: property summary, market comps, spread analysis, cartorio status, development plan intel, and a buy/hold/skip recommendation. Cost: ~R$0.10/report.

### D-404 — Data API / Export
The "sell the data" layer. REST API or CSV export of the full enriched dataset. This is the core business model — there is no Capolo or Clay equivalent for Brazilian real estate data. The enrichment itself is the product.

## Feedback & Control Loops

### FB-1 — User Quality Feedback
From the dashboard (D-401), users can flag false positives (properties scored high but actually not attractive) or confirm good deals. This feedback loops back to I-303 to calibrate the hold value scoring weights over time.

## Capacity & Throughput

| Stage | Volume | Frequency |
|---|---|---|
| Feed intake (S1-S3) | ~750 records/day | Daily scrape |
| Normalization (E-201) | ~750 records/day | Real-time |
| Enrichment (E-202/203/204) | ~100-200/day | Rate-limited |
| Qualification (I-301) | ~750/day in, ~200/day out | Real-time |
| Scoring (I-302/303) | ~200/day | After enrichment |
| Dashboard refresh | All qualified records | Every scrape cycle |
| Alerts | ~10/day | Event-driven |

**Bottleneck**: E-202 (QuintoAndar comps) and E-203 (Cartorio lookups) are rate-limited. For MVP, these enrichments can be batched and run overnight.
