# Remaining Experiment and Submission Plan

Updated: 2026-11-12. This is a planning snapshot, not a record of completed work.

The primary project remains **CNN/PPO versus CNN with independent actor/critic
LSTMs trained by RecurrentPPO**. Keep one primary comparison. Additional
experiments below are mechanism checks or clearly labeled ablations, not extra
primary modifications.

Requirements come from the [course handbook](AIAA4220_Final_Simulation_Project_Handbook.docx.pdf),
especially Sections 2, 3.1, 4, 5 and 6 (PDF pages 2-4 and 13-14). The
[experiment protocol](EXPERIMENT_PROTOCOL.md) defines our implementation choices
and metric calculations. Distinguish handbook requirements from recommended
extensions throughout this plan.

## Current evidence and remaining scope

- The baseline and two-LSTM training/evaluation paths work. Recurrent state,
  exact-budget collection, checkpoint restoration and baseline regression have
  passed the checks in [validation evidence](ENVIRONMENT_VALIDATION.md).
- The teammate's three Windows baseline runs are recorded in
  [reproducibility](REPRODUCIBILITY.md). Keep those results as a separate cohort
  from the current Linux/WSL comparison; do not mix platforms to select favorable
  seeds or compare wall-clock time.
- Current Linux/WSL baseline seed 0 completed with 0% success on both map sizes;
  seed 1 completed with 97% on 6x6 and 43% on 8x8. Retain both runs.
- Current LSTM seed 1 has completed: final success is 99% on 6x6 and 89% on
  8x8. The [seed-1 case study](results/summary/seed1_comparison/REPORT.md)
  records the full curves, tradeoffs and provenance. This is not evidence of
  completed three-seed improvement.
- The observed 400k-600k development values are 79%, 92%, 70%, 97%, 84% for
  baseline seed 1 and 95%, 100%, 95%, 99%, 97% for LSTM seed 1. These are
  correlated checkpoints from one training seed, not five independent runs.
- The LSTM learned later in this run: first scheduled development success
  >=80% occurred at 400k, versus 250k for baseline. Its observed training cost
  is also higher. Do not describe the current evidence as improvement on every
  metric or as established statistical significance.
- Complete seed-1 figures and a reusable single-seed export/comparison command
  (`analyze.py`) are available. Three-seed aggregation, trajectory/video export,
  the final course report and presentation remain to be completed.

## P0 — Complete the required comparison and deliverables

This is the minimum evidence package needed for a complete MiniGrid submission.
It does not guarantee a particular mark; separate course rubrics also apply.

### Complete the main runs

| Method | Seed 0 | Seed 1 | Seed 2 |
|---|---|---|---|
| Baseline, current Linux/WSL environment | Complete | Complete | Pending locally |
| Primary two-LSTM method | Pending locally | Complete | Pending locally |

- [ ] Complete all three seeds for both methods under the same host/environment
  and CPU/thread settings. Keep the completed seed-1 pair as the reference case.
- [ ] Use exactly 1,000,000 training interactions per seed, checkpoints and
  development evaluation every 50,000 steps, and the same evaluation lists.
- [ ] Evaluate each final policy on 100 episodes of 6x6 and 100 episodes of 8x8
  zero-shot transfer. Use the final model, not the best intermediate checkpoint.
- [ ] Retain unsuccessful runs and the actual configuration, package versions,
  hardware, source hashes, commit and dirty status. Commit the implementation
  and configuration before subsequent reported runs; preserve provenance for
  runs already started from an uncommitted working tree rather than rewriting
  their metadata or claiming a later commit was used.

### Produce quantitative evidence

- [ ] Implement versioned aggregation and figure-generation scripts, with
  runnable commands in README. Regenerate figures from saved raw CSV/JSON.
- [ ] Show three-seed learning curves, individual seeds, and uncertainty. Use
  mean +/- sample standard deviation as defined in the protocol; identify the
  band as standard deviation, not a confidence interval.
- [ ] Produce a compact final comparison for both 6x6 and 8x8, including each
  seed and cross-seed summaries. Preserve all required metrics: success rate,
  mean return, median successful episode length, training AUC, first 80%
  success step and wall-clock time. Unreached thresholds remain missing values.
- [ ] Separate training, evaluation and overall time. Compare timings on the
  same hardware and avoid benchmarking while competing jobs run.
- [ ] As an exploratory supplement, analyze high-performance stability over a
  common late-training interval (500k-1M): average/minimum success and variation.
  This analysis was suggested after inspecting seed 1; it must not replace the
  original primary metric or hide slower learning. Low variance alone is not
  good performance: a policy that always fails also has zero variance.

### Explain behavior and prepare demonstrations

- [ ] Provide **two successful and two failed trajectories**, as required by
  MiniGrid Section 3.1. Follow the selection/provenance rules in the protocol.
- [ ] Explain observations such as key acquisition, door opening, repeated
  actions, revisits and timeouts. Distinguish observed behavior from proposed
  causes. Global positions and task states are analysis data, not policy inputs.
- [ ] Add matched baseline/LSTM episode examples when informative, including
  cases where baseline does better. Label these as additional diagnostic cases.
- [ ] Produce at least one **30-60 second prerecorded demonstration video**.

### Assemble the submission

- [ ] Written report in **DOCX and PDF**, maximum **six pages of main text**,
  including figures and tables. References and the one-page contribution/AI-use
  appendix are outside that limit. Use the course report template and retain
  its section order unless a different order is clearly more readable.
- [ ] Slides in **PPTX and PDF**, following the provided presentation template
  or an equivalent design with the same content order.
- [ ] Cover task, hypothesis, exact baseline, reproduction evidence, modification,
  fair protocol, quantitative results, uncertainty, failure analysis and limits.
- [ ] Include an accessible course repository URL or code archive, pinned
  environment/configurations, raw results, summary table, plotting scripts and
  video. Ignored local `runs/` and `docs/results/` outputs are not shared by a Git push;
  explicitly package or link the required artifacts.
- [ ] Document installation, baseline, modified-method, evaluation and
  figure-generation commands in README.
- [ ] Complete [contributions](CONTRIBUTIONS.md), [AI-use disclosure](AI_USE.md)
  and source citations, including MiniGrid, SB3 and SB3-Contrib.
- [ ] Every member rehearses a speaking part and can explain the entire project,
  including experiments, metrics and limitations.

## P1 — Recommended mechanism check: reset memory during evaluation

Research question: does the trained policy depend on persistent observation
history, rather than merely having a recurrent architecture?

- Evaluate the same trained checkpoints with normal memory, and with memory
  cleared every 1, 4, 16 and 64 actions. Reset both actor hidden and cell state;
  retain normal episode-boundary resets in every condition.
- Use identical episode seeds and deterministic actions. Start with development
  episodes. Specify conditions before running the comparison and show all of
  them; do not choose a model or setting using final-test scores.
- This requires evaluation, not additional training. A seed-1 pilot is
  exploratory; repeat on all primary models to support a cross-seed conclusion.
- A drop after resetting supports dependence on persistent state. It does not
  prove a spatial map is encoded: resetting also creates a distribution shift
  relative to training. Combine this evidence with trajectories.
- Action selection uses the actor. This intervention does not isolate the
  critic LSTM's training contribution; that would require a separately trained
  architecture ablation.

This is recommended for a stronger explanation, **not a mandatory MiniGrid
handbook ablation**. It can be omitted if the required evidence is complete and
the report states the resulting limits on causal interpretation.

## P2 — Strong optional control: match feed-forward model capacity

Research question: is the advantage specific to recurrent memory, or can a
larger memoryless policy explain it?

- Preserve the CNN and 128-dimensional CNN output; enlarge the feed-forward
  actor/critic MLPs to approximately match the recurrent model's 431,288 total
  parameters. The existing baseline has 167,096 parameters.
- Keep observations, reward, PPO settings, training budget and evaluator fixed.
  Record exact parameter counts and remaining architectural differences.
- Use a separate method/configuration and label this as a capacity control.
  For a reported comparative claim, use the same three training seeds; a
  one-seed pilot must remain explicitly exploratory.
- Compare success, curves and compute costs with the original baseline and
  primary LSTM method. Similar parameter counts do not make the architectures
  otherwise identical, so interpret the control accordingly.

This control strengthens attribution but is **not required for submission**.
Do not delay the required runs, report, slides or demonstration to complete it.

## P3 — Optional efficiency/capacity study

Only proceed if the P0 deliverables are secure and time remains.

- Profile short runs to separate environment interaction, network updates and
  evaluation costs. Keep profiler overhead out of reported runtime benchmarks.
- Benchmark execution changes in isolation; verify outputs, gradients, state
  resets and training behavior before adopting them. Do not modify a running
  formal experiment or assume numerical equivalence implies identical training.
- Consider 128 versus 64 LSTM hidden units as a memory-capacity/cost ablation.
  This changes the model and must be labeled accordingly, rather than described
  as a speedup of an unchanged model.
- Changing epochs, minibatch size, environment parallelism or evaluation
  frequency can change learning or the comparison protocol. Do not silently
  introduce such changes to improve FPS.
- Do not add curriculum, reward bonuses or other primary improvement domains
  to this memory study. Further variants are optional, not a checklist of
  experiments that must all be run.

## Readiness to report

The current idea and implementation are sufficient in scope: recurrent memory
is explicitly in the handbook's improvement menu. No novel algorithm, positive
result, prescribed success threshold, parameter-matched control or mandatory
ablation is specified for MiniGrid. The handbook accepts negative results and
emphasizes correctness, fair comparison, analysis and communication (PDF page 3).

The current partial experiment is **not yet a complete final submission**. P0
still lacks the complete local comparison, aggregated evidence, trajectories,
video and report/presentation materials. Begin drafting task/method/protocol
sections now; finalize conclusions after the required runs finish. Completing
P0 supports a handbook-complete submission; adding P1 is the recommended next
step for a stronger explanation. P2 and P3 remain optional.

## Presentation, rubric and schedule checks

- **A presentation is required.** Presentation and written report each account
  for **50%** of the project grade (PDF page 2).
- The handbook has an unresolved timing conflict: page 2 says **10 minutes
  total, 8-minute talk + 2-minute questions**; the cover and Section 4 on page 13
  specify **15 minutes total, 12-minute talk + 3-minute questions**. Treat the
  detailed Section 4 format as provisional and prepare a shorter version.
  Confirm the actual slot from Canvas or the instructor; do not present either
  duration as an unambiguous requirement of the PDF.
- Every member must speak and be ready for technical questions about the whole
  project. Videos should be short and prerecorded; live demos are optional and
  do not extend the time limit (PDF page 13).
- Obtain the presentation/report templates and the separately referenced
  `AIAA4220_Presentation_Grading_Rubric.docx` and
  `AIAA4220_Written_Report_Grading_Rubric.docx` from the course materials. These
  files were not present in the inspected `docs/`, `docs/report/` or `docs/slides/` folders.
  Their detailed scoring criteria have not been checked here.
- The final lecture schedule and electronic submission deadlines are published
  on Canvas. The local handbook does not provide a concrete date to assume.
