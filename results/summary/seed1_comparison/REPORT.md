# Seed 1 Case Study: Baseline PPO versus PPO-LSTM

Prepared on 2026-11-12. Scope: **one completed training seed per method**, on
the current Linux/WSL machine. This is a reference example for the later seed 0
and seed 2 comparisons, not the final three-seed project result.

For seed 1, adding separate actor/critic LSTMs increased final 8x8 zero-shot
success from **43% to 89%** and 6x6 success from **97% to 99%**. Late-training
development success was higher and less variable. These gains came with later
learning onset, a lower full-budget learning-curve AUC, longer successful 8x8
episodes, and **3.49 times the training time**. The result supports further
investigation of memory; it does not establish a universal improvement or
isolate memory from increased model capacity.

## 1. Runs and controlled comparison

| Item | Baseline | PPO-LSTM |
|---|---|---|
| Original run directory | `ppo_20261111T171514113271Z_seed1` | `ppo_lstm_20261111T174334863441Z_seed1` |
| Recorded Git commit | `2f9526dd2b4c5454e951f44c43d3d186201fefbc` | `e91dee91914d6282365ccf09c3efe59eacfe83eb` |
| Recorded working-tree state | Dirty | Dirty |
| Training seed | 1 | 1 |
| Architecture | Shared CNN; separate actor/critic MLPs | Same CNN; independent 1-layer, 128-unit actor/critic LSTMs; same MLP head architectures |
| Trainable parameters, counted from saved models | 167,096 | 431,288 |
| Training interactions / final update step | 1,000,000 / 1,000,000 | 1,000,000 / 1,000,000 |

Both runs train only on DoorKey 6x6 with the partial 7x7x3 symbolic observation,
original sparse reward, seven actions and 128-dimensional CNN features. Shared
settings include CPU, one environment, one PyTorch thread, learning rate 0.0003,
rollout size 2,048, minibatch size 64, ten optimization epochs and entropy
coefficient zero. All saved configuration fields agree except method/purpose
labels and the new recurrent-policy settings. Each run uses 488 full rollouts
and a final 576-step update, with finite changed parameters and verified reload.

Both metadata records identify WSL2 Linux x86_64, 32 logical CPUs, Python
3.11.18, PyTorch 2.5.1, NumPy 1.26.4, MiniGrid 3.1.0, Gymnasium 1.2.2,
Stable-Baselines3 2.7.1 and TensorBoard 2.20.0. The recurrent run additionally
uses SB3-Contrib 2.7.0. The CNN, environment-construction and baseline PPO source
hashes match. Shared evaluation/training infrastructure changed to support
memory; [baseline regression checks](../../../docs/ENVIRONMENT_VALIDATION.md#recurrent-implementation-validation)
confirmed identical short-run baseline weights and evaluation results.

The recorded commits and dirty flags are preserved. Neither commit alone
identifies the entire working tree used; saved configurations and source hashes
remain part of the provenance. These results are not the earlier teammate's
Windows seed-1 baseline, which was a different run.

## 2. Evaluation protocol

- Development: 100 fixed 6x6 episodes at initialization and every 50,000 training
  steps, using seeds `1000000-1000099` (21 checkpoints).
- Final test: 100 episodes each on 6x6 and 8x8, using seeds `2000000-2000099`.
  Both methods use the same episode seeds. No 8x8 training or adaptation occurs.
- Evaluation selects actions deterministically, resets memory between episodes,
  and does not update weights or contribute to the training interaction budget.
- Success means reaching the goal; timeouts count as failures. Success rate is
  successful episodes divided by all 100 evaluated episodes.
- Intermediate checkpoint labels count collected training transitions. The
  latest completed PPO update can be earlier (for example 499,712 at 500k).
  The 1M checkpoint is evaluated after its final update.

The analysis independently recomputed each checkpoint and final metric from
the 2,300 raw evaluation rows per run, checked the summaries and seed lists,
and matched final episodes by environment ID and episode seed.

## 3. Final policy results

![Final success rates](../../figures/seed1_comparison_final_success.png)

| Environment / metric | Baseline | PPO-LSTM | LSTM minus baseline |
|---|---:|---:|---:|
| 6x6 success | 97/100 (97%) | 99/100 (99%) | +2 percentage points |
| 6x6 mean return | 0.940550 | 0.953200 | +0.012650 |
| 6x6 median successful steps | 12 | 12 | 0 |
| 8x8 zero-shot success | 43/100 (43%) | 89/100 (89%) | +46 percentage points |
| 8x8 mean return | 0.420213 | 0.855955 | +0.435742 |
| 8x8 median successful steps | 16 | 23 | +7 |

The largest observed benefit is broader success on the larger, untrained map
size. The 6x6 difference is only two episodes on this fixed test set. The higher
8x8 success does not imply shorter paths: the median among successful episodes
increased. Mean return combines success frequency and the task's time penalty.

### Paired final episodes

| Environment | Both succeed | Baseline succeeds, LSTM fails | Baseline fails, LSTM succeeds | Both fail |
|---|---:|---:|---:|---:|
| 6x6 | 96 | 1 | 3 | 0 |
| 8x8 | 40 | 3 | 49 | 8 |

On 8x8, LSTM solves 49 baseline failures while losing three baseline successes,
giving the net gain of 46 episodes. It is not uniformly better on every layout.
Among the **40 episodes both methods solve**, median lengths are 16 steps for
baseline and 19.5 for LSTM; the median of the per-episode length differences is
**+3 steps**. Consequently, the longer successful episodes cannot be explained
only by adding previously unsolved cases. The observations support improved
success coverage with a path-efficiency cost; behavior-level causes require
trajectory inspection.

The [paired episode table](paired_episodes.csv) preserves every case, including
the reverse outcomes. Useful later diagnostics include 8x8 seed `2000000`
(baseline fails, LSTM succeeds) and `2000013` (baseline succeeds, LSTM fails).
No trajectory-level mechanism is claimed from these outcome records alone.

## 4. Learning dynamics and late-training stability

![Complete learning-curve comparison](../../figures/seed1_comparison_development.png)

The [complete LSTM curve](../../figures/ppo_lstm_seed1_development.png) replaces
the earlier 500k preview. Both methods have all 21 development points. At 1M,
development success is 94% for baseline and 100% for LSTM; these differ from
97% and 99% on the separate final-test seed list.

| Metric | Baseline | PPO-LSTM |
|---|---:|---:|
| First scheduled development success >=80% | 250,000 steps | 400,000 steps |
| Full-budget normalized development AUC | 0.6905 | 0.6540 |
| Mean success, 500k-1M checkpoints | 89.27% | 97.45% |
| Minimum / maximum success, 500k-1M | 70% / 99% | 94% / 100% |
| Population SD across those 11 checkpoints | 8.80 percentage points | 2.27 percentage points |

LSTM reaches the threshold 150k steps later and has an AUC lower by 0.0365.
Thus this run does **not** demonstrate better sample efficiency by either of
these prespecified measures. It demonstrates a tradeoff between slower learning
onset and stronger late-training performance.

The 500k-1M window was chosen during discussion after viewing early results.
Its mean, range and checkpoint SD are **exploratory descriptive statistics**.
Checkpoints are correlated and reuse the same development episodes; their SD
is not uncertainty across training seeds, a confidence interval or a test of
statistical significance. Report the full curves and AUC alongside this window.

## 5. Computational cost

| Measured cost | Baseline | PPO-LSTM | LSTM / baseline |
|---|---:|---:|---:|
| Training, excluding evaluation | 1,000.86 s (16.68 min) | 3,490.18 s (58.17 min) | 3.49x |
| Evaluation | 91.78 s (1.53 min) | 150.75 s (2.51 min) | 1.64x |
| Complete workflow | 1,092.67 s (18.21 min) | 3,640.97 s (60.68 min) | 3.33x |
| Training interactions per training second | 999.14 | 286.52 | 0.287x |
| Trainable parameters | 167,096 | 431,288 | 2.58x |

These completed-run times supersede earlier projections from short validation
runs. Training time includes rollout collection, optimization and logging/
checkpoint overhead while excluding evaluation. Terminal `time/fps` also
includes periodic evaluation time and is not an inference-latency benchmark.
Evaluation cost depends on both per-step inference and how long each policy's
episodes last. These are observed run times on the same host settings; machine
load was not controlled as in a dedicated performance benchmark.

## 6. What this case establishes and what remains open

This seed provides an example of higher 8x8 transfer success and steadier high
6x6 development performance after learning. It also documents worse measured
sample efficiency, higher compute cost and longer successful 8x8 behavior.

The comparison contains **one independently trained policy per method**. The
100 episode seeds and 21 checkpoints do not substitute for additional training
seeds, and seed numbers can produce repeated layouts. No cross-seed uncertainty
or statistical-significance claim is made. The recurrent model also has more
parameters; no memory-reset or matched-capacity control has yet isolated the
contribution of persistent memory. Aggregate outcomes do not establish that
the policy stores a map, remembers a door or avoids particular action loops.

Next, test LSTM training seed 0 against its retained failed baseline run
`ppo_20261111T164448451439Z_seed0`. Determine whether that independent training
run learns under the same budget; this report makes no prediction of success
for it. Keep the seed-1 result unchanged as a reference example, retain failures,
and complete seed 2 before making the course's three-seed claims. Follow-up
memory ablations and behavioral analysis are prioritized in
[the plan](../../../docs/PLAN.md).

## 7. Artifacts and regeneration

- [Final metrics](final_metrics.csv), [training/stability/time metrics](training_metrics.csv),
  [all development points](learning_curves.csv), [paired outcome counts](paired_outcomes.csv),
  [paired episodes](paired_episodes.csv), and [machine-readable analysis](analysis.json).
- Byte-preserving copies of each run's config, metadata, summary, evaluation
  seeds, episode evaluations and learning curve are under
  [`results/raw/seed1_comparison/`](../../raw/seed1_comparison/).
  The [manifest](../../raw/seed1_comparison/manifest.json) records source run
  paths and SHA-256 hashes. Original runs and checkpoints remain untouched.
- Plots are available as both PNG and SVG under `results/figures/`, including
  [the full LSTM SVG](../../figures/ppo_lstm_seed1_development.svg),
  [comparison SVG](../../figures/seed1_comparison_development.svg), and
  [final-success SVG](../../figures/seed1_comparison_final_success.svg).

From the repository root:

```bash
conda activate minigrid
python analyze.py --baseline runs/ppo_20261111T171514113271Z_seed1 --recurrent runs/ppo_lstm_20261111T174334863441Z_seed1
```

This validates the completed pair and regenerates exported data, numeric tables
and plots. It does not train/evaluate policies again or overwrite this written
interpretation. For a later seed, pass its matching two run directories; output
names follow the training seed automatically. Both final model archives must
be available to count their parameters. This is a single-seed comparison tool,
not a replacement for the pending three-seed aggregation.

Generated numeric files and images remain ignored by Git. This report is
trackable through an explicit `.gitignore` exception; sharing the
report with figures/data requires transferring those artifacts as well.
