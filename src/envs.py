"""Shared observations and episode diagnostics for all memory experiments."""

import gymnasium as gym
import minigrid  # Registers the environments.
from minigrid.wrappers import ImgObsWrapper
from minigrid.envs.doorkey import DoorKeyEnv
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, VecFrameStack, VecTransposeImage


class MixedSizeDoorKeyEnv(DoorKeyEnv):
    """Uniformly sample 6x6 or 7x7 at episode reset, with a fixed local view."""

    def __init__(self, *args, warmup_steps=0, **kwargs):
        self.total_training_steps = 0
        self.warmup_steps = warmup_steps
        self.first_size7_episode_start_step = None
        super().__init__(*args, **kwargs)

    def _gen_grid(self, width, height):
        size = 6 if self.total_training_steps < self.warmup_steps else int(self.np_random.choice((6, 7)))
        self.width = self.height = size
        self.max_steps = 10 * size**2
        super()._gen_grid(size, size)

    def step(self, action):
        if self.width == 7 and self.first_size7_episode_start_step is None:
            self.first_size7_episode_start_step = self.total_training_steps + 1
        transition = super().step(action)
        self.total_training_steps += 1
        return transition


class EpisodeDiagnostics(gym.Wrapper):
    def __init__(self, env):
        super().__init__(env)
        self.steps_by_size = {}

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
        self.steps_by_size[base.width] = self.steps_by_size.get(base.width, 0) + 1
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
            "agent_position": list(map(int, base.agent_pos)),
            "agent_direction": int(base.agent_dir),
        }
        info["grid_size"] = base.width
        return observation, reward, terminated, truncated, info


def make_env(env_id, monitor_file=None, mixed_sizes=False, warmup_steps=0):
    filename = str(monitor_file) if monitor_file is not None else None
    base = MixedSizeDoorKeyEnv(size=6, warmup_steps=warmup_steps) if mixed_sizes else gym.make(env_id)
    return Monitor(ImgObsWrapper(EpisodeDiagnostics(base)), filename=filename,
                   info_keywords=("grid_size",))


def make_policy_env(env_id, method="baseline", monitor_file=None, mixed_sizes=False, warmup_steps=0):
    env = make_env(env_id, monitor_file, mixed_sizes, warmup_steps)
    if method != "frame_stack":
        return env
    vector = VecTransposeImage(DummyVecEnv([lambda: env]))
    return VecFrameStack(vector, n_stack=4, channels_order="first")
