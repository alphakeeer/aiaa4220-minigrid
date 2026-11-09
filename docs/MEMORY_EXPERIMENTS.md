# Memory experiments

Frozen comparison specification, 2026-11-10. The primary intervention is a
recurrent policy. Four-frame stacking is an additional memory comparison.
The existing Windows results remain historical evidence. The new comparison
uses nine fresh local runs on the same macOS ARM64 host and installed runtime.

## Methods and fixed conditions

All methods use DoorKey 6x6 training, the original sparse reward, partial image
observations, the existing 128-feature CNN, and the baseline PPO configuration.
Each trains seeds 0, 1, and 2 for exactly 1,000,000 transitions, including the
final 576-transition update. CPU, one environment and one Torch thread apply to
every method. Final policies are selected by training budget.

The recurrent method uses SB3-Contrib 2.7.0 RecurrentPPO with one 128-unit LSTM
for each of actor and critic. CNN features are shared. Each network retains
two 64-unit post-feature hidden layers. Hidden and cell states persist within
episodes and reset after termination or truncation. Upstream sequence sampling,
padding masks and timeout bootstrapping are retained. Minibatches contain 64
transitions before padding, so rollout length 2048 is not a BPTT length claim.
Sequence length and padding statistics are written into PPO progress logs.

Frame stacking uses VecTransposeImage followed by VecFrameStack with four
frames on the channel axis. The input has shape 12x7x7. Episode starts have
three zero frames and one current frame. The CNN first convolution accepts
12 channels. Other layers and PPO settings follow the baseline.

Model parameter counts are reported. Architecture capacity changes accompany
memory changes and limit attribution of any improvement exclusively to memory.
The held-object encoding is already present in the original partial observation.
The recurrent hypothesis concerns useful observation history, including previously
seen locations and exploration history.

## Evaluation and diagnostics

The existing development and final-test seed lists, deterministic predictions,
checkpoint schedule, original rewards and metric definitions apply unchanged.
The initial policy and every 50,000-step policy receive 100 development episodes.
Final 6x6 and 8x8 tests each contain 100 episodes. The final evaluation follows
the final policy update. Checkpoints log collected and incorporated transitions.

Original termination, truncation and reward values are retained before vector
wrappers can reset episodes or cast rewards to float32. First key pickup and
first door opening are recorded for analysis and are not policy observations.

For each final recurrent policy, an additional diagnostic resets both LSTM
states before every action on the same final-test seed lists. Its results have
memory_mode=reset_each_step and eval_split=diagnostic. Normal final-test results
and this intervention remain separate. A performance change under state reset
is evidence about history dependence under an inference intervention.

The baseline final results were already observed before this specification.
No configuration search is planned. Engineering validations use seed 0 and
five episodes per split, are labeled validation, and are excluded from reported
million-step comparisons. Formal scores do not trigger parameter changes,
checkpoint selection, early stopping or replacement of failed training seeds.

## Execution and stopping

The suite runs baseline/LSTM seed pairs for seeds 0, 1 and 2, followed by all
three frame-stack runs, three memory-reset diagnostics and numerical aggregation.
Each job has its own directory and console log. Source and configuration are
committed before formal execution. Runs retain package versions, code hashes,
Git state, effective configurations and exact evaluation lists.

The optional cooperative control uses a stop file and an external heartbeat.
The supervising agent renews the heartbeat at least every five minutes. A
missing heartbeat, heartbeat older than ten minutes, or stop file requests an
exit after the current rollout update. Periodic evaluation is skipped while
stopping. Evaluation already in progress checks control between episodes.
An interrupted model and counters are retained and the run is marked interrupted.
These artifacts do not implement exact training continuation.

The agent checks the account's five-hour usage window and begins safe stopping
at 98% consumed. It does not automatically restart after a quota reset. If the
agent cannot renew its heartbeat, expiry provides a local shutdown mechanism.

## Acceptance

Regression checks cover baseline parity with upstream PPO, short recurrent
buffer sizing, checkpoint predictions, padding isolation, observation parity,
frame history ordering/reset, evaluation RNG and state isolation, episode masks,
and cooperative interruption. Each method additionally receives 4,672-step
and 51,776-step CLI validation, with five evaluation episodes.

Formal artifact verification checks all nine runs, 20 periodic checkpoints,
21 curve points, and 2,300 evaluation rows per run, plus 600 separate diagnostic
rows. Summaries are recomputed from raw data and retain unsuccessful seeds,
null successful-step medians and null unreached thresholds. Aggregates use
three equally weighted training seeds with sample standard deviation.

This stage delivers implementation, configurations, verification and numerical
experiment outputs. Presentation and written-report production follow later.

## References

- [SB3-Contrib RecurrentPPO 2.7.0](https://sb3-contrib.readthedocs.io/en/v2.7.0/modules/ppo_recurrent.html)
- [SB3 PPO guidance on frame stacking](https://stable-baselines3.readthedocs.io/en/v2.7.0/modules/ppo.html)
- [Recurrent model-free RL, ICML 2022](https://proceedings.mlr.press/v162/ni22a.html)
