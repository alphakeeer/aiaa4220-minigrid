"""PPO with an optional exact interaction budget (SB3 2.7.1)."""

from stable_baselines3 import PPO


class BudgetedPPO(PPO):
    def __init__(self, *args, exact_budget=True, **kwargs):
        self.exact_budget = exact_budget
        self.policy_update_step = 0
        self.update_rollout_sizes = []
        super().__init__(*args, **kwargs)

    def collect_rollouts(self, env, callback, rollout_buffer, n_rollout_steps):
        if env.num_envs != 1:
            raise ValueError("This baseline requires exactly one training environment")

        steps = n_rollout_steps
        if self.exact_budget:
            remaining = self._total_timesteps - self.num_timesteps
            steps = min(steps, remaining)

        if steps < 2:
            raise ValueError("A rollout must contain at least two transitions")

        # SB3 expects a full buffer. Allocate a smaller buffer for the last batch.
        if rollout_buffer.buffer_size != steps:
            rollout_buffer = self.rollout_buffer_class(
                steps,
                self.observation_space,
                self.action_space,
                device=self.device,
                gamma=self.gamma,
                gae_lambda=self.gae_lambda,
                n_envs=env.num_envs,
                **self.rollout_buffer_kwargs,
            )
            self.rollout_buffer = rollout_buffer

        return super().collect_rollouts(
            env, callback, rollout_buffer, steps
        )

    def train(self):
        # Retain SB3's PPO loss, optimizer, GAE and timeout handling.
        super().train()
        self.policy_update_step = self.num_timesteps
        self.update_rollout_sizes.append(self.rollout_buffer.buffer_size)