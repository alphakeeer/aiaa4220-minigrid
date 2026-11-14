"""Policy method names and algorithm selection."""


def canonical_method(method):
    """Retain compatibility with main's original recurrent experiment name."""
    return "recurrent" if method == "ppo_lstm" else method


def model_class_for(method):
    from src.algorithms.ppo import BudgetedPPO
    from src.algorithms.recurrent_ppo import BudgetedRecurrentPPO

    classes = {
        "baseline": BudgetedPPO,
        "frame_stack": BudgetedPPO,
        "capacity_control": BudgetedPPO,
        "recurrent": BudgetedRecurrentPPO,
        "recurrent_mixed": BudgetedRecurrentPPO,
    }
    try:
        return classes[canonical_method(method)]
    except KeyError as error:
        raise ValueError(f"Unknown policy method: {method}") from error
