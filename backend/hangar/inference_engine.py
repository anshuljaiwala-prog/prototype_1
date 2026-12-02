"""
Inference Engine for the Bot Hangar:
- Forward Chaining: Takes inputs from QUANT and TRACKER to fire production rules
  (e.g., IF quant.downward_pressure AND tracker.negative_news THEN hypothesis(action=SHORT, confidence=0.82))
- Backward Chaining: Invoked by CRITIC after trade execution/losses: starts with goal
  HypothesisFailed(trade_id) and walks back the causal tree (e.g. Did QUANT miscalculate volatility?,
  Was TRACKER news outdated/contradictory?, Did BANKER violate risk limit?) to log critiques and adapt agent confidence weights.
"""
from typing import Dict, Any, List, Callable, Optional
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_KEYS = (
    "quant.volatility",
    "quant.downward_pressure",
    "quant.upward_pressure",
    "quant.is_anomaly",
    "tracker.sentiment",
    "tracker.authenticity",
    "tracker.institutional_shift",
    "tracker.debt",
    "tracker.revenue",
)
MIN_TRAIN_SAMPLES = 30

class Rule:
    def __init__(self, name: str, antecedent: Callable[[Dict[str, Any]], bool], consequent: Callable[[Dict[str, Any]], Dict[str, Any]], weight: float = 1.0, tags: List[str] = None):
        self.name = name
        self.antecedent = antecedent  # IF condition(facts) == True
        self.consequent = consequent  # THEN produce new facts / conclusions
        self.weight = weight          # Calibrated by CRITIC
        self.tags = tags or []

class InferenceEngine:
    def __init__(self):
        self.rules: List[Rule] = []
        self.trace_log: List[Dict[str, Any]] = []
        self.ml_model = None
        self.ml_val_accuracy: float = 0.0

    def register_rule(self, rule: Rule):
        self.rules.append(rule)

    def adjust_rule_weight(self, rule_name: str, delta: float):
        for r in self.rules:
            if r.name == rule_name:
                r.weight = max(0.2, min(2.0, round(r.weight + delta, 3)))
                print(f"[InferenceEngine] Adjusted rule weight for {rule_name}: {r.weight}")

    def forward_chain(self, facts: Dict[str, Any], max_passes: int = 5) -> Dict[str, Any]:
        """
        Forward Chaining: Starts with known company facts, arithmetic indicators, and news pins,
        iteratively fires production rules to derive predictions, market regimes, and trade hypotheses.
        """
        derived_facts = dict(facts)
        fired_rules = set()

        for pass_num in range(max_passes):
            newly_fired = False
            for rule in self.rules:
                if rule.name in fired_rules:
                    continue
                try:
                    if rule.antecedent(derived_facts):
                        conclusions = rule.consequent(derived_facts)
                        fired_rules.add(rule.name)
                        newly_fired = True
                        
                        # Merge conclusions with weight consideration
                        for k, v in conclusions.items():
                            derived_facts[k] = v

                        self.trace_log.append({
                            "type": "FORWARD_FIRE",
                            "rule": rule.name,
                            "pass": pass_num,
                            "weight": rule.weight,
                            "conclusions": conclusions
                        })
                except Exception:
                    pass
            if not newly_fired:
                break

        derived_facts["_fired_rules"] = list(fired_rules)
        self._apply_ml_prediction(derived_facts)
        return derived_facts

    @staticmethod
    def _vectorize(facts: Dict[str, Any]) -> List[float]:
        return [float(facts.get(k, 0.0) or 0.0) for k in FEATURE_KEYS]

    def train_from_samples(self, samples: List[Dict[str, Any]]) -> bool:
        """Train/retrain an interpretable LogisticRegression model once MIN_TRAIN_SAMPLES are available."""
        if len(samples) < MIN_TRAIN_SAMPLES:
            return False
        X = np.array([self._vectorize(s["features"]) for s in samples], dtype=float)
        y = np.array([int(s["outcome"]) for s in samples], dtype=int)
        if len(set(y.tolist())) < 2:
            return False

        split = max(1, int(len(samples) * 0.8))
        X_train, y_train = X[:split], y[:split]
        X_val, y_val = X[split:], y[split:]
        if len(set(y_train.tolist())) < 2:
            return False

        candidate = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
        candidate.fit(X_train, y_train)
        val_acc = float(candidate.score(X_val, y_val)) if len(X_val) > 0 else float(candidate.score(X_train, y_train))

        if self.ml_model is None or val_acc >= self.ml_val_accuracy:
            self.ml_model = candidate
            self.ml_val_accuracy = round(val_acc, 4)
            return True
        return False

    def bootstrap_from_historic_bars(self, bars_by_ticker: Dict[str, List[Dict[str, Any]]]) -> bool:
        """Build labeled training samples from stored historic OHLCV bars and train if >= MIN_TRAIN_SAMPLES."""
        samples: List[Dict[str, Any]] = []
        for bars in bars_by_ticker.values():
            if len(bars) < 2:
                continue
            closes = [float(b.get("close", 0.0) or 0.0) for b in bars]
            for i in range(1, len(bars) - 1):
                prev_c, cur_c, next_c = closes[i - 1], closes[i], closes[i + 1]
                if prev_c <= 0 or cur_c <= 0:
                    continue
                ret = (cur_c - prev_c) / prev_c
                open_p = float(bars[i].get("open", prev_c) or prev_c)
                samples.append({
                    "features": {
                        "quant.volatility": abs(ret),
                        "quant.downward_pressure": 1.0 if cur_c < open_p else 0.0,
                        "quant.upward_pressure": 1.0 if cur_c > open_p else 0.0,
                        "quant.is_anomaly": 1.0 if abs(ret) > 0.03 else 0.0,
                        "tracker.sentiment": 0.0,
                        "tracker.authenticity": 0.5,
                        "tracker.institutional_shift": 0.5,
                        "tracker.debt": 0.0,
                        "tracker.revenue": 0.0,
                    },
                    "outcome": 1 if next_c > cur_c else 0,
                })
        return self.train_from_samples(samples)

    def _apply_ml_prediction(self, derived_facts: Dict[str, Any]) -> None:
        if self.ml_model is None:
            derived_facts["ml_active"] = False
            return
        vec = np.array([self._vectorize(derived_facts)], dtype=float)
        prob_win = float(self.ml_model.predict_proba(vec)[0][1])
        coefs = self.ml_model.named_steps["logisticregression"].coef_[0]
        top_features = {
            k: round(float(c), 4)
            for k, c in sorted(zip(FEATURE_KEYS, coefs), key=lambda x: abs(x[1]), reverse=True)[:3]
        }
        derived_facts["ml_active"] = True
        derived_facts["ml_confidence"] = round(prob_win, 4)
        derived_facts["ml_direction"] = "UP" if prob_win >= 0.5 else "DOWN"
        derived_facts["ml_feature_contributions"] = top_features
        self.trace_log.append({
            "type": "ML_PREDICTION",
            "ml_confidence": derived_facts["ml_confidence"],
            "ml_direction": derived_facts["ml_direction"],
            "top_features": top_features,
        })

    def backward_chain(self, goal_condition: str, post_mortem_facts: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Backward Chaining: Invoked by CRITIC after trade execution/losses:
        starts with goal HypothesisFailed(trade_id) and walks back the causal tree:
        - Did QUANT miscalculate or underestimate volatility?
        - Was TRACKER news contradictory / outdated?
        - Did BANKER violate risk sizing or leverage limit?
        Returns diagnostic findings to log critiques and adapt confidence weights.
        """
        findings = []
        trade_id = post_mortem_facts.get("trade_id", "UNKNOWN")

        # Causal Branch 1: Did QUANT underestimate or miscalculate volatility?
        volatility = post_mortem_facts.get("quant_volatility", 0.0)
        expected_range = post_mortem_facts.get("expected_move_pct", 0.0)
        actual_loss = post_mortem_facts.get("loss_pct", 0.0)

        if volatility > 0.04 or abs(actual_loss) > (expected_range * 1.25):
            findings.append({
                "goal": goal_condition,
                "cause": "UNDERESTIMATED_QUANT_VOLATILITY",
                "detail": f"Quant volatility was {volatility:.3f}, but price experienced an anomaly move of {actual_loss:.2f}% (exceeding expected move of {expected_range:.2f}%)",
                "penalize_agent": "QUANT",
                "recommended_weight_adjustment": -0.15
            })

        # Causal Branch 2: Was TRACKER news contradictory or sentiment inverted?
        sentiment = post_mortem_facts.get("tracker_sentiment", 0.0)
        direction = post_mortem_facts.get("hypothesis_direction", "NEUTRAL")
        action = post_mortem_facts.get("hypothesis_action", "HOLD")

        if (action == "BUY" or direction in ["BULLISH", "LONG"]) and sentiment < -0.15:
            findings.append({
                "goal": goal_condition,
                "cause": "NEWS_SENTIMENT_CONTRADICTION",
                "detail": f"Hypothesis went LONG/BUY despite Tracker news pins having negative sentiment of {sentiment:.2f}",
                "penalize_agent": "HYPOTHESIST",
                "recommended_weight_adjustment": -0.20
            })
        elif (action == "SHORT" or direction in ["BEARISH", "SHORT"]) and sentiment > 0.15:
            findings.append({
                "goal": goal_condition,
                "cause": "NEWS_SENTIMENT_CONTRADICTION",
                "detail": f"Hypothesis went SHORT despite Tracker news pins having positive sentiment of {sentiment:.2f}",
                "penalize_agent": "HYPOTHESIST",
                "recommended_weight_adjustment": -0.20
            })

        # Causal Branch 3: Did BANKER violate risk limit or over-allocate?
        allocated_pct = post_mortem_facts.get("banker_allocation_pct", 0.0)
        max_allowed_risk = post_mortem_facts.get("user_max_risk_pct", 0.05)
        if allocated_pct > (max_allowed_risk * 1.5):
            findings.append({
                "goal": goal_condition,
                "cause": "EXCESSIVE_BANKER_POSITION_SIZING",
                "detail": f"Banker allocated {allocated_pct*100:.1f}% capital, which violated user risk limit of {max_allowed_risk*100:.1f}%",
                "penalize_agent": "BANKER",
                "recommended_weight_adjustment": -0.15
            })

        if not findings:
            findings.append({
                "goal": goal_condition,
                "cause": "MACRO_REGIME_UNEXPECTED_SHIFT",
                "detail": f"All initial agent premises held, but market experienced sudden regime shift during trade execution.",
                "penalize_agent": "HYPOTHESIST",
                "recommended_weight_adjustment": -0.05
            })

        self.trace_log.append({
            "type": "BACKWARD_CHAIN_RESOLUTION",
            "goal": goal_condition,
            "trade_id": trade_id,
            "findings_count": len(findings),
            "findings": findings
        })

        return findings
