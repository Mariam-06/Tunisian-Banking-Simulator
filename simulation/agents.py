from mesa import Agent
import numpy as np
from scipy import stats  # kept for parity / future use
from dataclasses import dataclass
from typing import Dict, List, Tuple, Optional
import warnings, os
warnings.filterwarnings("ignore")

# -------------------- Fast Dev Control --------------------
def _fast_mc(default_n: int) -> int:
    """
    Allow fast dev mode by capping Monte Carlo iterations via env var FAST_MC_N.
    If FAST_MC_N is not set or invalid, fall back to default.
    """
    try:
        n = int(os.getenv("FAST_MC_N", "").strip())
        if n >= 1:
            return n
    except Exception:
        pass
    return default_n

# -------------------- Monte Carlo Configuration --------------------
@dataclass
class MonteCarloConfig:
    n_simulations: int = 1000
    confidence_level: float = 0.95
    random_seed: Optional[int] = None

# -------------------- Behavioral State Distribution Models --------------------
class BehaviorDistributions:
    """Probabilistic models for agent behaviors using Monte Carlo methods"""

    @staticmethod
    def digital_adoption_probability(agent_traits: dict, market_conditions: dict, event_effects: dict) -> float:
        """Monte Carlo simulation of digital adoption probability"""
        n_sims = _fast_mc(500)
        probabilities = []

        # Agent characteristics
        dm = agent_traits.get('digital_maturity', 0.55)
        tech_sens = agent_traits.get('tech_sensitivity', 0.60)
        age_factor = 1.0 - (agent_traits.get('age', 45) - 25) / 50  # Younger = more digital
        satisfaction = agent_traits.get('satisfaction', 0.75)

        # Market volatility factors
        economic_uncertainty = market_conditions.get('volatility_index', 0.1)
        competitive_pressure = market_conditions.get('competitor_strength', 0.5)

        # Event impacts with uncertainty
        campaign_boost = event_effects.get('campaign_impact', 0.0)
        price_sensitivity = event_effects.get('price_delta', 0.0)

        for _ in range(n_sims):
            dm_sample = np.random.beta(dm * 10, (1 - dm) * 10)
            tech_sample = np.random.normal(tech_sens, 0.1)
            satisfaction_sample = np.random.beta(satisfaction * 8, (1 - satisfaction) * 8)

            econ_shock = np.random.normal(0, economic_uncertainty)
            market_impact = 1 + econ_shock - 0.3 * competitive_pressure

            receptivity = np.random.gamma(2, 0.5)
            campaign_effect = campaign_boost * receptivity * (0.5 + 0.5 * dm_sample)

            price_effect = price_sensitivity * np.random.exponential(1) * market_impact

            base_prob = (
                dm_sample * 0.4 +
                tech_sample * 0.3 +
                satisfaction_sample * 0.2 +
                age_factor * 0.1
            )

            interaction_bonus = dm_sample * tech_sample * 0.15
            market_penalty = (1 - satisfaction_sample) * competitive_pressure * 0.2

            final_prob = (
                base_prob +
                campaign_effect +
                price_effect +
                interaction_bonus -
                market_penalty
            ) * market_impact

            probabilities.append(np.clip(final_prob, 0.0, 0.95))

        return float(np.mean(probabilities))

    @staticmethod
    def churn_probability(agent_traits: dict, market_conditions: dict, event_shocks: dict) -> float:
        """Monte Carlo simulation of churn probability with complex dependencies"""
        n_sims = _fast_mc(500)
        churn_probs = []

        # Core agent factors
        satisfaction = agent_traits.get('satisfaction', 0.75)
        loyalty = agent_traits.get('regional_loyalty', 0.5)
        tenure = agent_traits.get('tenure_years', 3)
        bad_years = agent_traits.get('bad_years', 0)

        # Market conditions
        competitor_strength = market_conditions.get('competitor_activity', 0.3)
        market_volatility = market_conditions.get('market_stress', 0.1)

        # Event shocks
        service_disruption = event_shocks.get('service_impact', 0.0)
        price_shock = event_shocks.get('pricing_shock', 0.0)

        for _ in range(n_sims):
            sat_sample = np.random.beta(satisfaction * 12, (1 - satisfaction) * 12)
            sat_drift = np.random.normal(0, 0.02)
            current_satisfaction = np.clip(sat_sample + sat_drift, 0.05, 0.98)

            loyalty_decay = np.random.exponential(0.95) ** (tenure / 5)
            effective_loyalty = loyalty * loyalty_decay

            competitor_pull = (
                competitor_strength *
                np.random.weibull(1.5) *
                (1 - effective_loyalty)
            )

            dissatisfaction_accumulation = bad_years * 0.04 * np.random.gamma(2, 1)

            stress_multiplier = 1 + market_volatility * np.random.chisquare(2) / 4

            shock_impact = (
                abs(service_disruption) * np.random.exponential(1) +
                abs(price_shock) * np.random.lognormal(0, 0.5)
            )

            if current_satisfaction < 0.4:
                base_hazard = 0.06 * np.random.pareto(1.5)
            elif current_satisfaction < 0.6:
                base_hazard = 0.04 * np.random.gamma(2, 0.7)
            else:
                base_hazard = 0.01 * np.random.exponential(0.8)

            churn_hazard = (
                base_hazard +
                competitor_pull +
                dissatisfaction_accumulation +
                shock_impact
            ) * stress_multiplier

            final_churn = 1.0 - np.exp(-max(churn_hazard, 0.0))
            final_churn = np.clip(final_churn, 0.0, 0.22)

            churn_probs.append(final_churn)

        return float(np.mean(churn_probs))

    @staticmethod
    def satisfaction_evolution(current_sat: float, agent_traits: dict,
                               market_conditions: dict, service_quality: dict) -> float:
        """Monte Carlo simulation of satisfaction evolution"""
        n_sims = _fast_mc(300)
        new_satisfactions = []

        expectations = agent_traits.get('expectations_level', 0.7)
        adaptability = agent_traits.get('adaptability', 0.6)

        service_reliability = service_quality.get('reliability_score', 0.8)
        innovation_rate = service_quality.get('innovation_pace', 0.5)
        competitive_benchmark = market_conditions.get('market_standard', 0.75)

        for _ in range(n_sims):
            satisfaction_momentum = current_sat + np.random.normal(0, 0.03)

            service_experience = np.random.beta(service_reliability * 10, (1 - service_reliability) * 10)
            innovation_satisfaction = np.random.gamma(innovation_rate * 5, 1) / 5

            expectation_gap = service_experience - expectations + np.random.normal(0, 0.05)

            competitive_gap = service_experience - competitive_benchmark
            relative_satisfaction = competitive_gap * np.random.exponential(0.8)

            adaptation_buffer = adaptability * np.random.beta(2, 3)

            experience_weight = 0.3 * np.random.uniform(0.5, 1.5)
            momentum_weight = 1 - experience_weight

            new_sat = (
                momentum_weight * satisfaction_momentum +
                experience_weight * (expectation_gap + relative_satisfaction) +
                adaptation_buffer * 0.1
            )

            new_satisfactions.append(np.clip(new_sat, 0.1, 0.95))

        return float(np.mean(new_satisfactions))

# -------------------- Helper functions with enhanced realism --------------------
def enhanced_channel_utilities(dm: float, market_conditions: dict) -> dict:
    """Enhanced channel utility calculation with market effects"""
    mobile_base = 0.2 + 0.6 * (1 / (1 + np.exp(-10 * (dm - 0.5))))
    online_base = 0.3 + 0.4 * (1 / (1 + np.exp(-8 * (dm - 0.6))))
    branch_base = 0.8 - 0.6 * dm

    digital_infrastructure = market_conditions.get('digital_quality', 0.8)
    branch_availability = market_conditions.get('branch_density', 0.7)

    mobile_util = mobile_base * (0.5 + 0.5 * digital_infrastructure) * np.random.uniform(0.9, 1.1)
    online_util = online_base * digital_infrastructure * np.random.uniform(0.85, 1.15)
    branch_util = branch_base * branch_availability * np.random.uniform(0.95, 1.05)

    return {
        "mobile": float(np.clip(mobile_util, 0.05, 0.95)),
        "online": float(np.clip(online_util, 0.05, 0.95)),
        "branch": float(np.clip(branch_util, 0.05, 0.95))
    }

def monte_carlo_takeup_delta(campaign_uplift: float, price_elasticity: float,
                             apr_bonus_bps: float, market_context: dict) -> float:
    """Monte Carlo simulation for product takeup with market interactions"""
    n_sims = _fast_mc(200)
    deltas = []

    for _ in range(n_sims):
        campaign_eff = np.random.beta(2, 3) * campaign_uplift

        market_stress = market_context.get('economic_stress', 0.1)
        stress_multiplier = 1 + market_stress * np.random.chisquare(2) / 4
        price_impact = price_elasticity * (apr_bonus_bps / 10000.0) * stress_multiplier

        campaign_price_synergy = campaign_eff * abs(price_impact) * 0.1

        base_adoption = market_context.get('current_adoption', 0.1)
        network_effect = 0.02 * np.log(1 + 10 * base_adoption) * np.random.exponential(1)

        total_delta = campaign_eff + price_impact + campaign_price_synergy + network_effect
        deltas.append(np.clip(total_delta, -0.3, 0.6))

    return float(np.mean(deltas))

# Backward-compat utility adapters
def channel_utilities(dm: float):
    return enhanced_channel_utilities(dm, {'digital_quality': 0.8, 'branch_density': 0.7})

def to_mix(u):
    s = sum(u.values())
    return {k: float(np.clip(v / s, 0, 1)) for k, v in u.items()}

def takeup_delta(campaign_uplift: float, price_elasticity: float, apr_bonus_bps: float):
    market_context = {'economic_stress': 0.1, 'current_adoption': 0.15}
    return monte_carlo_takeup_delta(campaign_uplift, price_elasticity, apr_bonus_bps, market_context)

# -------------------- Enhanced Agent Classes --------------------
class EnhancedBankingAgent(Agent):
    """Banking agent with Monte Carlo decision-making"""

    def __init__(self, unique_id, model, attributes):
        # IMPORTANT: do NOT call super().__init__(unique_id, model)
        self.unique_id = unique_id
        self.model = model

        self.mc_config = MonteCarloConfig()
        self.behavior_model = BehaviorDistributions()
        self._decision_history = []
        self.attributes = dict(attributes)
        self._init_enhanced_traits()

    def _init_enhanced_traits(self):
        """Initialize agent with enhanced trait distributions"""
        if 'digital_maturity' not in self.attributes:
            if np.random.random() < 0.3:
                self.attributes['digital_maturity'] = float(np.clip(np.random.beta(8, 2), 0.7, 0.98))
            else:
                self.attributes['digital_maturity'] = float(np.clip(np.random.beta(2, 5), 0.05, 0.6))

        self.attributes.setdefault('expectations', float(np.clip(np.random.gamma(3, 0.25), 0.3, 1.0)))
        self.attributes.setdefault('adaptability', float(np.clip(np.random.beta(3, 2), 0.2, 0.9)))
        self.attributes.setdefault('risk_tolerance', float(np.clip(np.random.exponential(0.4), 0.1, 0.8)))

        self._tenure = 0
        self._market_memory = []

    def make_probabilistic_decision(self, decision_type: str, context: dict) -> Tuple[bool, float, dict]:
        """Make a decision using Monte Carlo simulation. Returns (decision, confidence, diagnostics)"""
        if decision_type == "product_adoption":
            prob = self.behavior_model.digital_adoption_probability(
                agent_traits=self.get_agent_traits(),
                market_conditions=context.get('market', {}),
                event_effects=context.get('events', {})
            )
        elif decision_type == "churn":
            prob = self.behavior_model.churn_probability(
                agent_traits=self.get_agent_traits(),
                market_conditions=context.get('market', {}),
                event_shocks=context.get('shocks', {})
            )
        else:
            prob = 0.5

        decision = np.random.random() < prob
        confidence = min(0.95, 2 * abs(prob - 0.5))
        diagnostics = {'probability': prob, 'confidence': confidence, 'decision_type': decision_type, 'factors_considered': len(context)}
        self._decision_history.append(diagnostics)
        return decision, confidence, diagnostics

    def get_agent_traits(self) -> dict:
        """Extract agent traits for Monte Carlo simulation"""
        return {
            'digital_maturity': self.attributes.get('digital_maturity', 0.55),
            'satisfaction': self.attributes.get('satisfaction', 0.75),
            'tech_sensitivity': self.attributes.get('tech_sensitivity', 0.60),
            'regional_loyalty': self.attributes.get('regional_loyalty', 0.50),
            'price_elasticity': self.attributes.get('price_elasticity', 0.35),
            'bad_years': self.attributes.get('bad_years', 0),
            'tenure_years': getattr(self, '_tenure', 3),
            'age': self.attributes.get('age', 45),
            'expectations_level': self.attributes.get('expectations', 0.7),
            'adaptability': self.attributes.get('adaptability', 0.6)
        }
    
    def maybe_apply_retention_offer(self):
        """
        If RL is enabled and agent is at risk, pick an offer level via bandit
        and apply a small satisfaction boost (the treatment).
        Arms: 0=None, 1=Low, 2=Medium, 3=High.
        """
        if not getattr(self.model, "rl_enabled", False):
            return
        if self.attributes.get("churned"):
            return

        # simple risk heuristic; you can refine later
        sat = float(self.attributes.get("satisfaction", 0.75))
        bad_years = int(self.attributes.get("bad_years", 0))
        at_risk = (sat < 0.60) or (bad_years >= 1)
        if not at_risk:
            return

        seg = str(self.attributes.get("SEGMENT", "retail")).lower()
        policy = self.model.retention_policy(seg)
        arm = policy.select()               # choose an action
        self._retention_action = arm        # remember to learn at year end

        # treatment effect: conservative satisfaction boost by arm
        boost = [0.00, 0.02, 0.04, 0.08][arm]
        self.attributes["satisfaction"] = float(min(0.98, sat + boost))


    # -------------------- Event & Yearly Logic --------------------
    def consider_event(self, event: dict):
        """Enhanced event processing with Monte Carlo impact assessment"""
        if self.attributes.get("churned"):
            return

        market_context = {
            'economic_stress': getattr(self.model, '_economic_stress', 0.1),
            'competitor_activity': getattr(self.model, '_competitor_pressure', 0.3),
            'digital_quality': 0.8,
            'current_adoption': 0.15
        }

        event_type = str(event.get("type", "")).lower().strip()

        if event_type == "product_launch":
            product = event.get("product", "DigitalSavings")
            if product not in self.attributes.get("products", []):
                event_effects = {
                    'campaign_impact': float(event.get("campaign_uplift", 0.0)),
                    'price_delta': float(event.get("apr_bonus_bps", 0)) / 10000.0
                }
                decision, confidence, _ = self.make_probabilistic_decision(
                    "product_adoption",
                    {'market': market_context, 'events': event_effects}
                )
                if decision:
                    self.attributes.setdefault("products", []).append(product)
                    sat_boost = 0.01 + 0.02 * confidence
                    self.attributes["satisfaction"] = min(1.0, self.attributes.get("satisfaction", 0.75) + sat_boost)

        elif event_type in ("digital_disruption", "digital_push"):
            dm_boost = float(event.get("delta_dm", 0.02))
            current_dm = self.attributes.get("digital_maturity", 0.55)
            s_curve_multiplier = 4 * current_dm * (1 - current_dm)
            actual_boost = dm_boost * s_curve_multiplier * np.random.uniform(0.5, 2.0)
            self.attributes["digital_maturity"] = min(0.98, current_dm + actual_boost)

        elif event_type == "competitor_branch":
            service_impact = float(event.get("pull_strength", 0.15))
            event_shocks = {'service_impact': service_impact, 'pricing_shock': 0.0}
            churn_decision, _confidence, _ = self.make_probabilistic_decision(
                "churn", {'market': market_context, 'shocks': event_shocks}
            )
            # Apply churn if decided (previously ignored)
            if churn_decision and not self.attributes.get("churned", False):
                self.attributes["churned"] = True
            # Satisfaction penalty even if not churning
            loyalty = self.attributes.get("regional_loyalty", 0.5)
            sat_impact = -0.05 * (1 - loyalty) * np.random.uniform(0.5, 1.5) * (1 + 1.2 * service_impact)
            self.attributes["satisfaction"] = max(0.1, self.attributes.get("satisfaction", 0.75) + sat_impact)

        elif event_type == "macro_shock":
            # e.g., {"type":"macro_shock","sat_drop":0.03,"rate_delta":0.60}
            sat_drop = float(event.get("sat_drop", 0.02))
            rate_delta = float(event.get("rate_delta", 0.0)) / 100.0  # pp -> fraction

            cur_sat = float(self.attributes.get("satisfaction", 0.75))
            self.attributes["satisfaction"] = float(max(0.1, cur_sat * (1.0 - sat_drop)))

            event_shocks = {
                'service_impact': 0.2 * sat_drop + 0.5 * max(0.0, rate_delta),
                'pricing_shock': max(0.0, rate_delta)
            }
            churn_decision, _confidence, _ = self.make_probabilistic_decision(
                "churn", {'market': market_context, 'shocks': event_shocks}
            )
            if churn_decision and not self.attributes.get("churned", False):
                self.attributes["churned"] = True

        elif event_type == "price_change":
            # e.g., {"type":"price_change","rate_delta":-0.40}
            rate_delta = float(event.get("rate_delta", 0.0)) / 100.0
            cur_sat = float(self.attributes.get("satisfaction", 0.75))
            # cheaper -> happier; more expensive -> less happy
            self.attributes["satisfaction"] = float(np.clip(cur_sat + (-rate_delta) * 0.15, 0.1, 0.98))
            event_shocks = {'service_impact': 0.0, 'pricing_shock': rate_delta}
            churn_decision, _confidence, _ = self.make_probabilistic_decision(
                "churn", {'market': market_context, 'shocks': event_shocks}
            )
            if rate_delta > 0 and churn_decision and not self.attributes.get("churned", False):
                self.attributes["churned"] = True

    def update_satisfaction(self, econ: dict):
        """Enhanced satisfaction evolution with Monte Carlo"""
        if self.attributes.get("churned"):
            return

        current_sat = float(self.attributes.get("satisfaction", 0.75))

        service_quality = {
            'reliability_score': 0.85,
            'innovation_pace': 0.6,
            'cost_competitiveness': 0.7
        }

        market_conditions = {
            'market_standard': 0.75,
            'volatility_index': abs(float(econ.get("INFLATION", 6.0)) - 6.0) / 10.0
        }

        new_satisfaction = self.behavior_model.satisfaction_evolution(
            current_sat, self.get_agent_traits(), market_conditions, service_quality
        )
        self.attributes["satisfaction"] = float(new_satisfaction)

    def check_churn(self):
        """Enhanced churn decision with Monte Carlo"""
        if self.attributes.get("churned"):
            return

        market_conditions = {
            'competitor_activity': getattr(self.model, '_competitor_pressure', 0.3),
            'market_stress': getattr(self.model, '_economic_stress', 0.1)
        }
        event_shocks = {'service_impact': 0.0, 'pricing_shock': 0.0}

        # RL retention offer (optional)
        self.maybe_apply_retention_offer()

        churn_decision, _confidence, _diag = self.make_probabilistic_decision(
            "churn", {'market': market_conditions, 'shocks': event_shocks}
        )
        if churn_decision:
            self.attributes["churned"] = True

    def end_of_year(self):
        # Bandit learning: was the retention action successful?
        if hasattr(self, "_retention_action"):
            seg = str(self.attributes.get("SEGMENT", "retail")).lower()
            success = not bool(self.attributes.get("churned", False))  # stayed = success
            self.model.retention_policy(seg).update(self._retention_action, success)
            del self._retention_action


# Corporate agent (inherits safe init chain)
class EnhancedCorporateAgent(EnhancedBankingAgent):
    """Corporate agent with different behavioral parameters"""

    def __init__(self, unique_id, model, attributes):
        EnhancedBankingAgent.__init__(self, unique_id, model, attributes)
        self.attributes['risk_tolerance'] = float(
            np.clip(self.attributes.get('risk_tolerance', 0.3) * 0.7, 0.1, 0.6)
        )
        self.attributes['expectations'] = float(
            np.clip(self.attributes.get('expectations', 0.7) + 0.1, 0.4, 1.0)
        )

# Backward compatibility aliases
BankingAgent = EnhancedBankingAgent
CorporateAgent = EnhancedCorporateAgent
