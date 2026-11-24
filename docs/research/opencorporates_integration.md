# Research Report: OpenCorporates API Integration Evaluation

**Date:** 2026-11-24  
**Primary Source Reference:** [OpenCorporates REST API v0.4](https://api.opencorporates.com/documentation/REST-API-introduction)  
**Target Architecture Integration:** `Harvester` (`backend/harvester/apis/`) -> `Librarian` -> `KnowledgeBase` (`data/knowledgebase.db`)

---

## 1. Executive Summary

**Yes, OpenCorporates can be directly connected to this platform.**  
Its data model perfectly complements the platform's OSINT intelligence layer (`osint_companies`, `osint_governance`, and corporate registry cross-referencing). Because OpenCorporates standardizes global legal registries (state filings, registered officers, corporate status, and incorporation dates), it can be plugged directly into the `Harvester` as an OSINT API connector (`opencorporates_connector.py`) without disrupting the live trading engine or leaking into trade hypothesis generation.

---

## 2. API Specifications & Endpoints

OpenCorporates provides a standard REST API (JSON default):

- **Base URL:** `https://api.opencorporates.com/v0.4`
- **Authentication:** Token-based authentication passed either via query parameter (`?api_token=YOUR_TOKEN`) or HTTP header (`Authorization: ApiKey YOUR_TOKEN`).
- **Core Endpoints Compatible with HTF Platform:**
  1. `GET /v0.4/companies/search?q={company_name}&jurisdiction_code={code}`: Matches stock ticker company names to official legal entities.
  2. `GET /v0.4/companies/{jurisdiction_code}/{company_number}`: Retrieves legal entity status, date of incorporation, registered office address, and jurisdiction.
  3. `GET /v0.4/companies/{jurisdiction_code}/{company_number}/officers`: Directly populates the platform's `osint_governance` table (officers, directors, appointment dates).
  4. `GET /v0.4/companies/{jurisdiction_code}/{company_number}/filings`: Cross-references public corporate filings with SEC EDGAR filings.

---

## 3. How It Plugs Into the Platform

### A. Connector Architecture (`backend/harvester/apis/opencorporates_connector.py`)
Following the platform's `BaseAPIConnector` pattern, the connector:
1. Subclasses `BaseAPIConnector` with `category = "stock_data"` (or dedicated OSINT category).
2. Collects company legal registry data and officer rosters.
3. Invokes the established segregated Librarian pipeline:
   ```python
   self.harvester.librarian.store_osint_company(...)
   self.harvester.librarian.store_osint_governance(...)
   ```
4. Returns `None` to `fetch_company_info()` to preserve the strict airgap (ensuring background registry crawling does not trigger premature algorithmic buy/sell trade hypotheses).

### B. Credential Management
API tokens can be securely registered and managed via the platform's `connections.db` vault via `POST /api/connections`:
- `name`: `OpenCorporates API`
- `exchange`: `opencorporates`
- `category`: `stock_data`
- `api_key`: `<USER_OPENCORPORATES_API_KEY>`

---

## 4. Rate Limits & Licensing Considerations
- **Open Data / Research:** OpenCorporates provides free API keys for open data projects, researchers, and public-benefit uses (with rate limits tracked via `/v0.4/account_status`).
- **Commercial Usage:** Heavy automated commercial usage requires an enterprise subscription.
- **Handling Limits:** The connector should implement basic token caching or rate throttling (e.g. 1 request per second or on-demand ticker inspection).

---

## 5. Conclusion & Recommendation
OpenCorporates is an ideal candidate for enriching the platform's OSINT store. It fills the gap for corporate verification, foreign subsidiaries, and executive governance cross-checks against SEC EDGAR data.
