"""Regression checks for memory lifetime, exact budgets and experiment controls."""

import copy
import random
from argparse import Namespace

import numpy as np
import pytest
import torch
from stable_baselines3.common.callbacks import BaseCallback

from src.algorithms.recurrent_ppo import BudgetedRecurrentPPO
from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT, load_config
from src.envs import make_env
from src.evaluation import evaluate
from src.models.cnn import MinigridFeaturesExtractor


def read_config(name, steps=None):
    return load_config(Namespace(
        config=PROJECT_ROOT / "configs" / name, seed=None, total_steps=steps,
    ))


def make_model():
    torch.set_num_threads(1)
    env = make_env("MiniGrid-DoorKey-6x6-v0")
    # Exercise timeout resets and bootstrapping several times in a tiny run.
    env.unwrapped.max_steps = 5
    model = BudgetedRecurrentPPO(
        "CnnLstmPolicy", env, seed=0, device="cpu", n_steps=16,
        batch_size=8, n_epochs=1,
        policy_kwargs={
            "features_extractor_class": MinigridFeaturesExtractor,
            "features_extractor_kwargs": {"features_dim": 128},
            "normalize_images": False,
            "lstm_hidden_size": 128,
            "n_lstm_layers": 1,
            "shared_lstm": False,
            "enable_critic_lstm": True,
            "share_features_extractor": True,
            "net_arch": {"pi": [64, 64], "vf": [64, 64]},
        },
    )
    model.experiment_method = "ppo_lstm"
    return model


def test_primary_config_preserves_baseline_controls():
    baseline, seeds = read_config("ppo_baseline.json")
    recurrent, recurrent_seeds = read_config("ppo_lstm.json")
    assert seeds == recurrent_seeds
    for key, value in baseline.items():
        if key not in ("method", "purpose"):
            assert recurrent[key] == value, key
    assert read_config("ppo_lstm.json", 4672)[0]["purpose"] == "validation"
    with pytest.raises(ValueError, match="singleton minibatch"):
        read_config("ppo_lstm.json", 2048 + 65)


def test_exact_updates_train_both_lstm_branches_and_reload(tmp_path):
    model = make_model()
    before = {n: p.detach().clone() for n, p in model.policy.named_parameters()}

    class MemoryAtBoundary(BaseCallback):
        def _on_rollout_start(self):
            self.start_state = copy.deepcopy(self.model._last_lstm_states)

        def _on_step(self):
            return True

        def _on_rollout_end(self):
            buffer = self.model.rollout_buffer
            for name, expected in zip(
                ("hidden_states_pi", "cell_states_pi", "hidden_states_vf", "cell_states_vf"),
                (*self.start_state.pi, *self.start_state.vf),
            ):
                np.testing.assert_array_equal(getattr(buffer, name)[0], expected.cpu().numpy())
            if self.num_timesteps > 16:
                assert torch.count_nonzero(self.start_state.pi[0]) > 0
                assert torch.count_nonzero(self.start_state.vf[0]) > 0

    try:
        assert model.policy.lstm_actor is not model.policy.lstm_critic
        assert model.policy.pi_features_extractor is model.policy.vf_features_extractor
        assert sum(p.numel() for p in model.policy.parameters()) == 431288
        model.learn(38, callback=MemoryAtBoundary())
        assert model.num_timesteps == model.policy_update_step == 38
        assert model.update_rollout_sizes == [16, 16, 6]
        assert model.rollout_buffer.hidden_state_shape == (6, 1, 1, 128)
        for key in ("hidden_states_pi", "cell_states_pi", "hidden_states_vf", "cell_states_vf"):
            assert getattr(model.rollout_buffer, key).shape[0] == 6
        for prefix in ("features_extractor.", "lstm_actor.", "lstm_critic.",
                       "mlp_extractor.policy_net.", "mlp_extractor.value_net."):
            assert any(
                not torch.equal(before[n], p)
                for n, p in model.policy.named_parameters() if n.startswith(prefix)
            ), prefix
        assert all(torch.isfinite(p).all() for p in model.policy.parameters())

        archive = tmp_path / "model.zip"
        model.save(archive)
        restored = load_checkpoint(archive)
        assert isinstance(restored, BudgetedRecurrentPPO)
        assert restored.num_timesteps == restored.policy_update_step == 38
        for name, value in model.policy.state_dict().items():
            assert torch.equal(value, restored.policy.state_dict()[name])

        obs, _ = model.get_env().envs[0].reset(seed=123)
        state = None
        for _ in range(3):
            action, next_state = model.predict(obs, state=state, deterministic=True)
            saved_action, saved_state = restored.predict(obs, state=state, deterministic=True)
            np.testing.assert_array_equal(action, saved_action)
            for expected, actual in zip(next_state, saved_state):
                np.testing.assert_array_equal(expected, actual)
            state = next_state
        # A new episode must discard prior h AND c; continuing it must retain them.
        _, reset_state = model.predict(obs, state=state, episode_start=np.array([True]))
        _, fresh_state = model.predict(obs, state=None, episode_start=np.array([True]))
        _, continued_state = model.predict(obs, state=state, episode_start=np.array([False]))
        for reset, fresh in zip(reset_state, fresh_state):
            np.testing.assert_array_equal(reset, fresh)
        assert any(not np.array_equal(a, b) for a, b in zip(continued_state, fresh_state))
    finally:
        model.get_env().close()


@pytest.mark.parametrize("truncated", [False, True])
def test_evaluator_carries_memory_and_resets_every_episode(monkeypatch, truncated):
    calls = []

    class Episode:
        def reset(self, seed):
            self.steps = 0
            return np.zeros(1), {}

        def step(self, action):
            self.steps += 1
            done = self.steps == 3
            return np.zeros(1), float(done and not truncated), done and not truncated, done and truncated, {}

        def close(self):
            pass

    class Policy:
        training = True

        def set_training_mode(self, value):
            self.training = value

    class Model:
        policy = Policy()

        def predict(self, obs, state, episode_start, deterministic):
            calls.append((state, bool(episode_start[0])))
            return 0, (0 if state is None else state) + 1

    monkeypatch.setattr("src.evaluation.make_env", lambda _: Episode())
    rows = evaluate(Model(), "test", [10, 11], deterministic=True)
    assert calls == [(None, True), (1, False), (2, False)] * 2
    assert [r["steps"] for r in rows] == [3, 3]
    assert [r["success"] for r in rows] == [int(not truncated)] * 2


def test_mid_rollout_evaluation_does_not_change_training(monkeypatch):
    def short_env(env_id):
        env = make_env(env_id)
        env.unwrapped.max_steps = 5
        return env

    monkeypatch.setattr("src.evaluation.make_env", short_env)

    class EvaluateDuringRollout(BaseCallback):
        def _on_step(self):
            if self.num_timesteps != 21:
                return True
            before = copy.deepcopy(self.model._last_lstm_states)
            rng = (random.getstate(), np.random.get_state(), torch.get_rng_state())
            evaluate(self.model, "MiniGrid-DoorKey-6x6-v0", [42, 43], deterministic=False)
            for old_branch, new_branch in zip(before, self.model._last_lstm_states):
                for old, new in zip(old_branch, new_branch):
                    assert torch.equal(old, new)
            assert random.getstate() == rng[0]
            assert np.random.get_state()[0] == rng[1][0]
            np.testing.assert_array_equal(np.random.get_state()[1], rng[1][1])
            assert np.random.get_state()[2:] == rng[1][2:]
            assert torch.equal(torch.get_rng_state(), rng[2])
            return True

    control = make_model()
    try:
        control.learn(38)
        expected = {n: p.detach().clone() for n, p in control.policy.state_dict().items()}
    finally:
        control.get_env().close()
    evaluated = make_model()
    try:
        evaluated.learn(38, callback=EvaluateDuringRollout())
        for name, value in evaluated.policy.state_dict().items():
            assert torch.equal(value, expected[name]), name
    finally:
        evaluated.get_env().close()
