# Staged size exposure

This exploratory extension was conditionally designed at 14:18 China Standard
Time on 2026-11-10 from the mixed-size development learning difficulty.
The recorded decision is in `configs/curriculum_decision.json`. Activation
followed completion of the first follow-up at approximately 16:16. Its measured
conservative runtime estimate fit the remaining user deadline with an acceptance
margin. The first follow-up test scores were not consulted to choose this design.

## Fixed intervention

Train the existing recurrent architecture from scratch with each of seeds
0, 1 and 2. Total interaction budget remains exactly 1,000,000 transitions.
Use only standard size-6 layouts until the first episode reset at or after
500,000 collected transitions. Thereafter sample size 6 or 7 uniformly at each
episode reset. The episode horizon remains 10 times size squared. A phase
boundary does not artificially truncate an episode or reset its recurrent state.

The CNN, actor/critic LSTMs, heads, PPO settings, original reward and partial
observations are the same as the previous recurrent comparison. There is no
size-8 training. Validation uses a 2,048-step warmup and 4,672 total steps with
the original known evaluation lists. Its results are separate from formal runs.

The early-update regression checks exact parameter equality with the standard
recurrent policy before the warmup ends. The final audit additionally compares
all three 500,000-step policy checkpoints against the corresponding frozen
standard recurrent checkpoints, recording actual equality without assuming it.
Training allocation and first completed size-7 episode start are audited.

## Runtime and independent testing

The three training seeds run in independent concurrent processes to fit the
user's 18:00 deadline. Each retains CPU execution, one environment and one Torch
thread. This parallel execution context is explicit in configuration and the
manifest. Per-run wall time is descriptive and is not used as a direct speed
comparison with the serial reference experiments.

The new common final-test episodes are 6000000-6000099 on fixed standard 6x6
and fixed standard 8x8. Each staged model receives its final tests after its
training finishes. After all staged training jobs finish, the fifteen frozen
reference models are evaluated on the same lists. Final benchmark tables have
six methods, three training seeds and 100 episodes per environment, totaling
3,600 episodes. Distinct seed lists do not guarantee layout-disjoint maps.

Reference reevaluation verifies checkpoint and seed identity. All full training
seeds are retained. No final-test score selects a checkpoint or changes this
configuration. The previous 5000000-series benchmark is retained separately.

The controller cooperatively stops at 17:58 and has a process-group backstop
before 18:00. Starting the formal extension requires at least 80 minutes before
the hard deadline. Failure or interruption requests safe stopping of the other
workers, retains completed jobs and prevents incomplete aggregate claims.
