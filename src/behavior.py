"""Observation-only DoorKey action constraints and offline behavior metrics."""

from collections import Counter, deque

import numpy as np
import torch
from minigrid.core.actions import Actions
from minigrid.core.constants import OBJECT_TO_IDX, STATE_TO_IDX


def local_action_mask(observation):
    """Use the agent-relative MiniGrid image, including its carrying cell."""
    width, height, _ = observation.shape
    front, color, door_state = observation[width // 2, height - 2]
    carrying, carrying_color, _ = observation[width // 2, height - 1]
    return np.asarray(allowed_actions(front, color, door_state, carrying, carrying_color))


def allowed_actions(front, color, door_state, carrying, carrying_color):
    """Return action validity for NumPy scalars or batched tensors."""
    obj = OBJECT_TO_IDX
    door = front == obj["door"]
    unknown = front == obj["unseen"]
    empty = front == obj["empty"]
    hands_empty = carrying == obj["empty"]
    forward = ~((front == obj["wall"]) | (front == obj["key"]) | (door & (door_state != STATE_TO_IDX["open"])))
    pickup = hands_empty & (unknown | (front == obj["key"]))
    drop = ~hands_empty & (empty | unknown)
    toggle = unknown | (
        door & ((door_state != STATE_TO_IDX["locked"]) | ((carrying == obj["key"]) & (carrying_color == color)))
    )
    turn = door | ~door
    return turn, turn, forward, pickup, drop, toggle, ~turn


def constrained_recurrent_action(model, observation, state, episode_start, mask):
    policy = model.policy
    obs, _ = policy.obs_to_tensor(observation)
    if state is None:
        state = tuple(torch.zeros(policy.lstm_hidden_state_shape, device=model.device) for _ in range(2))
    with torch.no_grad():
        distribution, state = policy.get_distribution(
            obs, state, torch.as_tensor(episode_start, dtype=torch.float32, device=model.device),
        )
        logits = distribution.distribution.logits[0]
        action = logits.masked_fill(~torch.as_tensor(mask, device=model.device), -torch.inf).argmax()
    return int(action), state, int(logits.argmax())


class EpisodeBehavior:
    def __init__(self, env, trace=None):
        base = env.unwrapped
        self.position = tuple(map(int, base.agent_pos))
        self.recent = deque(maxlen=100)
        self.invalid = Counter()
        self.interventions = 0
        self.trace = trace
        if trace is not None:
            trace.update(
                initial_grid=base.grid.encode().tolist(),
                initial_position=list(self.position),
                initial_direction=int(base.agent_dir),
                steps=[],
            )

    def record(self, action, proposed, mask, info, reward):
        self.recent.append((self.position, action))
        if not mask[action]:
            self.invalid[Actions(action).name] += 1
        self.interventions += action != proposed
        next_position = tuple(info["agent_position"])
        if self.trace is not None:
            self.trace["steps"].append({
                "agent_position": list(self.position),
                "next_agent_position": list(next_position),
                "next_agent_direction": info["agent_direction"],
                "action": action,
                "proposed_action": proposed,
                "reward": reward,
                "first_key_step": info["first_key_step"],
                "first_door_step": info["first_door_step"],
            })
        self.position = next_position

    def summarize(self, success, truncated):
        positions, actions = zip(*self.recent)
        stagnant = len(positions) == 100 and len(set(positions)) == 1 and truncated and not success
        alternating = stagnant and all(
            {left, right} == {Actions.left, Actions.right} for left, right in zip(actions, actions[1:])
        )
        return {
            "stagnant_timeout": int(stagnant),
            "alternating_timeout": int(alternating),
            "mask_interventions": self.interventions,
            **{f"invalid_{action.name}": self.invalid[action.name] for action in Actions},
        }
