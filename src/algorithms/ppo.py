"""Feed-forward PPO with exact-budget scheduling."""

from stable_baselines3 import PPO

from src.algorithms.budget import ExactBudget


class BudgetedPPO(ExactBudget, PPO):
    """Feed-forward PPO with exact-budget scheduling."""
