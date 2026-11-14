# Experiment Protocol

The partner's 2026-11-10 comparison is specified in
[`MEMORY_EXPERIMENTS.md`](MEMORY_EXPERIMENTS.md). Its additional frame-stack,
capacity and size-exposure experiments are retained as separate comparisons.
The 2026-11-14 integration preserves their settings and the main branch's
module layout; result cohorts from different hosts remain separate.

This document defines the MiniGrid baseline and controlled-comparison protocol.
It follows Sections 2 and 3.1 of the course handbook. The seed values, evaluation
split, metric definitions, and uncertainty method below are team protocol
choices; they are not additional requirements imposed by the handbook.

Last updated: 2026-11-12.

Status: the baseline training path has passed 4,672-step and 51,776-step
validation runs on Windows, including exact-budget updates, fixed-seed
evaluation, checkpoint saving, and final-model reload. Formal 1,000,000-step
baseline runs for seeds 0, 1, and 2 are now complete and checked; per-seed results
and sample-standard-deviation summaries are recorded in
[`ENVIRONMENT_VALIDATION.md`](ENVIRONMENT_VALIDATION.md#three-seed-baseline-results).
The three runs include one with zero final success. The team has selected a
recurrent policy as the primary modification; the two-LSTM implementation and
configuration are now specified below. The local seed-1 comparison is recorded
in [its case study](results/summary/seed1_comparison/REPORT.md); the complete
three-seed recurrent comparison on the WSL host remains pending; the partner's
separate macOS cohort is documented in `MEMORY_EXPERIMENTS.md` and README. The earlier 10,240-step smoke run is also an installation check,
not a reported full-budget experiment. Freeze and commit
the applicable configuration and protocol before reported runs; record later
changes in `docs/DECISIONS.md`.

## Baseline

- Environment: `MiniGrid-DoorKey-6x6-v0`, with the default environment reward,
  action space, layout generation, and episode time limit (360 steps).
- Observation and wrappers: the default partial 7x7x3 object/color/state
  observation, extracted with `ImgObsWrapper`. Use `Monitor` for episode logs
  and SB3's vector-environment/image-transpose wrappers as needed. The baseline
  policy receives no global position, full map, or extra task-state features.
- Algorithm and architecture: Stable-Baselines3 PPO with `CnnPolicy` and the
  official-tutorial feature extractor in `src/models/cnn.py`: three
  2x2 convolutions with 16, 32, and 64 channels and ReLU activations, followed by
  flattening and a 128-unit linear/ReLU feature layer. Keep the SB3 default
  policy/value heads and set `normalize_images=False`.
- Total environment steps per seed: exactly 1,000,000 training transitions.
  Evaluation transitions are counted separately and never used for learning.
  Start each seed from a fresh model; do not continue from a smoke checkpoint.
- Training seeds: 0, 1, and 2. Apply each seed consistently to model
  initialization, training-environment randomness, and supported random-number
  generators. Report all three runs, including unsuccessful runs.
- Checkpoint interval: every 50,000 training transitions, through 1,000,000.
  Also evaluate the initialized policy at step 0 for the learning-curve origin.
- Evaluation environments: use 6x6 for periodic development evaluation. Evaluate
  the final policy on both `MiniGrid-DoorKey-6x6-v0` and
  `MiniGrid-DoorKey-8x8-v0` (default 640-step episode limit). Transfer to 8x8 is
  zero-shot: no additional training or adaptation.
- Evaluation episode seeds: use the fixed lists specified below, shared across
  training seeds and methods.
- Deterministic or stochastic evaluation: deterministic action selection with
  `model.predict(..., deterministic=True)`; run complete episodes until
  termination or truncation. Training retains PPO's stochastic action sampling.
- Device and parallelism: CPU, one training environment, and one PyTorch thread.
  Use the same execution settings for the primary comparison. Record actual
  operating system, CPU, software versions, and code commit for every run.

### Fixed PPO configuration

These values preserve the optimization settings of the current smoke baseline.
They must be identical across the three baseline seeds.

| Parameter | Value |
|---|---|
| `learning_rate` | 0.0003 |
| `n_steps` | 2048 normally; final short rollout as specified below |
| `batch_size` | 64 |
| `n_epochs` | 10 |
| `gamma` | 0.99 |
| `gae_lambda` | 0.95 |
| `clip_range` | 0.2 |
| `clip_range_vf` | `null` |
| `normalize_advantage` | `true` |
| `ent_coef` | 0.0 |
| `vf_coef` | 0.5 |
| `max_grad_norm` | 0.5 |
| `use_sde` | `false` |
| `sde_sample_freq` | -1 |
| `target_kl` | `null` |

### Exact budget and checkpoint timing

For the baseline, collect 488 complete 2,048-step rollouts (999,424 transitions),
then one 576-step rollout and perform its PPO update. The final batch requires
correct rollout-buffer sizing, return/advantage computation, and bootstrapping;
do not pad the buffer, exceed the budget, or stop before training on the final
collected batch. This scheduling extension is implemented in
`src/algorithms/ppo.py` and has passed short-budget validation,
including the final 576-step update. Apply equivalent exact-budget accounting
to the recurrent method; its sequence and state handling require separate
validation.

At intermediate 50,000-step boundaries, save and evaluate the policy available
at that exact interaction count. A boundary may fall inside a rollout, so also
record how many training transitions have been incorporated into completed PPO
updates. Do not shorten every rollout just to align it with an evaluation.
At 1,000,000 steps, save and evaluate after the final PPO update; use this
post-update policy for both the learning-curve endpoint and final tests.

The reported model is the final policy, not the checkpoint with the highest
development or test score. Evaluation must use a separate environment and must
not modify the policy, training-environment state, or training random streams.

### Fixed evaluation episodes

| Split | Episode seeds (inclusive) | Environment | Episodes per policy |
|---|---|---|---|
| Development | 1000000-1000099 | 6x6 | 100 at step 0 and every 50,000 steps |
| Final test | 2000000-2000099 | 6x6 | 100 after training |
| Final test | 2000000-2000099 | 8x8 | 100 after training |

Reset every episode with its explicit seed, rather than seeding the environment
only once and allowing a continuing random stream. The lists are stored in
`configs/eval_seeds.json`; baseline and modification must read the same
lists. Seed-list separation does not guarantee distinct layouts in this small
environment. Do not use final-test results to select hyperparameters,
checkpoints, or the primary modification. Development runs and any additional
exploration must be disclosed separately from the primary comparison.

## Primary modification

- Method name: recurrent policy (team decision, 2026-11-05), corresponding to
  the handbook's memory improvement option. Compare the feed-forward CNN/PPO
  baseline with a PPO policy that uses recurrent memory over observation history.
- Hypothesis: the working hypothesis is that recurrent memory will improve
  final 6x6 success rate under the same 1,000,000-step budget by retaining useful
  information from earlier partial observations, such as previously seen key
  or door locations. Evaluate 8x8 zero-shot success as a secondary outcome.
  Additional parameters and sequence processing may increase training time or
  make learning harder; improved performance is a hypothesis, not an assumption.
  Freeze this hypothesis with the recurrent configuration before modified runs.
- Exactly one changed factor: replace the feed-forward policy with a recurrent
  policy using the same partial observations and CNN feature extractor. Add two
  independent single-layer LSTMs (128 hidden units each) after the shared CNN
  and before the actor and critic MLP heads. Use SB3-Contrib 2.7.0
  `RecurrentPPO` with `CnnLstmPolicy`, `shared_lstm=False`,
  `enable_critic_lstm=True`, and `share_features_extractor=True`.
  Frame stacking,
  curriculum, intrinsic rewards, and training randomization are not part of this
  primary intervention.
- Fixed factors: training budget, training seeds, evaluation episode lists,
  evaluation code, deterministic evaluation, final-model selection, original
  evaluation rewards, logging, and metric definitions. Keep architecture, PPO
  settings, training observations, and training environments fixed except where
  an explicitly documented change is necessary for recurrent sequence learning.
  Record those differences and both models' parameter counts; avoid attributing
  any observed benefit exclusively to memory without supporting evidence.
- Additional comparisons and memory-reset diagnostics are specified in
  `MEMORY_EXPERIMENTS.md`, `FOLLOWUP_PROTOCOL.md`, and `CURRICULUM_PROTOCOL.md`.
  Retain one primary baseline-versus-LSTM comparison.

The primary settings are stored in `configs/ppo_recurrent.json` (`ppo_lstm.json` remains a compatibility alias). Both MLP heads
remain `[64, 64]` with Tanh; the CNN remains unchanged with 128 output features.
Each LSTM is unidirectional with no dropout, receives only CNN features, and
maintains its own hidden and cell state. No previous action, reward or head
output is concatenated to its input. Parameter counts are 167,096 (baseline)
and 431,288 (recurrent); additional capacity is a limitation of attributing any
improvement specifically to memory.

All baseline PPO settings are explicit and unchanged, including `n_steps=2048`,
`batch_size=64`, `n_epochs=10`, learning rate 0.0003 and entropy coefficient 0.
RecurrentPPO preserves order within minibatch sequences, splits at episode and
environment boundaries, and pads sequences with a loss mask. With one training
environment, a sequence has at most 64 valid transitions per minibatch; this
is a truncated backpropagation horizon, not a hard limit on carried memory.
Hidden state continues across rollout boundaries within the same episode.
There is no separate sequence-length argument in SB3-Contrib 2.7.0.

`BudgetedRecurrentPPO` retains upstream sequence optimization and timeout
bootstrapping. It resizes the final rollout and all four state buffers to 576
steps so the final update uses exactly the one-million-step budget. It does not
reset the active memory when resizing. Both methods share the evaluator and
metric definitions. Keep CPU and thread settings fixed, and collect each
method's three formal seeds on the same host/environment for the primary
comparison. Validate state handling, exact-budget updates, checkpoint reload,
and timing before formal runs. Commit this configuration before reported runs;
do not use final-test results to choose among variants.

Recurrent training and evaluation must carry hidden state between steps of the
same episode and reset it at episode boundaries, including both termination and
truncation. Each fixed-seed evaluation episode starts with a fresh hidden state;
state must not leak between episodes, environments, or evaluation splits. An
evaluation must not alter the training policy's active recurrent state. Adapt
and validate the shared evaluation interface for this behavior while preserving
the baseline's feed-forward behavior and the same metric definitions.

## Reporting

- Primary metric: final-test episode success rate on 6x6. Also report final-test
  zero-shot success rate on 8x8. A successful DoorKey episode reaches the goal;
  with the original reward, the current evaluator detects this as
  `terminated and episode_return > 0`. Preserve termination and truncation flags.
- Secondary metrics: mean original episodic return, median steps among
  successful episodes, training AUC, steps to first 80% success, and wall-clock
  time, using the definitions below.
- Uncertainty calculation: calculate metrics separately for each training seed,
  then report the three-seed mean and sample standard deviation (`ddof=1`). Show
  individual seed results. For learning curves, show the three individual curves
  and their mean with a plus/minus one-standard-deviation band. This band is not
  a confidence interval. Do not treat 300 evaluation episodes as 300 independent
  training runs. For the primary comparison, also report per-seed paired
  differences (modified minus baseline) on the shared test episodes.
- Success and failure rollout selection: provide at least two success and two
  failure trajectories across the experiment, with the deterministic selection
  and provenance rules below.

### Metric definitions

| Metric | Definition |
|---|---|
| Success rate | Successful complete episodes divided by all evaluated episodes, including timeouts. Compute separately for each environment and seed. |
| Mean return | Arithmetic mean of complete-episode returns using the original environment reward, even if training later uses intrinsic rewards. |
| Median successful steps | Median episode length among successes for each seed/environment. If no episode succeeds, store `null` and display `N/A`. Show each seed's value; any aggregate over available medians must state the number of contributing seeds. |
| Training AUC | Trapezoidal integral of 6x6 development success rate against training steps, from 0 to 1,000,000, divided by 1,000,000. Use success fractions in [0, 1], so normalized AUC is also in [0, 1]. Compute per seed before aggregation. |
| Steps to first 80% success | First scheduled development evaluation with success rate at least 0.80. Resolution is 50,000 steps. Record `null` / `not reached within budget` if absent; report each seed and the number of seeds reaching the threshold. Do not substitute zero or 1,000,000 for a missing threshold crossing. |
| Wall-clock time | Record training time excluding evaluation, evaluation time, and their combined elapsed time, with the same timing boundaries for both methods. Record video-generation time separately. |

### Trajectories and demonstration video

Select from final-test episodes using the final policies. Within each outcome
(success/failure), order candidates by method (baseline, then primary
modification), environment (6x6, then 8x8), training seed, and episode seed, and
take the first two. Additional diagnostic cases may be selected with an explicit
reason; keep them separate from the prespecified examples and aggregate metrics.

If the final tests contain fewer than two examples of an outcome, disclose the
shortfall. Additional demonstration episodes may be recorded and labeled with
their seeds, but must not be inserted into final-test statistics. Never invent
a success or failure, or silently substitute a different checkpoint.

For each case, retain the method, training seed, model/checkpoint identifier,
environment ID, episode seed, original observations, actions, rewards, and
termination flags. Agent positions, directions, and key/door states may be
recorded for analysis, but must not be supplied as extra baseline policy inputs.
Explain the observed successful behavior or failure and link its trajectory and
video. A proposed cause must be distinguished from directly observed behavior.

Produce at least one 30-60 second demonstration video from separately rendered
rollouts. Use the same policy observations and action-selection rule as the
evaluation, and label any edited sequence or playback-speed change.

### Result files and reproducibility

- Keep complete per-run artifacts under `runs/<run_id>/`, including effective
  configuration, package/hardware metadata, source commit and dirty status,
  checkpoints, logs, raw evaluations, and summaries.
- Export reported per-episode data and provenance to `docs/results/raw/`. Include
  `method`, `train_seed`, `checkpoint_step`, `policy_update_step`, `eval_split`,
  `env_id`, `episode_seed`, `success`, `return`, `steps`, `terminated`, and
  `truncated`. Here `policy_update_step` means the number of collected training
  transitions incorporated into completed policy updates.
- Generate comparison tables in `docs/results/summary/` and figures in
  `docs/results/figures/` from raw data using versioned scripts. Never edit raw results
  manually. The final table must include both environments and all three seeds.
- Store videos under `artifacts/videos/` and trajectory data under
  `docs/results/raw/trajectories/`; document case analysis in the planned
  `docs/FAILURE_ANALYSIS.md`.
- Use `environment.yml` as the shared dependency specification, and record the
  actual installed versions for each reported environment. The user's current
  smoke run used Windows Conda; record that actual platform rather than claiming
  it ran under WSL. Do not assume that the environment name proves version parity.
- Update `docs/REPRODUCIBILITY.md`, `docs/CONTRIBUTIONS.md`, and `docs/AI_USE.md`
  as work is completed. Add verified commands to README once implemented.

## Implementation status

The baseline configuration and seed lists are connected to the training code.
The 4,672-step and 51,776-step Windows validation runs exercised final short
rollouts, initial/periodic/final evaluation, raw logging, timing, and final-model
reload. The latter also verified the 50,000-step checkpoint with
`policy_update_step=49152`. Validation evidence is retained locally in
`runs/ppo_20261105T030710728731Z_seed0/` and
`runs/ppo_20261105T031113624624Z_seed0/`; these ignored local artifacts are not
included by a repository clone.

Three-seed full-budget training and evaluation are complete and checked. The
documented statistics include seed 1's zero-success result. Aggregation, plots, memory-reset diagnostics and JSON/PNG/SVG trajectory export
are implemented. Video production and final report/presentation remain separate
deliverables.
The recurrent method is implemented with its own exact-budget adapter and a
shared state-aware evaluator. Regression and short-run validation evidence is
recorded in `ENVIRONMENT_VALIDATION.md`; the complete three-seed recurrent
comparison remains pending. Short validation runs do not support a claim of
improved performance. `analyze.py` now exports and plots one completed seed pair;
the seed-1 case study above separates its findings from cross-seed conclusions.
