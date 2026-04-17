# Commissioning Checklist

## Phase 1: Feed Verification

### F-101 — Auction Houses
- [ ] Verify Mega Leiloes is scrapable (check for anti-bot, JS rendering)
- [ ] Verify Super Bid is scrapable
- [ ] Verify Sodre Santoro is scrapable
- [ ] Confirm listing data fields available: price, address, praca round, auction date
- [ ] Test Firecrawl extraction on 5 sample listings from each site
- [ ] Document any rate limits or access restrictions

### F-102 — Bank Direct Sales
- [ ] Verify Caixa Economica property page structure
- [ ] Verify Banco do Brasil property page structure
- [ ] Verify Itau property page structure
- [ ] Verify Santander property page structure
- [ ] Check if any bank offers a structured API behind their search
- [ ] Test extraction on 5 sample listings from each bank

### F-103 — Bankruptcy Filings
- [ ] Locate Diario Oficial RSS or scrape entry point
- [ ] Test parsing of court-mandated property listings from Diario Oficial
- [ ] Identify 2-3 local news RSS feeds covering corporate bankruptcies
- [ ] Test extraction of property details from unstructured filings

## Phase 2: Equipment Testing (Isolated)

### E-201 — Normalizer
- [ ] Define unified schema (all fields, types, validation rules)
- [ ] Build normalizer for F-101 format -> unified schema
- [ ] Build normalizer for F-102 format -> unified schema
- [ ] Build normalizer for F-103 format -> unified schema
- [ ] Test with 20 sample records from each source
- [ ] Verify QI instrument reads >80% field completeness

### E-202 — Market Comparables
- [ ] Check QuintoAndar for API or trial access
- [ ] If no API: test Firecrawl scraping of QuintoAndar search results
- [ ] Identify fallback sources (ZAP Imoveis, Viva Real, OLX)
- [ ] Test comparable lookup for 10 sample properties
- [ ] Verify output: avg_price_sqm, days_on_market, trend

### E-203 — Cartorio Registry
- [ ] Research available cartorio data providers (ONR/SREI, InfoSimples, BigDataCorp)
- [ ] Sign up for free trial of most promising provider
- [ ] Test transaction history lookup for 5 sample properties
- [ ] Assess data completeness and reliability
- [ ] Decision gate: include in MVP or defer to v2?

### E-204 — City Development Plans
- [ ] Download Sao Paulo Plano Diretor PDF
- [ ] Download Rio de Janeiro Plano Diretor PDF
- [ ] Test AI extraction of planned infrastructure projects from PDFs
- [ ] Build proximity calculator (property lat/lng vs project locations)
- [ ] Manually curate 10 known development projects as seed data

### I-301 — Asset Qualifier
- [ ] Implement price filter (100K-1M BRL)
- [ ] Implement property type filter (commercial + residential only)
- [ ] Implement strategy classifier (hold vs flip heuristics)
- [ ] Test with 50 normalized records — verify correct pass/fail rates
- [ ] Verify QC gate rejects out-of-range assets

### I-302 — Spread Scorer
- [ ] Implement spread formula: (market - auction) / market * 100
- [ ] Add title cleanliness adjustments
- [ ] Add praca round bonus
- [ ] Test with 20 qualified records with known comps
- [ ] Verify TI reads in expected 0-100 range

### I-303 — Long-term Value Scorer
- [ ] Implement proximity heuristic (distance to dev plan projects)
- [ ] Implement market trend factor
- [ ] Test with 20 qualified records near known dev projects
- [ ] Verify TI reads in expected 0-100 range

## Phase 3: Stream Connection

- [ ] Connect S1: F-101 -> E-201 (auction house raw -> normalizer)
- [ ] Connect S2: F-102 -> E-201 (bank raw -> normalizer)
- [ ] Connect S3: F-103 -> E-201 (bankruptcy raw -> normalizer)
- [ ] Connect S4: E-201 -> E-202 (normalized -> comps lookup)
- [ ] Connect S5: E-201 -> E-203 (normalized -> cartorio lookup)
- [ ] Connect S6: E-201 -> E-204 (normalized -> dev plan check)
- [ ] Connect S7: E-202 -> I-301 (comps -> qualifier)
- [ ] Connect S7b: E-203 -> I-302 (cartorio -> spread scorer)
- [ ] Connect S7c: E-204 -> I-303 (dev plans -> value scorer)
- [ ] Connect S8: I-301 -> I-302 (qualified -> spread scoring)
- [ ] Connect S9: I-302 -> I-303 (spread scored -> value scoring)
- [ ] Connect S10: I-301 -> D-401 (qualified -> dashboard)
- [ ] Connect S11: I-302 -> D-402 (high spread -> alerts)
- [ ] Connect S12: I-303 -> D-403 (full scored -> reports)
- [ ] Connect S13: All intelligence -> D-404 (full dataset -> API)
- [ ] Verify FI instrument reads correct flow rate on S1

## Phase 4: Integrated Test Run

- [ ] Run full pipeline with 50 test records (mix of all 3 sources)
- [ ] Verify normalization produces consistent schema
- [ ] Verify enrichment adds comps data where available
- [ ] Verify qualifier filters correctly (expect ~30% pass rate)
- [ ] Verify spread scores are reasonable (spot-check 10 records)
- [ ] Verify hold value scores correlate with dev plan proximity
- [ ] Verify dashboard displays all qualified records
- [ ] Trigger one alert manually — verify email arrives
- [ ] Generate one deal report PDF — verify content and formatting
- [ ] Check all instruments read correctly (QI, FI, QC, TI)
- [ ] Measure end-to-end latency (feed -> scored record)

## Phase 5: Production Startup

- [ ] Switch to production scrape schedule (daily for F-101/F-102, weekly for F-103)
- [ ] Enable enrichment batch jobs (overnight for rate-limited sources)
- [ ] Deploy dashboard to Vercel
- [ ] Configure alert thresholds (spread > 80 for email)
- [ ] Monitor first 3 full runs — check for errors, duplicates, data quality issues
- [ ] Verify FB-1 feedback loop: mark a false positive in dashboard, confirm it affects future scoring
- [ ] Set up error monitoring (failed scrapes, API timeouts, parse errors)
- [ ] Document known data gaps and plan for v2 enrichment sources
