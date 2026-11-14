"""Upstream RecurrentPPO with exact budgets and sequence diagnostics."""

from sb3_contrib import RecurrentPPO

from src.algorithms.budget import ExactBudget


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
