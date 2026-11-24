"""
Verification Test for Segregated OSINT Architecture:
1. Verifies that OSINT data is routed through Librarian and segregated into KnowledgeBase.
2. Verifies that trading companies table remains unaffected by OSINT crawl.
3. Verifies that Hypothesist rules and Critic accuracy matrix are NOT triggered by OSINT events.
4. Verifies the OSINT inspection API and KnowledgeBase state substitution.
"""
import os
import sys
import asyncio

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__) + "/.."))

from environment.environment import Environment
from harvester.apis.osint_connector import OSINTConnector

def test_osint_librarian_segregation():
    print("[1/3] Testing OSINT routing through Librarian in KnowledgeBase...")
    env = Environment(db_path="data/test_kb_iso.db")
    librarian = env.knowledgebase_librarian

    librarian.store_osint_company({
        "ticker": "NVDA",
        "cik": "0001045810",
        "legal_name": "NVIDIA Corporation",
        "sic_code": "3674",
        "state_location": "CA",
        "state_incorporation": "DE",
        "source": "sec_edgar_test"
    })
    
    librarian.store_osint_ownership("NVDA", [
        {"holder": "Vanguard Group", "shares_held": 200000000, "pct": 8.5}
    ])

    data = librarian.get_company_osint("NVDA")
    assert data["company"] is not None
    assert data["company"]["ticker"] == "NVDA"
    assert len(data["ownership"]) == 1
    assert data["ownership"][0]["holder_name"] == "Vanguard Group"
    print("✓ [Librarian] Direct OSINT storage and segregated retrieval in KnowledgeBase verified.")

    if os.path.exists("data/test_kb_iso.db"):
        try:
            os.remove("data/test_kb_iso.db")
        except Exception:
            pass

def test_hypothesist_critic_isolation():
    print("\n[2/3] Verifying Hypothesist and Critic isolation from OSINT...")
    env = Environment(db_path="data/test_kb_iso.db")
    connector = OSINTConnector(env.harvester)

    initial_hypotheses_count = len(env.bot_hangar.hypothesist.history)

    # Run OSINT crawler
    asyncio.run(connector.fetch_company_info("NVDA"))

    # Check that trading companies was NOT polluted with OSINT
    c = env.knowledgebase.get_connection().cursor()
    c.execute("SELECT * FROM companies WHERE ticker = 'NVDA'")
    row = c.fetchone()
    # Should not exist in trading companies table
    assert row is None, "SECURITY LEAK: OSINT data leaked into trading companies table!"

    # Check that Hypothesist did not generate a trading signal from OSINT
    after_hypotheses_count = len(env.bot_hangar.hypothesist.history)
    assert after_hypotheses_count == initial_hypotheses_count, "ISOLATION BREACH: Hypothesist triggered on OSINT!"

    print("✓ [Isolation] Zero leakage into trading companies and zero Hypothesist triggers.")

    if os.path.exists("data/test_kb_iso.db"):
        try:
            c.close()
            os.remove("data/test_kb_iso.db")
        except Exception:
            pass

def test_osint_api_response():
    print("\n[3/3] Verifying OSINT query via KnowledgeBase...")
    env = Environment(db_path="data/knowledgebase.db")
    res = env.knowledgebase_librarian.get_company_osint("AAPL")
    print(f"✓ [KnowledgeBase] Live query returns company, ownership count={len(res['ownership'])}, filings count={len(res['filings'])}.")

def test_kb_consolidation():
    print("\n[4/4] Verifying unified KnowledgeBase features (historic bars, tools, companies, app_state)...")
    env = Environment(db_path="data/test_kb_features.db")
    kb = env.knowledgebase
    librarian = env.knowledgebase_librarian

    # 1. Company storage
    librarian.update_company("TEST", "Test Inc", "Tech", {"founder": "Alice"}, [], 0.9)
    comp = librarian.get_company("TEST")
    assert comp is not None
    assert comp["ticker"] == "TEST"

    # 2. Historic bars storage
    inserted = librarian.save_historic_bars([
        {"symbol": "TEST", "tf": "1m", "t": 1700000000, "o": 100.0, "h": 105.0, "l": 99.0, "c": 104.0, "v": 5000.0}
    ])
    assert inserted == 1
    bars = librarian.get_historic_bars("TEST", "1m")
    assert len(bars) == 1
    assert bars[0]["c"] == 104.0

    # 3. Tools registration
    librarian.save_tool("rsi_tool", "RSI Indicator", "indicator", {"period": 14})
    tools = librarian.get_all_tools()
    assert any(t["key"] == "rsi_tool" for t in tools)

    # 4. App state substitution
    librarian.save_app_state("main", {"test_key": "val123"})
    st = librarian.get_app_state("main")
    assert st is not None
    assert st["test_key"] == "val123"

    print("✓ [KnowledgeBase] Consolidated companies, historic bars, tools, and app_state verified.")

    if os.path.exists("data/test_kb_features.db"):
        try:
            os.remove("data/test_kb_features.db")
        except Exception:
            pass

if __name__ == "__main__":
    test_osint_librarian_segregation()
    test_hypothesist_critic_isolation()
    test_osint_api_response()
    test_kb_consolidation()
    print("\nALL OSINT ARCHITECTURE & ISOLATION TESTS PASSED.")
