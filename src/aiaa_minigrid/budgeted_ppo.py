"""PPO with an optional exact interaction budget (SB3 2.7.1)."""

from stable_baselines3 import PPO
from sb3_contrib import RecurrentPPO
from sb3_contrib.common.recurrent.buffers import RecurrentRolloutBuffer


class ExactBudget:
    def __init__(self, *args, exact_budget=True, **kwargs):
        self.exact_budget = exact_budget
        self.policy_update_step = 0
        self.update_rollout_sizes = []
        self.run_control = None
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
            buffer_kwargs = dict(getattr(self, "rollout_buffer_kwargs", {}))
            buffer_class = type(rollout_buffer)
            if isinstance(rollout_buffer, RecurrentRolloutBuffer):
                buffer_kwargs["hidden_state_shape"] = (
                    steps, *rollout_buffer.hidden_state_shape[1:]
                )
            rollout_buffer = buffer_class(
                steps,
                self.observation_space,
                self.action_space,
                device=self.device,
                gamma=self.gamma,
                gae_lambda=self.gae_lambda,
                n_envs=env.num_envs,
                **buffer_kwargs,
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
        if self.run_control is not None:
            self.run_control.after_update(self)

    def _excluded_save_params(self):
        return super()._excluded_save_params() + ["run_control"]


class BudgetedPPO(ExactBudget, PPO):
    """Feed-forward PPO with exact-budget scheduling."""


class BudgetedRecurrentPPO(ExactBudget, RecurrentPPO):
    """LSTM PPO preserving the upstream recurrent buffer and timeout handling."""

    def train(self):
        # Observe the upstream samples without changing sequence generation or RNGs.
        buffer = self.rollout_buffer
        original_get = buffer.get
        lengths = []
        padding = []

        def measured_get(batch_size=None):
            for sample in original_get(batch_size):
                mask = sample.mask
                valid = int(mask.sum().item())
                n_sequences = sample.lstm_states.pi[0].shape[1]
                lengths.append(valid / n_sequences)
                padding.append(1 - valid / mask.numel())
                yield sample

        buffer.get = measured_get
        # ExactBudget.train invokes the control after the completed update.
        try:
            super().train()
        finally:
            del buffer.get
            if lengths:
                self.logger.record("train/mean_sequence_length", sum(lengths) / len(lengths))
                self.logger.record("train/padding_fraction", sum(padding) / len(padding))


def model_class_for(method):
    return {
        "baseline": BudgetedPPO,
        "frame_stack": BudgetedPPO,
        "capacity_control": BudgetedPPO,
        "recurrent": BudgetedRecurrentPPO,
        "recurrent_mixed": BudgetedRecurrentPPO,
    }[method]
