import gymnasium as gym
import numpy as np
import torch
from minigrid.core.actions import Actions
from minigrid.core.constants import COLOR_TO_IDX, OBJECT_TO_IDX, STATE_TO_IDX
from sb3_contrib.common.recurrent.type_aliases import RNNStates

from src.algorithms.recurrent_ppo import BudgetedRecurrentPPO
from src.behavior import constrained_recurrent_action, local_action_mask
from src.envs import make_env
from src.experiments.next_experiments import create_maps, env_id, read_json
from src.models.cnn import MinigridFeaturesExtractor, OBSERVATION_CATEGORY_COUNTS
from src.local_planner import VisibleGoalPlanner, visible_route
from src.models.masked_policy import MaskedDoorKeyPolicy
from test_memory_experiments import new_model


def test_masked_recurrent_rollout_and_update_use_same_distribution(tmp_path):
    env = make_env(env_id(6))
    env.unwrapped.max_steps = 10
    model = BudgetedRecurrentPPO(
        MaskedDoorKeyPolicy, env, seed=4, device="cpu", n_steps=16,
        batch_size=8, n_epochs=1, policy_kwargs={
            "normalize_images": False,
            "features_extractor_class": MinigridFeaturesExtractor,
            "features_extractor_kwargs": {"observation_encoding": "one_hot"},
        },
    )
    try:
        obs, _ = env.reset(seed=6)
        encoded, _ = model.policy.obs_to_tensor(obs)
        encoded = torch.cat((encoded, torch.zeros_like(encoded)))
        memory = tuple(torch.zeros((1, 2, model.policy.lstm_actor.hidden_size)) for _ in range(2))
        starts = torch.ones(2)
        with torch.no_grad():
            actions, _, old_logp, _ = model.policy(encoded, RNNStates(memory, memory), starts)
            _, new_logp, entropy = model.policy.evaluate_actions(encoded, actions, RNNStates(memory, memory), starts)
        assert torch.allclose(old_logp, new_logp) and torch.isfinite(entropy).all()
        assert local_action_mask(obs)[actions[0].item()]
        model.learn(34)
        assert model.policy_update_step == 34
        model.save(tmp_path / "masked")
        restored = BudgetedRecurrentPPO.load(tmp_path / "masked", device="cpu")
        predicted, _ = restored.predict(obs, deterministic=True)
        assert local_action_mask(obs)[predicted.item()]
    finally:
        env.close()


def test_visible_goal_route_respects_door_state_and_discards_blocked_plan():
    obs = np.zeros((7, 7, 3), dtype=np.uint8)
    obs[3, 4] = (OBJECT_TO_IDX["goal"], 0, 0)
    obs[3, 5] = (OBJECT_TO_IDX["door"], 0, STATE_TO_IDX["locked"])
    assert not visible_route(obs)
    obs[3, 5, 2] = STATE_TO_IDX["open"]
    assert visible_route(obs) == (Actions.forward, Actions.forward)
    planner = VisibleGoalPlanner()
    assert planner(obs, Actions.left, True) == Actions.forward
    obs[3, 5, 0] = OBJECT_TO_IDX["wall"]
    assert planner(obs, Actions.right, False) == Actions.right


def test_visible_goal_planner_keeps_path_after_turn_and_resets_between_episodes():
    obs = np.zeros((7, 7, 3), dtype=np.uint8)
    obs[4, 6, 0] = OBJECT_TO_IDX["goal"]
    planner = VisibleGoalPlanner()
    assert planner(obs, Actions.left, True) == Actions.right
    obs[4, 6, 0] = OBJECT_TO_IDX["unseen"]
    obs[3, 5, 0] = OBJECT_TO_IDX["empty"]
    assert planner(obs, Actions.left, False) == Actions.forward
    assert planner(obs, Actions.left, True) == Actions.left


def test_one_hot_retains_every_category_including_carrying_cell():
    env = make_env(env_id(6))
    try:
        obs, _ = env.reset(seed=3)
    finally:
        env.close()
    obs[3, 6] = (OBJECT_TO_IDX["key"], COLOR_TO_IDX["yellow"], 0)
    obs = torch.from_numpy(obs).permute(2, 0, 1)[None].float()
    extractor = MinigridFeaturesExtractor(
        gym.spaces.Box(0, 255, shape=(3, 7, 7), dtype=np.uint8),
        observation_encoding="one_hot",
    )
    encoded = []
    hook = extractor.cnn[0].register_forward_pre_hook(lambda _, args: encoded.append(args[0]))
    try:
        assert extractor(obs).shape == (1, 128)
    finally:
        hook.remove()
    channels = encoded[0].split(OBSERVATION_CATEGORY_COUNTS, dim=1)
    for index, group in enumerate(channels):
        assert torch.all(group.sum(dim=1) == 1)
        assert torch.equal(group.argmax(dim=1), obs[:, index].long())


def test_local_mask_checks_front_cell_and_carried_key_color():
    img = np.zeros((7, 7, 3), dtype=np.uint8)
    img[3, 5] = (OBJECT_TO_IDX["door"], COLOR_TO_IDX["yellow"], STATE_TO_IDX["locked"])
    img[3, 6] = (OBJECT_TO_IDX["empty"], 0, 0)
    assert set(np.flatnonzero(local_action_mask(img))) == {Actions.left, Actions.right}
    img[3, 6] = (OBJECT_TO_IDX["key"], COLOR_TO_IDX["yellow"], 0)
    assert set(np.flatnonzero(local_action_mask(img))) == {Actions.left, Actions.right, Actions.toggle}
    img[3, 5, 2] = STATE_TO_IDX["open"]
    assert local_action_mask(img)[Actions.forward]
    img[3, 5] = (OBJECT_TO_IDX["empty"], 0, 0)
    assert local_action_mask(img)[Actions.drop]


def test_map_manifest_contains_disjoint_unique_layouts(tmp_path):
    create_maps(tmp_path)
    maps = read_json(tmp_path / "maps.json")
    for size in ("6", "8"):
        historical, dev, holdout = (
            {layout["sha256"] for layout in maps[split][size]}
            for split in ("historical", "development", "holdout")
        )
        assert len(dev) == len(holdout) == 100
        assert not (historical & dev or historical & holdout or dev & holdout)


def test_frozen_intervention_recovers_normal_action_and_lstm_state_with_all_actions_allowed():
    model = new_model("recurrent")
    env = make_env(env_id(8))
    try:
        observation, _ = env.reset(seed=123)
        started = np.ones(1, dtype=bool)
        ordinary, expected_state = model.predict(observation, episode_start=started, deterministic=True)
        action, state, proposed = constrained_recurrent_action(
            model, observation, None, started, np.ones(len(Actions), dtype=bool),
        )
        assert action == proposed == ordinary.item()
        for actual, expected in zip(state, expected_state, strict=True):
            assert np.array_equal(actual.numpy(), expected)
    finally:
        env.close()
        model.get_env().close()
