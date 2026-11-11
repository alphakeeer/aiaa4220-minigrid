"""Create the shared partial-observation MiniGrid environments."""

import gymnasium as gym
import minigrid  # Registers environment IDs.
from minigrid.wrappers import ImgObsWrapper
from stable_baselines3.common.monitor import Monitor


def make_env(env_id, monitor_file=None):
    filename = str(monitor_file) if monitor_file is not None else None
    return Monitor(ImgObsWrapper(gym.make(env_id)), filename=filename)
