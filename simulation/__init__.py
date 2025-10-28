# simulation/__init__.py
# Keep the public surface tiny: only export the new simulation class.
from .model import BankingSimulation

__all__ = ["BankingSimulation"]
