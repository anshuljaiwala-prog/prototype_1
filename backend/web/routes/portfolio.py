"""Portfolio & Capital Allocation microservice router."""
import time
from datetime import datetime
from fastapi import APIRouter

import web.deps as deps
from web.deps import build_bots_list, current_mark as _current_mark, position_pnl as _position_pnl

router = APIRouter(prefix="/api", tags=["portfolio"])


@router.get("/portfolio")
async def get_portfolio():
    """Full financial portfolio snapshot for Portfolio.tsx"""
    banker = deps.env.bot_hangar.banker
    all_open_pos = list(banker.open_positions.values())
    all_closed = list(banker.trade_history)

    realized_pnl = round(sum(float(t.get("pnl", 0.0)) for t in all_closed), 2)

    unrealized_pnl = 0.0
    enriched_positions = []
    for pos in all_open_pos:
        ticker = pos.get("ticker", "AAPL")
        entry_price = float(pos.get("entry_price", 100.0))
        shares = float(pos.get("shares", 0))

        current_mark = _current_mark(pos)
        mark_pnl = _position_pnl(pos)

        pos_copy = dict(pos)
        pos_copy["symbol"] = ticker
        pos_copy["qty"] = shares
        pos_copy["avgPrice"] = round(entry_price, 2)
        pos_copy["markPrice"] = round(current_mark, 2)
        pos_copy["costBasis"] = round(float(pos.get("allocated_capital", entry_price * shares)), 2)
        pos_copy["botId"] = pos.get("bot_id", "bot-hangar-core")
        pos_copy["botName"] = pos.get("bot_name") or pos.get("strategy_used", "Hangar Collective Bot")
        pos_copy["currentPrice"] = round(current_mark, 2)
        pos_copy["unrealizedPnl"] = round(mark_pnl, 2)
        alloc_cap = float(pos.get("allocated_capital", 0.0) or 0.0)
        pos_copy["pnlPct"] = round((mark_pnl / alloc_cap) * 100.0, 2) if alloc_cap > 0 else 0.0
        enriched_positions.append(pos_copy)
        unrealized_pnl += mark_pnl

    unrealized_pnl = round(unrealized_pnl, 2)
    net_pnl = round(realized_pnl + unrealized_pnl, 2)

    wallet_capital = round(banker.capital, 2)
    held_capital = round(sum(float(p.get("allocated_capital", 0.0)) for p in enriched_positions), 2)
    current_equity = round(wallet_capital + held_capital + unrealized_pnl, 2)
    liquidity_pct = round((wallet_capital / current_equity) * 100.0, 1) if current_equity > 0 else 0.0

    wins = sum(1 for t in all_closed if float(t.get("pnl", 0.0)) > 0)
    round_trips = len(all_closed)
    win_rate = round((wins / round_trips) * 100, 1) if round_trips > 0 else None

    bots = build_bots_list()
    portfolio_bots = []
    for b in bots:
        b_id = b["id"]
        b_strat = b.get("strategyKey")
        b_closed = [t for t in all_closed if t.get("bot_id") == b_id or (not t.get("bot_id") and t.get("strategy_used") == b_strat)]
        b_open = [p for p in enriched_positions if p.get("bot_id") == b_id or (not p.get("bot_id") and p.get("strategy_used") == b_strat)]
        b_realized = round(sum(float(t.get("pnl", 0.0)) for t in b_closed), 2)
        b_unrealized = round(sum(float(p.get("unrealizedPnl", 0.0)) for p in b_open), 2)
        b_held = round(sum(float(p.get("allocated_capital", 0.0)) for p in b_open), 2)
        b_cap = float(b.get("capital", 10000.0))
        b_cash = round(max(0.0, b_cap + b_realized - b_held), 2)
        b_equity = round(b_cash + b_held + b_unrealized, 2)
        b_wins = sum(1 for t in b_closed if float(t.get("pnl", 0.0)) > 0)
        portfolio_bots.append({
            "id": b_id,
            "name": b["name"],
            "strategyKey": b_strat,
            "strategyName": b["strategyName"],
            "mode": b.get("mode", "paper"),
            "stage": b.get("stage", "live"),
            "status": b.get("status", "running"),
            "capital": b_cap,
            "cash": b_cash,
            "equity": b_equity,
            "initialEquity": b_cap,
            "realizedPnl": b_realized,
            "unrealizedPnl": b_unrealized,
            "roundTrips": len(b_closed),
            "wins": b_wins,
            "openPositions": len(b_open),
            "updatedAt": int(time.time() * 1000),
        })

    starting_capital = round(current_equity - net_pnl, 2)
    running_equity = starting_capital
    equity_curve = [{"label": "Launch", "value": round(running_equity, 2)}]
    for t in all_closed:
        running_equity += float(t.get("pnl", 0.0))
        t_label = t.get("closed_at", "")
        if "T" in t_label:
            t_label = t_label.split("T")[1][:5]
        equity_curve.append({
            "label": t_label or f"T+{len(equity_curve)}",
            "value": round(running_equity, 2),
        })

    equity_curve.append({"label": "Now", "value": current_equity})

    weekly_map = {}
    for t in all_closed:
        closed_at = t.get("closed_at", "")
        try:
            dt = datetime.fromisoformat(closed_at.replace("Z", "+00:00"))
            iso = dt.isocalendar()
            wk_label = f"{iso[0]}-W{iso[1]:02d}"
        except Exception:
            wk_label = "Current"
        weekly_map[wk_label] = round(weekly_map.get(wk_label, 0.0) + float(t.get("pnl", 0.0)), 2)
    weekly_reconciliation = [{"label": k, "funding": 0.0, "pnl": v} for k, v in weekly_map.items()]

    gross_profit = round(sum(float(t.get("pnl", 0.0)) for t in all_closed if float(t.get("pnl", 0.0)) > 0), 2)
    gross_loss = round(abs(sum(float(t.get("pnl", 0.0)) for t in all_closed if float(t.get("pnl", 0.0)) < 0)), 2)
    profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else None
    net_pnl_pct = round((net_pnl / starting_capital) * 100, 2) if starting_capital > 0 else 0.0

    return {
        "summary": {
            "startingCapital": starting_capital,
            "currentEquity": current_equity,
            "walletCapital": wallet_capital,
            "heldCapital": held_capital,
            "liquidityPct": liquidity_pct,
            "launchCapital": starting_capital,
            "netPnl": net_pnl,
            "netPnlPct": net_pnl_pct,
            "realizedPnl": realized_pnl,
            "unrealizedPnl": unrealized_pnl,
            "deposits": 0,
            "withdrawals": 0,
            "netFunding": 0,
            "fees": round(sum(float(t.get("fee", 0.0)) for t in all_closed), 2),
            "grossProfit": gross_profit,
            "grossLoss": gross_loss,
            "profitFactor": profit_factor,
            "expectedWinRate": win_rate,
            "roundTrips": round_trips,
            "wins": wins,
            "winRate": win_rate,
            "fills": len(all_closed) * 2 + len(enriched_positions),
            "bots": len(portfolio_bots),
            "activeBots": sum(1 for b in portfolio_bots if b.get("status") == "running"),
            "openPositions": len(enriched_positions),
        },
        "bots": portfolio_bots,
        "positions": enriched_positions,
        "transactions": [
            {
                "id": t.get("trade_id", "tr-1"),
                "botId": t.get("bot_id", "bot-hangar-core"),
                "botName": t.get("bot_name") or t.get("strategy_used", "Hangar Collective Bot"),
                "symbol": t.get("ticker", "NVDA"),
                "side": t.get("side", "BUY"),
                "shares": t.get("shares", 10),
                "price": t.get("exit_price", t.get("entry_price", 100.0)),
                "fee": float(t.get("fee", 0.0)),
                "pnl": t.get("pnl", 0.0),
                "at": t.get("closed_at", t.get("opened_at", "")),
            }
            for t in all_closed
        ],
        "funding": [],
        "weekly": weekly_reconciliation,
        "equity": equity_curve,
    }
