# Capacity and generalization follow-up

Frozen on 2026-11-10 before the fresh benchmark is evaluated. This is an
exploratory extension of the completed memory experiment. The original LSTM
primary comparison and all its results are retained.

## Motivation and selected interventions

Existing final 8x8 results show that recurrent seed 2 opened the door in 83/100
cases but reached the goal in 9/100. Seventy-four failed episodes therefore
reached an open-door stage. This observation motivates a training-distribution
intervention aimed at navigation beyond the door. It does not identify a
specific action pattern without replaying the policy.

The fixed replay on episode 2000000 found a left/right turning cycle for seed 2
after door opening at step 6, with no subsequent forward movement. Seed 0
followed the same first six actions and completed the same layout in 18 steps.
Neither policy saw the goal immediately after door opening. These observations
motivate testing exposure to larger training layouts and do not guarantee that
size randomization will improve transfer.

Two interventions are fixed before additional formal runs.

- Recurrent mixed-size training samples size 6 or 7 uniformly at each reset.
  The same one-layer 128-unit actor/critic LSTMs, CNN, PPO hyperparameters and
  1,000,000-transition budget are used. Size 8 is excluded from training.
  Each size uses its standard horizon of 10 times size squared. The partial
  image remains 7x7x3, with the original reward and action space. The allocation
  is uniform by episode, and transition counts by size are recorded exactly.
- The feed-forward capacity control uses two 319-unit layers in each actor and
  critic head. It has 430,766 parameters compared with 431,288 in the LSTM,
  a difference of about 0.12%. The CNN and feed-forward PPO settings are the
  existing baseline settings. It trains only on the standard size-6 task.

Each intervention trains seeds 0, 1 and 2 from scratch for exactly 1,000,000
steps. No architecture or hyperparameter sweep is planned. The final short
rollout, periodic evaluations and final checkpoint rule follow the main
protocol. Parameter matching is approximate and does not match optimization
geometry, compute or random-number consumption across architectures.

## Fresh common benchmark

Development episodes remain 1000000-1000099. New final episodes are fixed to
5000000-5000099, separately on standard 6x6 and standard 8x8 environments.
Each model receives its fixed final evaluation after its training finishes.
The aggregate comparison is inspected after the complete six-model queue.
Configurations remain frozen throughout execution.
Engineering validations explicitly use the original known evaluation lists.
The initially proposed 4000000-series pool was replaced before formal training
because its first five episodes had been read by engineering smoke checks.
The 5000000-series pool provides the fresh common benchmark.

The nine frozen original models are then evaluated on the same new lists.
The common benchmark therefore has five methods, three training seeds, two
sizes and 100 episodes per size, totaling 3,000 episodes. Original and fresh
benchmark statistics remain separate. Final policies and configurations are
not selected using either benchmark. Distinct episode seed lists do not imply
layout-disjoint test sets in these small procedurally generated environments.

The two new methods receive their final fresh tests after training. Their
outputs contain the same raw records and metrics as the original experiments.
Reference reevaluation records checkpoint and evaluation-seed hashes. The
follow-up verifier recomputes outcomes from raw data, checks seed order and
checkpoint identity, and verifies exact training allocation by map size.

## Behavioral evidence

From the completed original comparison, export the first two successes and
first two failures using method, environment size, training seed and episode
seed ordering. Additionally replay the first recurrent seed-2 8x8 failure
that opened the door, plus recurrent seed 0 on the same episode seed.

Retain actual policy observations, actions, rewards, original end flags,
positions, directions and key/door stage timings. Compare replay outcomes and
lengths against the saved evaluation rows. Global state is used only for
analysis and trajectory maps. These fixed cases are supplemental evidence.

Numerical tables, individual-seed learning curves, fresh-test success plots
and stage breakdowns are generated from raw results. Error bars and bands
represent sample standard deviation over three training seeds.

## Deadline and acceptance

The user deadline is interpreted as 18:00 China Standard Time on 2026-11-10,
following the clock reading of approximately 13:00. Cooperative deadline
stopping begins at 17:58, with a process-group backstop before 18:00. Missing
supervision heartbeat and depleted Codex usage also stop further work.
Interrupted runs retain their state and are excluded from complete aggregates.

Acceptance covers the new mixed-size environment, fixed evaluation environments,
capacity matching, exact budgets, artifact reload, deadline behavior, fresh
benchmark provenance, six complete formal runs, 3,000 common test episodes,
and six verified trajectory exports. Outcome improvements are measured, and
all completed training seeds remain in the numerical comparisons.

## References

The course MiniGrid menu permits training-size randomization as a generalization
intervention and requires common evaluation conditions and per-seed uncertainty.

- [MiniGrid DoorKey](https://minigrid.farama.org/main/environments/minigrid/DoorKeyEnv/)
- [Procgen generalization benchmark, ICML 2020](https://proceedings.mlr.press/v119/cobbe20a.html)
