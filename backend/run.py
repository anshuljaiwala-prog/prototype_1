"""
Main execution entry point for the Stock Bot Environment.
Usage:
    python run.py --server --port 8000
    python run.py --cli --ticker AAPL
"""
import argparse
import asyncio
import uvicorn
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from environment.environment import Environment

async def run_cli_demo(ticker: str):
    print("=" * 65)
    print(" STOCK BOT ENVIRONMENT // MULTI-AGENT INFERENCE SYSTEM")
    print("=" * 65)
    env = Environment(db_path="knowledgebase/storage/companies.db")

    print(f"\n[1] HARVESTER: Ingesting company intelligence and news pins for {ticker}...")
    await env.harvester.harvest_ticker(ticker)

    print(f"\n[2] KNOWLEDGEBASE: Querying Librarian for pinned toasts & affiliations...")
    comp = env.knowledgebase_librarian.get_company(ticker)
    pins = env.knowledgebase_librarian.get_company_pins(ticker)
    if comp:
        print(f"    -> Company: {comp.get('name')} | Sector: {comp.get('sector')}")
        print(f"    -> Authenticity Score: {comp.get('authenticity_score')}")
    else:
        print(f"    -> Company: {ticker} (not yet ingested)")
    print(f"    -> Pinned News Toasts: {len(pins)}")
    for p in pins[:2]:
        print(f"       * [{p['source']}] {p['title']} (Sent: {p['sentiment_score']:.2f}, Auth: {p['authenticity_score']:.2f})")

    print(f"\n[3] BOT HANGAR: Triggering Multi-Agent Reasoning Cycle...")
    cycle = await env.bot_hangar.run_bot_cycle(ticker)

    print(f"    -> QUANT: Price=${cycle['quant']['current_price']} | Verdict={cycle['quant']['quant_verdict']}")
    print(f"    -> TRACKER: Avg Sentiment={cycle['tracker']['average_sentiment']} | Pins={cycle['tracker']['news_pins_count']}")
    print(f"    -> HYPOTHESIST: Direction={cycle['hypothesis']['direction']} | Expected Move={cycle['hypothesis']['expected_move_pct']}% | Conf={cycle['hypothesis']['confidence']}")
    print(f"    -> Reason: {cycle['hypothesis']['reasoning']}")
    
    if cycle['trade']:
        print(f"\n[4] BANKER: Executed Action: {cycle['trade']['side']} {cycle['trade']['shares']} sh @ ${cycle['trade']['entry_price']}")
        print(f"    -> Allocated: ${cycle['trade']['allocated_capital']} | Strategy: {cycle['trade']['strategy_used']}")
    else:
        print(f"\n[4] BANKER: Passed trade based on risk & confidence constraints.")

    print(f"\n[5] CRITIC & AGENT WEIGHTS:")
    hangar_status = env.bot_hangar.get_status()
    for ag, st in hangar_status['agents'].items():
        if isinstance(st, dict) and "weight" in st:
            print(f"    -> {ag}: Experience Weight = {st['weight']:.2f}")

    print("\n[✓] Multi-agent cycle successfully completed.")

def main():
    parser = argparse.ArgumentParser(description="Stock Bot Environment")
    parser.add_argument("--server", action="store_true", help="Launch FastAPI web server with pluggable UI shells")
    parser.add_argument("--cli", action="store_true", help="Run a one-shot CLI multi-agent demonstration cycle")
    parser.add_argument("--ticker", type=str, default="AAPL", help="Stock ticker for CLI demonstration")
    parser.add_argument("--port", type=int, default=8000, help="Web server port")
    args = parser.parse_args()

    if args.cli or not args.server:
        asyncio.run(run_cli_demo(args.ticker))
        if not args.server:
            print("\nTo start the interactive web dashboard with pluggable UI shells, run:")
            print(f"    python run.py --server --port {args.port}")
            return

    if args.server:
        print(f"\n[Web] Launching Stock Bot Environment on http://localhost:{args.port}...")
        uvicorn.run("web.server:app", host="127.0.0.1", port=args.port, reload=False)

if __name__ == "__main__":
    main()
