from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Iterable, Optional, Tuple
from pathlib import Path
import os
import json
import numpy as np
import pandas as pd
from scipy import stats
import warnings
warnings.filterwarnings("ignore")

from .agents import EnhancedBankingAgent, EnhancedCorporateAgent

class ThompsonBandit:
    """Bernoulli Thompson Sampling with simple cost-aware sampling."""
    def __init__(self, n_arms: int, costs=None):
        self.a = np.ones(n_arms)   # successes
        self.b = np.ones(n_arms)   # failures
        self.costs = np.array(costs or [0.0] * n_arms, dtype=float)

    def select(self) -> int:
        # sample success rate for each arm and subtract cost “penalty”
        samples = np.random.beta(self.a, self.b) - self.costs
        return int(np.argmax(samples))

    def update(self, arm: int, success: bool):
        if success:
            self.a[arm] += 1.0
        else:
            self.b[arm] += 1.0

@dataclass
class MarketState:
    """Dynamic market conditions that affect all agents"""
    economic_stress: float = 0.1
    competitor_pressure: float = 0.3
    digital_infrastructure: float = 0.8
    regulatory_burden: float = 0.2
    market_volatility: float = 0.15
    innovation_pace: float = 0.5

@dataclass
class _Schedule:
    agents: List[EnhancedBankingAgent]

class MarketDynamics:
    """Handles market-level dynamics and cross-agent effects"""
    
    def __init__(self):
        self.state = MarketState()
        self.history = []
        self._trend_memory = []
        
    def update_market_conditions(self, econ_data: dict, events: List[dict]) -> None:
        """Update market state based on economic data and events"""
        # Economic stress from inflation and growth
        inflation = float(econ_data.get("INFLATION", 6.0)) / 100.0
        gdp_growth = float(econ_data.get("GDP_GROWTH", 3.0)) / 100.0
        
        stress_from_inflation = max(0, (inflation - 0.04) * 5)
        stress_from_recession = max(0, (0.01 - gdp_growth) * 10)
        self.state.economic_stress = np.clip(stress_from_inflation + stress_from_recession, 0, 1)
        
        # Market volatility increases with economic uncertainty
        self.state.market_volatility = 0.1 + 0.3 * self.state.economic_stress
        
        # Process events for market-level impacts
        competitor_impact = 0.0
        digital_push = 0.0
        
        for event in events:
            event_type = str(event.get("type", "")).lower()
            if "competitor" in event_type:
                competitor_impact += float(event.get("pull_strength", 0.15))
            elif "digital" in event_type:
                digital_push += float(event.get("delta_dm", 0.02))
            elif event_type == "macro_shock":
                # macro shock raises systemic stress
                self.state.economic_stress = float(np.clip(self.state.economic_stress + 0.1, 0.0, 1.0))
            elif event_type == "price_change":
                # cheaper prices slightly reduce competitive pressure; increases if more expensive
                rate_delta = float(event.get("rate_delta", 0.0)) / 100.0
                if rate_delta < 0:
                    competitor_impact = max(0.0, competitor_impact - 0.05 * (-rate_delta))
                else:
                    competitor_impact += 0.05 * rate_delta
        
        # Update market pressures with momentum
        momentum = 0.7  # Market conditions have persistence
        self.state.competitor_pressure = (
            momentum * self.state.competitor_pressure + (1 - momentum) * competitor_impact
        )
        
        # Digital infrastructure improves with push events
        if digital_push > 0:
            self.state.digital_infrastructure = min(1.0, self.state.digital_infrastructure + digital_push * 0.5)
        
        # Innovation pace responds to competitive pressure
        self.state.innovation_pace = np.clip(0.5 + 0.3 * self.state.competitor_pressure, 0.2, 0.9)
        
        # Store history
        self.history.append(dict(self.state.__dict__))
    
    def get_network_effects(self, agents: List[EnhancedBankingAgent], product: str) -> float:
        """Calculate network effects for product adoption"""
        if not agents:
            return 0.0
        total_agents = len([a for a in agents if not a.attributes.get("churned", False)])
        if total_agents == 0:
            return 0.0
            
        adopted = 0
        for agent in agents:
            if agent.attributes.get("churned", False):
                continue
            products = agent.attributes.get("products", [])
            if product in products:
                adopted += 1
                
        adoption_rate = adopted / total_agents
        
        # Network effect follows S-curve: stronger in middle adoption range
        network_multiplier = 4 * adoption_rate * (1 - adoption_rate)
        return 0.1 * network_multiplier  # Max 10% boost from network effects

class EnhancedKPICalculator:
    """Statistical KPI calculations with confidence intervals"""
    
    @staticmethod
    def calculate_with_uncertainty(values: List[float], weights: Optional[List[float]] = None) -> Tuple[float, float, float]:
        """Calculate mean with confidence intervals"""
        if not values:
            return float('nan'), float('nan'), float('nan')
        values = [v for v in values if not np.isnan(v)]
        if not values:
            return float('nan'), float('nan'), float('nan')
            
        if weights is not None:
            weights = weights[:len(values)]
            mean_val = np.average(values, weights=weights)
            variance = np.average((values - mean_val)**2, weights=weights)
            std_val = np.sqrt(variance)
        else:
            mean_val = np.mean(values)
            std_val = np.std(values, ddof=1) if len(values) > 1 else 0
            
        n = len(values)
        if n > 1:
            t_critical = stats.t.ppf(0.975, n-1)
            margin_error = t_critical * std_val / np.sqrt(n)
            ci_lower = mean_val - margin_error
            ci_upper = mean_val + margin_error
        else:
            ci_lower = ci_upper = mean_val
            
        return float(mean_val), float(ci_lower), float(ci_upper)

class BankingSimulation:
    """Enhanced simulation with Monte Carlo framework and market dynamics"""
    
    def __init__(self, agents_df: pd.DataFrame, econ_df: pd.DataFrame, scenario_path: str | Path):
        # Time management
        self.start_year = 2020
        self.current_year = self.start_year
        
        # Market dynamics
        self.market = MarketDynamics()
        
        # Economic data processing
        self._macro = self._process_economic_data(econ_df)
        
        # Event scheduling
        self.event_schedule: Dict[int, List[dict]] = self._load_events(scenario_path)
        
        # Agent creation with enhanced initialization
        self.schedule = self._create_enhanced_agents(agents_df)
        
        # KPI calculator
        self.kpi_calc = EnhancedKPICalculator()

        # ---- RL (optional) ----
        self.rl_enabled = bool(int(os.getenv("RL_ENABLE", "0")))  # OFF by default

        # One bandit per segment; costs approximate budget impact of offers
        self._ret_policies = {
            "retail": ThompsonBandit(n_arms=4, costs=[0.00, 0.01, 0.02, 0.04]),
            "corporate": ThompsonBandit(n_arms=4, costs=[0.00, 0.005, 0.015, 0.03]),
        }

        def retention_policy(self, segment: str) -> ThompsonBandit:
            s = (segment or "retail").lower()
            return self._ret_policies["corporate"] if s == "corporate" else self._ret_policies["retail"]

        
        # Tracking and analytics
        self._logs_this_year: List[dict] = []
        self._kpi_history = []
        self._market_state_history = []
        
    def _process_economic_data(self, econ_df: pd.DataFrame) -> Dict[str, Dict[int, float]]:
        """Enhanced economic data processing with volatility estimation"""
        macro_data: Dict[str, Dict[int, float]] = {}
        
        if econ_df is None or econ_df.empty:
            return macro_data
            
        df = econ_df.copy()
        
        # Handle index properly
        if not isinstance(df.index, pd.DatetimeIndex):
            if "Year" in df.columns:
                df["YEAR"] = pd.to_datetime(df["Year"], format="%Y", errors="coerce")
                df = df.set_index("YEAR")
            else:
                df.index = pd.to_datetime(df.index, errors="coerce")
        
        years = df.index.year
        
        # Process each economic indicator
        for col in df.columns:
            series_data = {}
            values = df[col].values
            
            if len(values) > 1:
                volatility = np.std(values, ddof=1)
                vol_key = f"{col}_VOLATILITY"
                macro_data[vol_key] = {}
            
            for i, (year, value) in enumerate(zip(years, values)):
                if pd.isna(year):
                    continue
                    
                year_int = int(year)
                if pd.notna(value):
                    series_data[year_int] = float(value)
                    if len(values) > 1:
                        macro_data[vol_key][year_int] = volatility
                else:
                    series_data[year_int] = 0.0
                    if len(values) > 1:
                        macro_data[vol_key][year_int] = volatility
                        
            macro_data[col] = series_data
            
        return macro_data
        
    def _create_enhanced_agents(self, agents_df: pd.DataFrame) -> _Schedule:
        """Create agents with enhanced trait initialization"""
        agents: List[EnhancedBankingAgent] = []
        
        for i, row in agents_df.reset_index(drop=True).iterrows():
            seg = self._normalize_segment(row.get("SEGMENT", "retail"))
            attrs = dict(row)
            
            attrs["SEGMENT"] = seg
            attrs["GOUVERNORAT"] = self._get_governorate(row)
            attrs["governorate"] = attrs["GOUVERNORAT"]
            
            ch = str(row.get("channel_preference", "Branch"))
            if ch not in ("Mobile", "Online", "Branch"):
                ch = "Branch"
            attrs["channel_preference"] = ch
            
            attrs["credit_need"] = self._safe_float(row.get("credit_need", 100_000), 100_000.0)

            if pd.notna(row.get("digital_maturity", np.nan)):
                attrs["digital_maturity"] = float(np.clip(float(row.get("digital_maturity")), 0.0, 1.0))

            attrs["satisfaction"] = np.clip(self._safe_float(row.get("satisfaction", 0.75), 0.75), 0.0, 1.0)
            attrs["churned"] = bool(row.get("churned", False))
            
            attrs["products"] = self._process_products(row.get("products", []))
            
            attrs["age"] = self._safe_float(row.get("age", np.random.normal(42, 12)), 42)
            attrs["income_percentile"] = np.clip(self._safe_float(row.get("income", np.random.exponential(0.5)), 0.5), 0.01, 0.99)
            
            if seg == "corporate":
                agent = EnhancedCorporateAgent(unique_id=int(i + 1), model=self, attributes=attrs)
            else:
                agent = EnhancedBankingAgent(unique_id=int(i + 1), model=self, attributes=attrs)
                
            agents.append(agent)
            
        return _Schedule(agents=agents)
        
    def _normalize_segment(self, segment) -> str:
        s = str(segment or "").strip().lower()
        if s in ("corp", "corporates", "corporate"):
            return "corporate"
        return "retail"
        
    def _get_governorate(self, row: pd.Series) -> str:
        for col in ("governorate", "GOUVERNORAT", "Governorate", "Gouvernorat"):
            if col in row and pd.notna(row[col]):
                return str(row[col]).strip()
        return "(UNKNOWN)"
        
    def _safe_float(self, value, default: float) -> float:
        try:
            v = float(value)
            return default if np.isnan(v) else v
        except (ValueError, TypeError):
            return default
            
    def _process_products(self, products) -> List[str]:
        if products is None or (isinstance(products, float) and np.isnan(products)):
            return []
        if isinstance(products, list):
            return [str(p) for p in products]
        if isinstance(products, str):
            return [p.strip() for p in products.replace(";", ",").split(",") if p.strip()]
        return [str(products)]
        
    def _load_events(self, scenario_path: str | Path) -> Dict[int, List[dict]]:
        """Load scenario events from JSON file"""
        events_by_year: Dict[int, List[dict]] = {}
        p = Path(scenario_path)
        if not p.exists():
            return events_by_year
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for year_str, events in data.items():
                    try:
                        year_int = int(year_str)
                        if isinstance(events, list):
                            events_by_year[year_int] = events
                    except ValueError:
                        continue
        except Exception:
            pass
        return events_by_year
        
    def _get_economic_data(self, year: int) -> Dict[str, float]:
        econ_data = {}
        for indicator, year_data in self._macro.items():
            econ_data[indicator] = float(year_data.get(year, 0.0))
        return econ_data
        
    def _get_events_for_year(self, year: int) -> List[dict]:
        return list(self.event_schedule.get(year, []))
        
    def _iter_agents(self, segment: str = None, active_only: bool = False) -> Iterable[EnhancedBankingAgent]:
        seg_filter = segment.lower() if segment else None
        for agent in self.schedule.agents:
            if seg_filter and str(agent.attributes.get("SEGMENT", "")).lower() != seg_filter:
                continue
            if active_only and agent.attributes.get("churned", False):
                continue
            yield agent
            
    # Enhanced KPI methods with statistical robustness
    def get_average_credit_demand(self, segment: str = None) -> Tuple[float, float, float]:
        agents = list(self._iter_agents(segment=segment, active_only=True))
        values = [a.attributes.get("credit_need", np.nan) for a in agents]
        return self.kpi_calc.calculate_with_uncertainty(values)
        
    def get_channel_share(self, channel: str, segment: str = None) -> Tuple[float, float, float]:
        agents = list(self._iter_agents(segment=segment, active_only=True))
        if not agents:
            return float('nan'), float('nan'), float('nan')
        channel_lower = channel.lower()
        if channel_lower == "mobile":
            values = [1.0 if a.attributes.get("channel_preference") == "Mobile" else 0.0 for a in agents]
        elif channel_lower == "online":
            values = [1.0 if a.attributes.get("channel_preference") == "Online" else 0.0 for a in agents]
        elif channel_lower == "branch":
            values = [1.0 if a.attributes.get("channel_preference") == "Branch" else 0.0 for a in agents]
        else:
            return float('nan'), float('nan'), float('nan')
        return self.kpi_calc.calculate_with_uncertainty(values)
        
    def get_churn_rate(self, segment: str = None) -> Tuple[float, float, float]:
        agents = list(self._iter_agents(segment=segment, active_only=False))
        if not agents:
            return float('nan'), float('nan'), float('nan')
        values = [1.0 if a.attributes.get("churned", False) else 0.0 for a in agents]
        return self.kpi_calc.calculate_with_uncertainty(values)
        
    def get_product_adoption_rate(self, product: str, active_only: bool = True, segment: str = None) -> Tuple[float, float, float]:
        agents = list(self._iter_agents(segment=segment, active_only=active_only))
        if not agents:
            return float('nan'), float('nan'), float('nan')
        product_lower = product.lower()
        values = []
        for agent in agents:
            products = agent.attributes.get("products", [])
            if isinstance(products, str):
                products = [p.strip() for p in products.replace(";", ",").split(",") if p.strip()]
            has_product = any(str(p).lower() == product_lower for p in products)
            values.append(1.0 if has_product else 0.0)
        return self.kpi_calc.calculate_with_uncertainty(values)
        
    def get_satisfaction_metrics(self, segment: str = None) -> Dict[str, Tuple[float, float, float]]:
        agents = list(self._iter_agents(segment=segment, active_only=True))
        if not agents:
            return {}
        satisfaction_values = [a.attributes.get("satisfaction", np.nan) for a in agents]
        overall = self.kpi_calc.calculate_with_uncertainty(satisfaction_values)
        dm_values = [(a.attributes.get("digital_maturity", 0.55), a.attributes.get("satisfaction", np.nan)) for a in agents]
        dm_values.sort(key=lambda x: x[0])
        n_agents = len(dm_values)
        q1_sat = [s for _, s in dm_values[:n_agents//4]]
        q4_sat = [s for _, s in dm_values[3*n_agents//4:]]
        return {
            "overall": overall,
            "low_digital": self.kpi_calc.calculate_with_uncertainty(q1_sat),
            "high_digital": self.kpi_calc.calculate_with_uncertainty(q4_sat)
        }
        
    def get_agent_states(self, include_churned: bool = True, year_label: int = None) -> List[dict]:
        year = int(year_label if year_label is not None else self.current_year)
        states = []
        for agent in self.schedule.agents:
            if not include_churned and agent.attributes.get("churned", False):
                continue
            channel_mix = agent.attributes.get("channel_mix", {})
            if channel_mix:
                mobile_share = float(channel_mix.get("mobile", 0.0))
            else:
                pref = agent.attributes.get("channel_preference", "Branch")
                mobile_share = 0.8 if pref == "Mobile" else 0.4 if pref == "Online" else 0.1
            products = agent.attributes.get("products", [])
            if isinstance(products, list):
                product_str = ";".join(sorted(set(str(p) for p in products)))
            else:
                product_str = str(products)
            state = {
                "agent_id": int(agent.unique_id),
                "year": year,
                "segment": str(agent.attributes.get("SEGMENT", "retail")).lower(),
                "governorate": str(agent.attributes.get("governorate", agent.attributes.get("GOUVERNORAT", "(UNKNOWN)"))),
                "channel_mobile_share": float(mobile_share),
                "credit_need": float(agent.attributes.get("credit_need", np.nan)),
                "churned": bool(agent.attributes.get("churned", False)),
                "products": product_str,
                "active": bool(not agent.attributes.get("churned", False)),
                "satisfaction": float(agent.attributes.get("satisfaction", np.nan)),
                "digital_maturity": float(agent.attributes.get("digital_maturity", np.nan))
            }
            states.append(state)
        return states
        
    def step(self):
        """Execute one simulation step with enhanced Monte Carlo logic"""
        year = int(self.current_year)
        econ_data = self._get_economic_data(year)
        events = self._get_events_for_year(year)
        
        # 1. Update market conditions
        self.market.update_market_conditions(econ_data, events)
        
        # Store market state in model for agent access
        self._economic_stress = self.market.state.economic_stress
        self._competitor_pressure = self.market.state.competitor_pressure
        
        # 2. Agent responses to macroeconomic conditions
        for agent in self.schedule.agents:
            if hasattr(agent, 'respond_to_economy'):
                agent.respond_to_economy(econ_data)
                
        # 3. Process scenario events with network effects + TARGETING
        def _event_matches_agent(ev: dict, ag) -> bool:
            # segment targeting
            tgt = ev.get("target")
            if tgt and str(tgt).lower() != "all":
                targets = tgt if isinstance(tgt, (list, tuple)) else [tgt]
                targets = [str(x).lower() for x in targets]
                seg = str(ag.attributes.get("SEGMENT", "")).lower()
                if seg not in targets:
                    return False
            # governorate targeting
            gscope = (ev.get("geo_scope") or {}).get("governorates")
            if gscope:
                gov = str(ag.attributes.get("governorate", ag.attributes.get("GOUVERNORAT", ""))).upper()
                if gov not in [str(g).upper() for g in gscope]:
                    return False
            return True

        for event in events:
            # Apply network effects for product launches
            if event.get("type") == "product_launch":
                product = event.get("product", "DigitalSavings")
                network_boost = self.market.get_network_effects(self.schedule.agents, product)
                event = dict(event)  # Don't modify original
                event["campaign_uplift"] = event.get("campaign_uplift", 0.0) + network_boost

            # Apply only to matching agents
            for agent in self.schedule.agents:
                if _event_matches_agent(event, agent):
                    agent.consider_event(event)
                
        # 4. Product evaluation decisions
        for agent in self.schedule.agents:
            if hasattr(agent, 'evaluate_products'):
                agent.evaluate_products()
                
        # 5. Satisfaction updates with market influence
        for agent in self.schedule.agents:
            agent.update_satisfaction(econ_data)
            
        # 6. Churn decisions
        for agent in self.schedule.agents:
            agent.check_churn()
            
        # 7. Agent evolution and drift
        for agent in self.schedule.agents:
            if hasattr(agent, 'enhanced_yearly_update'):
                agent.enhanced_yearly_update(econ_data)
                
        # 8. Clean up agent year effects
        for agent in self.schedule.agents:
            if hasattr(agent, 'end_of_year'):
                agent.end_of_year()
                
        # 9. Record snapshots and KPIs
        self._logs_this_year = self.get_agent_states(include_churned=True, year_label=year)
        
        kpis = {
            "year": year,
            "credit_demand": self.get_average_credit_demand(),
            "churn_rate": self.get_churn_rate(),
            "mobile_share": self.get_channel_share("mobile"),
            "digital_savings_adoption": self.get_product_adoption_rate("DigitalSavings"),
            "new_credit_card_adoption": self.get_product_adoption_rate("NewCreditCard"),
            "satisfaction": self.get_satisfaction_metrics()
        }
        self._kpi_history.append(kpis)
        
        market_state = dict(self.market.state.__dict__)
        market_state["year"] = year
        self._market_state_history.append(market_state)
        
        self.current_year += 1
        
    # Additional utility methods
    @property
    def events(self) -> Dict[int, List[dict]]:
        return self.event_schedule
        
    def get_kpi_history(self) -> List[dict]:
        return self._kpi_history
        
    def get_market_history(self) -> List[dict]:
        return self._market_state_history
        
    def get_simulation_summary(self) -> Dict[str, Any]:
        if not self._kpi_history:
            return {}
        final_kpis = self._kpi_history[-1]
        initial_kpis = self._kpi_history[0] if len(self._kpi_history) > 1 else final_kpis
        credit_change = (final_kpis["credit_demand"][0] - initial_kpis["credit_demand"][0]) / initial_kpis["credit_demand"][0] if initial_kpis["credit_demand"][0] > 0 else 0
        churn_change = final_kpis["churn_rate"][0] - initial_kpis["churn_rate"][0]
        mobile_change = final_kpis["mobile_share"][0] - initial_kpis["mobile_share"][0]
        return {
            "simulation_years": len(self._kpi_history),
            "total_agents": len(self.schedule.agents),
            "final_active_agents": len(self.schedule.agents) - sum(1 for a in self.schedule.agents if a.attributes.get("churned", False)),
            "credit_demand_change_pct": float(credit_change * 100),
            "churn_rate_change_pp": float(churn_change * 100),
            "mobile_adoption_change_pp": float(mobile_change * 100),
            "final_satisfaction": final_kpis["satisfaction"]["overall"][0],
            "market_volatility_avg": float(np.mean([ms["market_volatility"] for ms in self._market_state_history])),
            "events_processed": sum(len(events) for events in self.event_schedule.values())
        }
