# Configurations

Keep all reported-run settings in versioned configuration files. A configuration should identify the method, environment IDs, total step budget, checkpoint interval, training seeds, evaluation episode seeds, and any method-specific parameters.

Do not record a result without committing the configuration used to produce it.

## Available configurations

- `ppo_baseline_smoke.json`: the existing 10,240-step installation check, supported
  by the current training entry point.
- `ppo_baseline.json`: the formal baseline specification for 1,000,000 training
  steps per seed, checkpoints every 50,000 steps, and 100 episodes per evaluation.
  CNN and PPO settings match the smoke configuration.
- `ppo_lstm.json`: the primary recurrent method, with the same formal budget,
  PPO settings and evaluation lists. Adds independent actor/critic LSTMs, each
  with one layer and 128 hidden units, after the shared CNN.
- `eval_seeds.json`: explicit, ordered `development` and `final_test` episode
  seed lists, with 100 unique seeds each. Development uses 1000000-1000099;
  final tests use 2000000-2000099 for both 6x6 and 8x8.

The formal configuration adds these fields:

| Field | Meaning |
|---|---|
| `training_seeds` | The required independent runs: 0, 1, and 2. This list does not itself launch three runs. |
| `seed` | Default seed for a single invocation; select each required seed using `--seed`. |
| `eval_seeds_file` | Path relative to the configuration file's directory, not the terminal's working directory. |
| `eval_at_start` | Evaluate the initialized policy on the development split at step 0. |
| `eval_deterministic` | Use deterministic actions for every evaluation episode. |
| `exact_budget` | Enforce the training budget and update on the final short rollout, as specified in the protocol. |
| `n_envs` | One training environment for this baseline. |
| `method` | `baseline` (default for older configs) or `ppo_lstm`; selects the algorithm and output labels. |
| `purpose` | `baseline` or `primary` for formal runs; `smoke` or `validation` for functional checks. A changed CLI budget selects `validation`. |
| `recurrent` | Recurrent policy arguments: `lstm_hidden_size`, `n_lstm_layers`, `shared_lstm`, and `enable_critic_lstm`. The primary method requires separate actor/critic LSTMs. |

Use the development list for periodic 6x6 evaluation and the final-test list for
both final evaluation environments. Reset each episode with its explicit seed.
`eval_episodes` must equal each list's length; do not silently truncate or extend
the lists. The final-test lists are shared across training seeds and methods.

The formal configuration replaces the smoke configuration's `eval_seed_start`
with the two explicit lists. The training script supports both formats, loads
each formal evaluation split explicitly, and enforces the formal exact budget
through `BudgetedPPO` or `BudgetedRecurrentPPO`. A CLI budget override that changes `total_steps` marks the
run as `purpose: validation`; it does not modify this configuration file.

Run the formal configuration once per training seed. Full commands and the
short-budget validation checks are in the [root README](../README.md#run-the-full-baseline).

See `docs/EXPERIMENT_PROTOCOL.md` for metric definitions and checkpoint timing.

`ppo_lstm.json` explicitly retains `n_steps=2048`, `batch_size=64` and
`n_epochs=10`, rather than using different RecurrentPPO defaults. The rollout
length is not the memory horizon: recurrent state continues across rollouts
within an episode. Training backpropagates through contiguous sequences formed
inside minibatches, with padding masked out. There is no separate `seq_len`
setting in SB3-Contrib 2.7.0. The loader rejects singleton final minibatches,
which would make recurrent advantage normalization undefined.
