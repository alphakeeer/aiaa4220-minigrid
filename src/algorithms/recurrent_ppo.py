"""SB3-Contrib RecurrentPPO with the same exact budget as the baseline."""

from sb3_contrib import RecurrentPPO


class BudgetedRecurrentPPO(RecurrentPPO):
    def __init__(self, *args, exact_budget=True, **kwargs):
        self.exact_budget = exact_budget
        self.policy_update_step = 0
        self.update_rollout_sizes = []
        super().__init__(*args, **kwargs)

    def collect_rollouts(self, env, callback, rollout_buffer, n_rollout_steps):
        if env.num_envs != 1:
            raise ValueError("This experiment requires one training environment")

        steps = n_rollout_steps
        if self.exact_budget:
            steps = min(steps, self._total_timesteps - self.num_timesteps)
        if steps < 2:
            raise ValueError("A rollout must contain at least two transitions")

        if rollout_buffer.buffer_size != steps:
            # Resize observations AND all four actor/critic h/c state arrays.
            # Keep the live LSTM states: a rollout boundary is not an episode end.
            hidden_shape = (steps, *rollout_buffer.hidden_state_shape[1:])
            rollout_buffer = type(rollout_buffer)(
                steps,
                self.observation_space,
                self.action_space,
                hidden_shape,
                device=self.device,
                gamma=self.gamma,
                gae_lambda=self.gae_lambda,
                n_envs=env.num_envs,
            )
            self.rollout_buffer = rollout_buffer

        # Preserve upstream sequence handling, timeout bootstrapping and GAE.
        return super().collect_rollouts(env, callback, rollout_buffer, steps)

    def train(self):
        # Upstream handles sequence padding, loss masks and truncated BPTT.
        super().train()
        self.policy_update_step = self.num_timesteps
        self.update_rollout_sizes.append(self.rollout_buffer.buffer_size)
