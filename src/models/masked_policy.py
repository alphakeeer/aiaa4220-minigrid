"""Train and evaluate recurrent DoorKey PPO with the same legal actions."""

from contextlib import contextmanager

import torch
from minigrid.core.actions import Actions
from sb3_contrib.common.maskable.distributions import MaskableCategoricalDistribution
from sb3_contrib.common.recurrent.policies import RecurrentActorCriticCnnPolicy

from src.behavior import allowed_actions


class MaskedDoorKeyPolicy(RecurrentActorCriticCnnPolicy):
    @contextmanager
    def observation_mask(self, observations):
        width, height = observations.shape[2:]
        front, color, door_state = observations[:, :, width // 2, height - 2].unbind(dim=1)
        carrying, carrying_color, _ = observations[:, :, width // 2, height - 1].unbind(dim=1)
        self._observation_mask = torch.stack(
            allowed_actions(front, color, door_state, carrying, carrying_color), dim=1,
        )
        try:
            yield
        finally:
            del self._observation_mask

    def _get_action_dist_from_latent(self, latent_pi):
        distribution = MaskableCategoricalDistribution(len(Actions))
        distribution.proba_distribution(self.action_net(latent_pi))
        distribution.apply_masking(self._observation_mask)
        return distribution

    def forward(self, obs, lstm_states, episode_starts, deterministic=False):
        with self.observation_mask(obs):
            return super().forward(obs, lstm_states, episode_starts, deterministic)

    def evaluate_actions(self, obs, actions, lstm_states, episode_starts):
        with self.observation_mask(obs):
            return super().evaluate_actions(obs, actions, lstm_states, episode_starts)

    def get_distribution(self, obs, lstm_states, episode_starts):
        with self.observation_mask(obs):
            return super().get_distribution(obs, lstm_states, episode_starts)
