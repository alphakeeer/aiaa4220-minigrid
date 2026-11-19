"""Staged map sizes preserve the original recurrent warmup behavior."""

import pytest
import torch

from src.envs import make_env
from test_memory_experiments import ENV_ID, new_model


def test_curriculum_waits_for_warmup_before_size_changes():
    env = make_env(ENV_ID, mixed_sizes=True, warmup_steps=5)
    try:
        for seed in range(5):
            env.reset(seed=seed)
            assert env.unwrapped.width == 6
            env.step(0)
        sizes = []
        for seed in range(5, 30):
            env.reset(seed=seed)
            sizes.append(env.unwrapped.width)
            env.step(0)
        assert set(sizes) == {6, 7}
        assert env.unwrapped.total_training_steps == 30
        assert sum(env.get_wrapper_attr("steps_by_size").values()) == 30
    finally:
        env.close()


@pytest.mark.parametrize("method", ["baseline", "recurrent"])
def test_curriculum_warmup_matches_standard_updates(method):
    standard = new_model(method)
    staged = None
    try:
        standard.learn(32)
        staged = new_model(method, env=make_env(ENV_ID, mixed_sizes=True, warmup_steps=10000))
        staged.learn(32)
        for name, value in standard.policy.state_dict().items():
            assert torch.equal(value, staged.policy.state_dict()[name]), name
    finally:
        standard.get_env().close()
        if staged is not None:
            staged.get_env().close()
