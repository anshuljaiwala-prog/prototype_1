"""
End-to-End Test Suite for Stock Bot Environment:
1. Librarian authenticity & deduplication
2. Screener filtering
3. Quant, Tracker, Hypothesist, Banker, Critic reasoning loop
4. Pluggable UI shell switching
"""
import asyncio
import os
import shutil

from environment.environment import Environment
from web.shell_manager import ShellManager

def test_librarian_deduplication_and_authenticity():
    test_db = "data/test_kb.db"
    if os.path.exists(test_db):
        os.remove(test_db)
    
    env = Environment(db_path=test_db)
    lib = env.knowledgebase_librarian

    # Insert low authenticity company
    res1 = lib.update_company("TEST", "Test Corp", "Tech", {}, [], authenticity_score=0.4)
    assert res1 is True
    assert lib.get_company("TEST")["authenticity_score"] == 0.4

    # Higher authenticity replaces
    res2 = lib.update_company("TEST", "Test Corporation Official", "Tech", {}, [], authenticity_score=0.9)
    assert res2 is True
    assert lib.get_company("TEST")["name"] == "Test Corporation Official"
    assert lib.get_company("TEST")["authenticity_score"] == 0.9

    # Lower authenticity is rejected
    res3 = lib.update_company("TEST", "Spam Name", "Tech", {}, [], authenticity_score=0.2)
    assert res3 is False
    assert lib.get_company("TEST")["name"] == "Test Corporation Official"

    # News toast pin deduplication
    pin1 = lib.pin_news_toast("TEST", "Surge in earnings", "Details...", "http://a.com", "source1", 0.5)
    assert pin1 is not None

    # Exact duplicate rejected
    pin2 = lib.pin_news_toast("TEST", "Surge in earnings", "Details...", "http://a.com", "source2", 0.5)
    assert pin2 is None

    # Higher authenticity version updates pin
    pin3 = lib.pin_news_toast("TEST", "Surge in earnings", "Details...", "http://a.com", "source_sec", 0.95)
    assert pin3 == pin1

    if os.path.exists(test_db):
        os.remove(test_db)

def test_screener_filtering():
    from harvester.screener import Screener
    screener = Screener(min_authenticity_threshold=0.5)

    bad = screener.screen_company_payload({"ticker": "SPAM", "source": "unverified_web"})
    assert bad is None

    good = screener.screen_company_payload({"ticker": "AAPL", "source": "sec_edgar"})
    assert good is not None
    assert good["authenticity_score"] == 1.0

def test_pluggable_shell_manager():
    sm = ShellManager(shells_dir="web/shells", active_shell="default")
    assert "default" in sm.list_shells()
    assert "cyberpunk" in sm.list_shells()

    # Switch shell
    assert sm.set_active_shell("cyberpunk") is True
    assert sm.active_shell_name == "cyberpunk"

    # Render shell
    resp = sm.render_active_shell()
    assert "CYBERPUNK TERMINAL" in resp.body.decode("utf-8")

def test_inference_and_critic_backward_chaining():
    test_db = "data/test_bot_kb.db"
    if os.path.exists(test_db):
        os.remove(test_db)
    
    env = Environment(db_path=test_db)
    hangar = env.bot_hangar

    # Simulate closed trade with loss
    fake_trade = {
        "trade_id": "trd_loss_test",
        "ticker": "TSLA",
        "action": "BUY",
        "shares": 10,
        "entry_price": 200.0,
        "allocated_capital": 2000.0,
        "pnl": -300.0,
        "pnl_pct": -15.0,
        "hypothesis": {
            "volatility": 0.08,
            "expected_move_pct": 2.0,
            "tracker_sentiment": -0.4,
            "direction": "LONG"
        }
    }
    hangar.critic.evaluate_closed_trade(fake_trade)
    assert len(hangar.critic.critiques) == 1
    assert hangar.hypothesist.experience_weight < 1.0 # Penalized for conflicting sentiment

    if os.path.exists(test_db):
        os.remove(test_db)

if __name__ == "__main__":
    test_librarian_deduplication_and_authenticity()
    test_screener_filtering()
    test_pluggable_shell_manager()
    test_inference_and_critic_backward_chaining()
    print("ALL TESTS PASSED.")
