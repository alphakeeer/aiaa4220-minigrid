"""Regression checks for memory, exact budgets, evaluation and interruption."""

import copy
import json
import random
import sys
import time
import gymnasium as gym
import numpy as np
import pytest
import torch
from minigrid.wrappers import ImgObsWrapper
from stable_baselines3 import PPO
from stable_baselines3.common.logger import configure

from aiaa_minigrid.budgeted_ppo import BudgetedPPO, BudgetedRecurrentPPO
from aiaa_minigrid.control import RunControl, TrainingInterrupted, parse_deadline, run_supervised
from aiaa_minigrid.environments import make_env, make_policy_env
from aiaa_minigrid.model import MinigridFeaturesExtractor
from aiaa_minigrid.train import evaluate


torch.set_num_threads(1)
ENV_ID = "MiniGrid-DoorKey-6x6-v0"


def new_model(method, n_steps=16, env=None):
    env = env or make_policy_env(ENV_ID, method)
    kwargs = new_model_policy_kwargs()
    if method == "recurrent":
        kwargs.update(lstm_hidden_size=128, n_lstm_layers=1, shared_lstm=False,
                      enable_critic_lstm=True, net_arch={"pi": [64, 64], "vf": [64, 64]})
    cls = BudgetedRecurrentPPO if method == "recurrent" else BudgetedPPO
    model = cls("CnnLstmPolicy" if method == "recurrent" else "CnnPolicy", env,
                policy_kwargs=kwargs, n_steps=n_steps, batch_size=8, n_epochs=1, seed=7,
                device="cpu", exact_budget=True)
    model.experiment_method = method
    model.set_logger(configure(folder=None, format_strings=[]))
    return model


@pytest.mark.parametrize("method", ["baseline", "recurrent", "frame_stack"])
def test_short_rollout_reload_and_predictions(method, tmp_path):
    model = new_model(method)
    try:
        model.learn(34)
        assert model.num_timesteps == model.policy_update_step == 34
        assert model.update_rollout_sizes == [16, 16, 2]
        if method == "recurrent":
            assert model.rollout_buffer.hidden_state_shape == (2, 1, 1, 128)
        model.save(tmp_path / "model.zip")
        restored = type(model).load(tmp_path / "model.zip", device="cpu")
        assert restored.update_rollout_sizes == model.update_rollout_sizes
        assert restored.run_control is None
        for name, value in model.policy.state_dict().items():
            assert torch.equal(value, restored.policy.state_dict()[name])
        observations = [model.observation_space.sample() for _ in range(4)]
        states = [None, None]
        for index, obs in enumerate(observations):
            predictions = []
            for i, item in enumerate([model, restored]):
                if method == "recurrent":
                    action, states[i] = item.predict(obs, state=states[i], episode_start=np.array([index == 0]), deterministic=True)
                else:
                    action, _ = item.predict(obs, deterministic=True)
                predictions.append(action)
            np.testing.assert_array_equal(*predictions)
            if method == "recurrent":
                for left, right in zip(*states):
                    np.testing.assert_array_equal(left, right)
    finally:
        model.get_env().close()


def test_baseline_matches_upstream_updates():
    budgeted = new_model("baseline")
    upstream = None
    try:
        budgeted.learn(32)
        upstream = PPO("CnnPolicy", make_env(ENV_ID), seed=7, device="cpu", n_steps=16,
                       batch_size=8, n_epochs=1, policy_kwargs=budgeted.policy_kwargs)
        upstream.learn(32)
        for name, value in budgeted.policy.state_dict().items():
            assert torch.equal(value, upstream.policy.state_dict()[name]), name
    finally:
        budgeted.get_env().close()
        if upstream is not None:
            upstream.get_env().close()


def test_frame_order_reset_and_original_timeout():
    env = make_policy_env(ENV_ID, "frame_stack")
    raw = make_env(ENV_ID)
    try:
        env.seed(12)
        observation = env.reset()
        first, _ = raw.reset(seed=12)
        assert observation.shape == (1, 12, 7, 7)
        assert not observation[:, :9].any()
        np.testing.assert_array_equal(observation[0, 9:], first.transpose(2, 0, 1))
        observation, _, _, _ = env.step(np.array([0]))
        np.testing.assert_array_equal(observation[0, 6:9], first.transpose(2, 0, 1))
        # A new seeded episode must not retain the preceding episode's history.
        env.seed(13)
        assert not env.reset()[:, :9].any()
        env.envs[0].unwrapped.max_steps = 1
        observation, _, dones, infos = env.step(np.array([0]))
        assert dones[0]
        assert infos[0]["diagnostics"]["truncated"]
        assert not infos[0]["diagnostics"]["terminated"]
        assert not observation[:, :9].any()
    finally:
        env.close()
        raw.close()


def test_diagnostics_preserve_observations():
    plain = ImgObsWrapper(gym.make(ENV_ID))
    wrapped = make_env(ENV_ID)
    try:
        left, _ = plain.reset(seed=3)
        right, _ = wrapped.reset(seed=3)
        np.testing.assert_array_equal(left, right)
        for action in [0, 1, 2, 3, 5, 0, 2]:
            left = plain.step(action)
            right = wrapped.step(action)
            np.testing.assert_array_equal(left[0], right[0])
            assert left[1:4] == right[1:4]
    finally:
        plain.close()
        wrapped.close()


def test_episode_start_resets_both_states():
    model = new_model("recurrent")
    try:
        obs = model.observation_space.sample()
        state = (np.ones((1, 1, 128), dtype=np.float32), np.ones((1, 1, 128), dtype=np.float32))
        _, reset_state = model.predict(obs, state=state, episode_start=np.array([True]))
        _, fresh_state = model.predict(obs, state=None, episode_start=np.array([True]))
        _, kept_state = model.predict(obs, state=state, episode_start=np.array([False]))
        for left, right in zip(reset_state, fresh_state):
            np.testing.assert_array_equal(left, right)
        assert not np.array_equal(kept_state[0], fresh_state[0])
    finally:
        model.get_env().close()


@pytest.mark.parametrize("method", ["baseline", "recurrent", "frame_stack"])
def test_evaluation_isolation(method):
    model = new_model(method)
    try:
        model.learn(16)
        env_state = copy.deepcopy(model.get_env().envs[0].unwrapped.agent_pos)
        active_state = copy.deepcopy(getattr(model, "_last_lstm_states", None))
        python_state = random.getstate()
        numpy_state = np.random.get_state()
        torch_state = torch.get_rng_state().clone()
        was_training = model.policy.training
        rows = evaluate(model, ENV_ID, [1000000, 1000001], True)
        assert random.getstate() == python_state
        for left, right in zip(np.random.get_state(), numpy_state):
            np.testing.assert_array_equal(left, right)
        assert torch.equal(torch.get_rng_state(), torch_state)
        assert was_training == model.policy.training
        np.testing.assert_array_equal(env_state, model.get_env().envs[0].unwrapped.agent_pos)
        if method == "recurrent":
            for left_pair, right_pair in zip(active_state, model._last_lstm_states):
                for left, right in zip(left_pair, right_pair):
                    assert torch.equal(left, right)
        reversed_rows = evaluate(model, ENV_ID, [1000001, 1000000], True)
        assert rows == list(reversed(reversed_rows))
    finally:
        model.get_env().close()


def test_padding_values_do_not_change_update():
    env = make_env(ENV_ID)
    env.unwrapped.max_steps = 3
    original = new_model("recurrent", env=env)
    altered = None
    try:
        original.learn(16)
        altered = new_model("recurrent")
        altered.policy.load_state_dict(original.policy.state_dict())
        altered.policy.optimizer.load_state_dict(copy.deepcopy(original.policy.optimizer.state_dict()))
        altered.rollout_buffer = copy.deepcopy(original.rollout_buffer)
        altered._current_progress_remaining = original._current_progress_remaining
        altered.num_timesteps = original.num_timesteps
        state = np.random.get_state()
        original.train()
        original_get = altered.rollout_buffer.get
        padded_counts = []

        def changed_padding(batch_size=None):
            for sample in original_get(batch_size):
                masked = sample.mask == 0
                padded_counts.append(int(masked.sum()))
                for tensor in (sample.advantages, sample.returns, sample.old_log_prob, sample.old_values):
                    tensor[masked] = 10000
                yield sample

        altered.rollout_buffer.get = changed_padding
        np.random.set_state(state)
        altered.train()
        assert sum(padded_counts) > 0
        for name, value in original.policy.state_dict().items():
            assert torch.equal(value, altered.policy.state_dict()[name]), name
    finally:
        original.get_env().close()
        if altered is not None:
            altered.get_env().close()


@pytest.mark.parametrize("method", ["baseline", "recurrent", "frame_stack"])
def test_stop_after_completed_update(method, tmp_path):
    stop_file = tmp_path / "STOP"
    stop_file.touch()
    model = new_model(method)
    model.run_control = RunControl(tmp_path, stop_file=stop_file)
    try:
        with pytest.raises(TrainingInterrupted):
            model.learn(32)
        assert model.num_timesteps == model.policy_update_step == 16
        assert model.update_rollout_sizes == [16]
        assert json.loads((tmp_path / "status.json").read_text())["reason"] == "stop_file"
    finally:
        model.get_env().close()


def test_missing_and_expired_heartbeat(tmp_path):
    heartbeat = tmp_path / "heartbeat"
    control = RunControl(tmp_path, heartbeat=heartbeat, timeout=-1)
    assert control.stop_reason() == "missing_heartbeat"
    heartbeat.touch()
    assert control.stop_reason() == "expired_heartbeat"


def test_mixed_sizes_reproducible_and_partial():
    left = make_env(ENV_ID, mixed_sizes=True)
    right = make_env(ENV_ID, mixed_sizes=True)
    sizes = []
    try:
        for seed in range(100):
            a, _ = left.reset(seed=seed)
            b, _ = right.reset(seed=seed)
            np.testing.assert_array_equal(a, b)
            size = left.unwrapped.width
            sizes.append(size)
            assert a.shape == (7, 7, 3)
            assert size in {6, 7}
            assert left.unwrapped.max_steps == 10 * size**2
            left.step(0)
        assert set(sizes) == {6, 7}
        assert sum(left.get_wrapper_attr("steps_by_size").values()) == 100
    finally:
        left.close()
        right.close()


def test_mixed_method_evaluates_fixed_original_environments():
    model = new_model("recurrent")
    model.experiment_method = "recurrent_mixed"
    model.predict = lambda obs, **kwargs: (np.array(0), None)
    try:
        assert evaluate(model, ENV_ID, [4000000], True)[0]["steps"] == 360
        assert evaluate(model, "MiniGrid-DoorKey-8x8-v0", [4000000], True)[0]["steps"] == 640
    finally:
        model.get_env().close()


def test_capacity_matching():
    recurrent = new_model("recurrent")
    capacity = BudgetedPPO("CnnPolicy", make_env(ENV_ID), seed=7, device="cpu",
                          policy_kwargs={**new_model_policy_kwargs(), "net_arch": {"pi": [319, 319], "vf": [319, 319]}})
    try:
        recurrent_count = sum(p.numel() for p in recurrent.policy.parameters())
        capacity_count = sum(p.numel() for p in capacity.policy.parameters())
        assert recurrent_count == 431288
        assert capacity_count == 430766
        assert abs(capacity_count/recurrent_count - 1) < .002
    finally:
        recurrent.get_env().close()
        capacity.get_env().close()


def new_model_policy_kwargs():
    return {"features_extractor_class": MinigridFeaturesExtractor,
            "features_extractor_kwargs": {"features_dim": 128}, "normalize_images": False}


def test_deadline_timezone_and_soft_stop(tmp_path):
    assert parse_deadline("2026-11-10T18:00:00+08:00") == parse_deadline("2026-11-10T10:00:00+00:00")
    with pytest.raises(ValueError):
        parse_deadline("2026-11-10T18:00:00")
    assert RunControl(tmp_path, deadline=time.time()+119).stop_reason() == "deadline"
    assert RunControl(tmp_path, deadline=time.time()+180).stop_reason() is None


def test_deadline_backstop_terminates_uncooperative_child(tmp_path):
    control = RunControl(tmp_path, stop_file=tmp_path/"STOP", deadline=time.time()+5)
    started = time.monotonic()
    code = run_supervised([sys.executable, "-c", "import time; time.sleep(60)"],
                          tmp_path/"child.log", control, poll_seconds=.02)
    assert code == 2
    assert time.monotonic() - started < 3


def test_derived_csv_regeneration_preserves_append_default(tmp_path):
    from aiaa_minigrid.train import append_csv

    path = tmp_path / "derived.csv"
    rows = [{"method": "baseline", "success": 1}]
    append_csv(path, rows, overwrite=True)
    append_csv(path, rows, overwrite=True)
    assert len(path.read_text().splitlines()) == 2
    append_csv(path, rows)
    assert len(path.read_text().splitlines()) == 3
