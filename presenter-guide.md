# Presenter Guide

## 2-Minute Elevator Pitch

> "Think of Brazilian real estate auctions like an oil refinery.
>
> Right now, there are thousands of properties being auctioned every week across Brazil — from auction houses like Mega Leiloes, from banks like Caixa Economica trying to offload repossessed assets, from bankruptcy courts publishing in the Diario Oficial. All of this data is public, but it's scattered across dozens of websites in different formats.
>
> We built a refinery for this data.
>
> Our plant takes in raw material from all three source types, normalizes it into one clean format, then enriches it — we add market comparables from QuintoAndar, transaction history from cartorio registries, and the secret ingredient: city development plans. That last one is pure alpha. When you know a new shopping mall or metro line is planned near a property, you can see value that nobody else is pricing in.
>
> Then our intelligence layer scores every asset on two dimensions: how far below market the auction price is (the spread), and how much the property will appreciate long-term. The best deals are the ones that score high on both.
>
> The output? A dashboard showing every qualified deal, alerts when something exceptional hits the market, and detailed reports per asset.
>
> Two business models: we sell the data itself — there is no Clay or Capolo for Brazilian real estate — and we use it to flip properties ourselves, buying at auction and selling at 20% below market within six months.
>
> The data advantage IS the moat."

## Chemical Analogy Table

| P&ID Element | Chemical Plant Analogy | What It Really Is |
|---|---|---|
| F-101 (Auction Houses) | Crude oil storage tank | Web scraper pulling listings from Mega Leiloes, Super Bid, Sodre Santoro |
| F-102 (Bank Sales) | Natural gas feed line | Web scraper pulling repossessed property listings from 4 major banks |
| F-103 (Bankruptcy) | Recycled feedstock tank | Monitor parsing court-mandated property sales from Diario Oficial |
| E-201 (Normalizer) | Mixing/blending vessel | Python script converting 3 different data formats into one unified schema |
| E-202 (Comps) | Fractional distillation column | QuintoAndar lookup separating market price signals from noise |
| E-203 (Cartorio) | Chromatography analyzer | Notary registry check revealing ownership history, liens, encumbrances |
| E-204 (City Dev) | Catalyst injection unit | City development plans — the ingredient that transforms ordinary data into alpha |
| I-301 (Qualifier) | Filter/separator drum | Rules engine: only properties R$100K-R$1M, commercial or residential |
| I-302 (Spread) | Exothermic reactor | AI calculating the heat — how far below market the auction price is |
| I-303 (Value) | Catalytic cracker | AI breaking down long-term value from infrastructure proximity and trends |
| QC gate | Safety interlock valve | Hard cutoff — out-of-range assets don't proceed, period |
| TI scores | Thermocouple readings | Deal temperature: 0-100 scale, higher = hotter opportunity |
| FB-1 (Feedback) | Recirculation pump | User corrections flow back to improve scoring accuracy |
| D-401 (Dashboard) | Product storage vessel | Web dashboard where all refined deals are stored and browsable |
| D-402 (Alerts) | Overpressure alarm | Notification system — fires when a deal exceeds score thresholds |
| D-403 (Reports) | Lab analysis certificate | Per-asset PDF with full breakdown and buy/hold/skip recommendation |
| D-404 (API) | Loading dock & tanker trucks | Data export — selling the refined product to external buyers |

## Audience-Specific Talking Points

### For Investors / VCs

- **Market gap**: There is no Clay, Capolo, or equivalent enrichment platform for Brazilian real estate. We are building the data infrastructure for a $200B+ market.
- **Two revenue streams**: Sell the data as a subscription (SaaS) AND use it internally to flip properties at 20%+ margins. The data advantage compounds.
- **Defensibility**: Three data source types, four enrichment layers, scoring intelligence. The more data we process, the better our scores get. Network effects in data quality.

### For Real Estate Professionals (Target Users: 40-45+ who distrust AI)

- **You already know this market** — we just made it faster. Instead of checking 10 websites every morning, you check one dashboard.
- **Every listing, every auction house, every bank, every bankruptcy filing** — all in one place, scored automatically.
- **The city development intel is what you already use intuitively** — we just aggregate it and attach it to every property. You know that a new road changes everything. We surface that automatically.

### For Technical Teams / Developers

- **Architecture**: Firecrawl for scraping, Python for processing, Google Sheets as MVP backend, static HTML dashboard on Vercel. No heavy infrastructure.
- **Enrichment is modular**: Each E-2XX module can be replaced or upgraded independently. Start with what's available, add cartorio and dev plans as data access improves.
- **Scoring is transparent**: Spread score is a simple formula with adjustments. Hold value is proximity-based. Both are explainable, not black-box ML.

### For Luis (POC Infrastructure Review)

- **MVP scope**: Focus on F-101 (auction houses) + E-201 (normalizer) + I-301 (qualifier) + D-401 (dashboard). This proves the scrape-normalize-display pipeline.
- **Enrichment can be phased**: E-202 (comps) in week 2, E-204 (dev plans) in week 3, E-203 (cartorio) when we find a data provider.
- **Scoring in MVP**: Simple spread calculation only — no AI needed for v1. Compare auction price vs comps average.

## FAQ

**"Why is this drawn like a chemical plant?"**
Because data systems ARE chemical plants. Raw materials flow in, get processed through equipment, instruments measure quality, and finished products come out. The P&ID notation is universally understood by engineers and makes complex systems immediately readable. It's not a metaphor — it's a more precise way to describe what's actually happening.

**"How long does it take to build?"**
MVP (scraping + normalization + dashboard) by Friday. Full enrichment pipeline (comps + cartorio + dev plans) in 2-3 weeks. Scoring intelligence layered on as enrichment data becomes available.

**"What happens if an auction house changes their website?"**
Same thing that happens in a chemical plant when a supplier changes their barrel size — you adjust the feed intake equipment (F-101). Firecrawl handles most rendering changes automatically. Major restructures require updating the scraper config, which takes hours not days.

**"How accurate are the scores?"**
The spread score is mathematical — it's the gap between auction price and market comps. Accuracy depends on comp quality (E-202). The hold value score is more speculative — it's based on development plan proximity, which is factual data, but the appreciation forecast is an estimate. We show both scores separately so users can weight them according to their own judgment.

**"Why not just use Zillow/Zap Imoveis?"**
Those platforms show listings at market price. We show listings below market price — auctions, bank fire sales, bankruptcy dispositions. Different inventory entirely. Their data becomes our enrichment input (comps), not our competition.
