"""Shared observations and episode diagnostics for all memory experiments."""

import gymnasium as gym
import minigrid  # Registers the environments.
from minigrid.wrappers import ImgObsWrapper
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, VecFrameStack, VecTransposeImage


class EpisodeDiagnostics(gym.Wrapper):
    def reset(self, **kwargs):
        observation, info = self.env.reset(**kwargs)
        self.first_key_step = None
        self.first_door_step = None
        self.door = next(
            cell for cell in self.unwrapped.grid.grid
            if cell is not None and cell.type == "door"
        )
        return observation, info

    def step(self, action):
        observation, reward, terminated, truncated, info = self.env.step(action)
        base = self.unwrapped
        if self.first_key_step is None and base.carrying is not None:
            self.first_key_step = base.step_count
        if self.first_door_step is None and self.door.is_open:
            self.first_door_step = base.step_count
        info["diagnostics"] = {
            "original_reward": float(reward),
            "terminated": bool(terminated),
            "truncated": bool(truncated),
            "first_key_step": self.first_key_step,
            "first_door_step": self.first_door_step,
        }
        return observation, reward, terminated, truncated, info


def make_env(env_id, monitor_file=None):
    filename = str(monitor_file) if monitor_file is not None else None
    return Monitor(ImgObsWrapper(EpisodeDiagnostics(gym.make(env_id))), filename=filename)


def make_policy_env(env_id, method="baseline", monitor_file=None):
    env = make_env(env_id, monitor_file)
    if method != "frame_stack":
        return env
    vector = VecTransposeImage(DummyVecEnv([lambda: env]))
    return VecFrameStack(vector, n_stack=4, channels_order="first")
