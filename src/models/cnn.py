"""MiniGrid CNN adapted from Farama's official Stable-Baselines3 tutorial.

Source: https://minigrid.farama.org/main/content/training/
The v3.1.0 reference and upstream license are retained in repos/Minigrid/.
"""

import gymnasium as gym
import torch
from minigrid.core.constants import COLOR_TO_IDX, OBJECT_TO_IDX, STATE_TO_IDX
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor
from torch import nn
from torch.nn.functional import one_hot


OBSERVATION_CATEGORY_COUNTS = tuple(
    max(mapping.values()) + 1 for mapping in (OBJECT_TO_IDX, COLOR_TO_IDX, STATE_TO_IDX)
)


class MinigridFeaturesExtractor(BaseFeaturesExtractor):
    def __init__(self, observation_space: gym.spaces.Box, features_dim: int = 128,
                 observation_encoding: str = "ordinal"):
        super().__init__(observation_space, features_dim)
        self.observation_encoding = observation_encoding
        channels, height, width = observation_space.shape
        if observation_encoding == "one_hot":
            if channels != len(OBSERVATION_CATEGORY_COUNTS):
                raise ValueError("One-hot encoding requires a three-channel MiniGrid observation")
            channels = sum(OBSERVATION_CATEGORY_COUNTS)
        self.cnn = nn.Sequential(
            nn.Conv2d(channels, 16, (2, 2)),
            nn.ReLU(),
            nn.Conv2d(16, 32, (2, 2)),
            nn.ReLU(),
            nn.Conv2d(32, 64, (2, 2)),
            nn.ReLU(),
            nn.Flatten(),
        )
        with torch.no_grad():
            # Preserve the original initialization path for existing experiments.
            sample = torch.as_tensor(observation_space.sample()[None]).float()
            if observation_encoding == "one_hot":
                sample = torch.zeros(1, channels, height, width)
            n_flatten = self.cnn(sample).shape[1]
        self.linear = nn.Sequential(nn.Linear(n_flatten, features_dim), nn.ReLU())

    def forward(self, observations: torch.Tensor) -> torch.Tensor:
        if getattr(self, "observation_encoding", "ordinal") == "one_hot":
            observations = torch.cat([
                one_hot(observations[:, index].long(), count).movedim(-1, 1)
                for index, count in enumerate(OBSERVATION_CATEGORY_COUNTS)
            ], dim=1).to(observations.dtype)
        return self.linear(self.cnn(observations))
