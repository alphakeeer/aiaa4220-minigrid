// English presenter script, redlines, and Q&A prep (academic Oral Talk register).
// Synced 1-to-1 with every beat id in src/talk/scenes/ and docs/slides/SCRIPT_ZH.md.

export const NOTES_EN = {
  // Scene 1 · Zilang Zeng (M1, ~20s)
  '1a': '(Pause 2s on opening frame.) Watch this agent: key at step 3, door unlocked at step 6—then it never moves forward again, toggling the door in place until step 640.',
  '1b': 'Hi everyone, we’re Zilang, Zebin, and Zishen on the MiniGrid track. Our question: for a partially observed agent, does recurrent memory improve task completion?',

  // Scene 2 · Zilang Zeng (M1, ~40s)
  '2a': 'The task is DoorKey: a wall and locked door split the room, so the agent must pick up the key, unlock the door, and reach the goal.',
  '2b': 'It only sees a 7-by-7 local view in front of it, blocked by walls. Each cell gives three discrete codes—object, color, and door state—not RGB pixels.',
  '2c': 'Seven discrete actions: turn left, turn right, forward, pick up, drop, toggle, and done.',
  '2d': 'We train only on 6-by-6 maps, then test zero-shot transfer directly on unseen 8-by-8 maps.',
  '2e': 'Once it turns away, the key and door leave view. Our hypothesis: at the same 1M-step budget, carrying in-episode history raises final 6-by-6 success; if the three-seed mean does not improve, it is not supported.',

  // Scene 3 · Zilang Zeng (M1, ~51s)
  '3a': '(Observation enters network.) Our baseline strictly follows the official MiniGrid SB3 tutorial: 7-by-7-by-3 inputs pass through three 2-by-2 convolutions—16, 32, 64 channels—into 128-D features, then 64-by-64 actor and critic MLPs trained with PPO. Because inputs are discrete codes, we disable image normalization.',
  '3b': 'Reward is sparse: positive only at the goal, decaying linearly with steps as shown on screen, and zero otherwise. Limits are 360 steps on 6-by-6 and 640 on 8-by-8.',
  '3c': 'We run three seeds for exactly one million steps each, evaluating on dev maps every 50k steps, with greedy final tests. Versions, hardware, and commit are frozen; PPO hyperparameters stay fixed.',

  // Scene 4 · Zilang Zeng (M1, ~40s)
  '4a': '(Episodes form dot grids.) Each dot is one test episode, 100 per block—filled for success, hollow for failure.',
  '4b': 'Baseline scores 98, 92, and 82 percent on 6-by-6—about 91 percent, SD 8—but drops to roughly 48 percent on zero-shot 8-by-8. Larger-map transfer remains weak.',
  '4c': 'All sanity checks pass: exact one million steps including the final 576-step update, finite weights with no NaNs, and verified checkpoint reload.',
  '4d': 'Note: an earlier Windows baseline cohort had one seed that never learned. We keep it separate—all comparisons today run on one machine. (Hand-off) Next, Zebin covers our change and protocol.',

  // Scene 5 · Zebin Chen (M2, ~46s)
  '5a': 'Under the handbook’s Memory option, we make one bounded change: after the CNN features, we insert an independent 128-unit, single-layer LSTM into both actor and critic.',
  '5b': 'Its hidden state carries across steps within an episode and resets at every episode start, so information about out-of-view objects can persist.',
  '5c': 'Everything else stays locked: observations, CNN, sparse reward, PPO hyperparameters, 1M steps, seeds, and greedy tests. Two differences follow: ordered sequence minibatches via SB3-Contrib’s RecurrentPPO, and parameters rise from 167k to 431k—controlled for in Scene 7b.',

  // Scene 6 · Zebin Chen (M2, ~42s)
  '6a': 'For a fair comparison, both methods share the exact same budget, three training seeds, fixed test maps, and shared evaluator.',
  '6b': 'Dev maps only plot curves—never used for tuning or selection. Test maps stay locked and open once at the end, always on the final 1M-step model with no checkpoint picking.',
  '6c': 'Primary metric is final 6-by-6 success, plus 8-by-8 zero-shot and all secondary metrics. Since 100 episodes from one model share weights, uncertainty is sample SD across n equals 3 training seeds.',

  // Scene 7a · Zebin Chen (M2, ~56s)
  '7a1': 'Here are the 6-by-6 dev curves with plus-or-minus one sample SD. Blue PPO rises faster early but fluctuates later; orange LSTM starts slower yet ends higher and steadier.',
  '7a2': 'On the mean curve, baseline first reaches 80 percent at 350k steps; LSTM reaches it at 450k.',
  '7a3': 'On final 6-by-6 test, LSTM scores 100, 98, and 100 percent—up 2, 6, and 18 points over matched seeds, lifting the mean from about 91 to 99 percent. All three seeds improve, supporting our hypothesis; with n equals 3, we make no significance claim.',
  '7a4': 'On zero-shot 8-by-8, results are unstable across seeds: 76, 79, and 9 percent, SD near 40—so we cannot claim reliable transfer gains.',
  '7a5': 'The costs are clear: lower dev AUC, about 39 minutes per run—3 times baseline—and slightly longer 8-by-8 paths. (Hand-off) Next, Zishen presents mechanism checks and failure analysis.',

  // Scene 7b · Zishen Lai (M3, ~41s)
  '7b1': 'Does the gain really come from memory? We run a state-reset ablation: same weights, maps, and greedy rule—only wiping LSTM state before every step.',
  '7b2': 'All three seeds drop sharply on both sizes: 6-by-6 falls from 99 to 71 percent, and 8-by-8 from 55 to 18 percent. Since wiping also shifts state distribution, we only claim the policy relies on history—not that it learned a map.',
  '7b3': 'For extra capacity, a parameter-matched 431k feed-forward MLP on a common pool scores 83 percent on 6-by-6 and 16 percent on 8-by-8—well below LSTM. That weakens a parameter-only explanation, though architectures still differ.',

  // Scene 8 · Zishen Lai (M3, ~75s)
  '8a': '(4-way sync replay; pause 3s.) Back to the first 8-by-8 test map. All four agents match for six steps: key at step 3, door unlocked at step 6.',
  '8b': 'Everything diverges after unlocking. Only normal LSTM seed 0 finishes at step 18. Baseline seed 1 toggles the door repeatedly, LSTM seed 2 turns left and right in place, and wiped seed 0 oscillates at the doorway—all three time out.',
  '8c': 'With baseline seed 0’s 12-step success on the first 6-by-6 map, we cover two successes and two failures—chosen by fixed rule, not cherry-picked.',
  '8d': 'Splitting all 300 8-by-8 episodes by stage: memory unlocks the door more often, from 222 to 266 episodes, yet post-door failures rise from 77 to 102, with 74 from seed 2. We observe door toggling and left-right turns; why the state locks up awaits probing.',

  // Scene 9 · Zishen Lai (M3, ~44s)
  '9a': 'Three takeaways. First, 6-by-6 rises from about 91 to 99 percent across all three seeds, supporting our hypothesis. Second, state reset drops scores sharply, showing history use. Third, 8-by-8 transfer has huge variance and training takes 3 times longer.',
  '9b': 'Following the post-door stall clue, a separate diagnostic on 5-seed curriculum plus one-hot models across 200 new 8-by-8 maps held weights fixed and switched greedy decoding to sampling—lifting success from 91 to 99 percent. Greedy decoding drives much of the loop. Different recipe and maps, so kept out of primary claims; details in backup.',
  '9c': 'Next, we will run the same decoding test on primary weights. Our team split is on screen—thank you, and questions welcome.',

  // Backups
  'b1': 'Q3: We tested 4-frame stacking on the same primary pool: 64.33% ± 55.72% on 6×6 and 30.00% ± 30.51% on 8×8, with seed 0 scoring 0% on both. A 4-step window cannot see past 4 steps.',
  'b2': 'Q8: Curriculum + one-hot across 5 seeds and 200 new 8×8 maps: greedy 91.20% → pure policy sampling 99.13% ± 0.63%. The 99.90% figure adds a hand-written local planner—not learned, so excluded from main claims.',
  'b3': 'Q6: The earlier Windows cohort is a separate platform run where seed 1 never learned (65.33% / 28.33%). All method comparisons use the same macOS host to avoid cross-platform cherry-picking.',
  'b4': 'Q1 / Q4 reference: per-seed secondary metrics. Note LSTM seed 2 unlocks the door in 83 of 100 8×8 episodes yet reaches the goal in only 9.',
};

export const REDLINES_EN = {
  open: 'Do not say "it forgot where the door is"—describe only observed behavior: repeatedly toggling the door in place.',
  task: 'Observations are not pixels—say "discrete symbolic codes", not "images".',
  baseline: 'Do not say "image pixels"; do not read the reward formula word for word.',
  repro: 'Spoken rounding: screen shows 90.67 ± 8.08; say "about 91 percent, SD 8".',
  change: 'Do not say "LSTM remembers the door location"—only "information can persist in the state".',
  protocol: 'Never treat 300 episodes as 300 independent samples.',
  results: 'Do not say "statistically significant" or "transfer improved by 6 points".',
  mechanism: 'Say "relies on history"—do not claim it "learned a map" or "remembered the door".',
  cases: 'Describe only observed actions (door toggling, left-right turning), not "it forgot the door".',
  close: 'Do not claim "final 99.9%"—that includes a local planner and belongs only in Backup B2.',
};

export const QA_EN = [
  { q: 'Q1 Can n = 3 seeds show an improvement?', who: 'Member 2 (Zebin)', go: 'results',
    a: 'All three seeds improve on 6×6 (+2, +6, +18 pp) in the same direction, supporting the hypothesis. We avoid significance claims: with n = 3, 95% Student-t intervals are very wide (covering nearly 0–100% on 8×8). Source: aggregate.csv.' },
  { q: 'Q2 Could the gain just come from more parameters?', who: 'Member 3 (Zishen)', go: 'mechanism',
    a: 'A parameter-matched feed-forward MLP (430,766 vs 431,288 params) evaluated on the same 5,000,000 common pool scores 83.33% / 15.67%, well below LSTM’s 99.67% / 58.67%. Architecture and optimization still differ, so we say it weakens—rather than completely eliminates—the capacity-only explanation.' },
  { q: 'Q3 Why not use frame stacking instead of LSTM?', who: 'Member 2 (Zebin)', go: 'b1',
    a: 'We tested 4-frame stacking on the same primary pool: 64.33% ± 55.72% on 6×6 and 30.00% ± 30.51% on 8×8, with seed 0 completely failing (0%). A fixed 4-step window cannot retain longer history after the door leaves view. See Backup B1.' },
  { q: 'Q4 Why does LSTM seed 2 score only 9% on 8×8?', who: 'Member 3 (Zishen)', go: 'cases',
    a: 'It unlocks the door in 83 of 100 episodes yet finishes only 9. On map 2000000 it matches seed 0 for the first 6 steps, then oscillates left and right in front of the door until step 640. The bottleneck is post-door navigation; the internal cause remains untested.' },
  { q: 'Q5 Doesn’t resetting LSTM state cause distribution shift?', who: 'Member 3 (Zishen)', go: 'mechanism',
    a: 'Yes, wiping hidden state also shifts the LSTM’s input distribution. That is why we state the conservative claim that the policy relies on in-episode history, rather than claiming it learned a map representation.' },
  { q: 'Q6 Why did the Windows baseline differ?', who: 'Member 1 (Zilang)', go: 'b3',
    a: 'It is a separate platform cohort where seed 1 never learned (65.33% on 6×6, 28.33% on 8×8). All formal method comparisons run on the same macOS host so we never mix platforms or cherry-pick seeds.' },
  { q: 'Q7 How does our baseline differ from the official tutorial?', who: 'Member 1 (Zilang)', go: 'baseline',
    a: 'Observations, rewards, and the CNN feature extractor match the tutorial. We fix 1 CPU environment, 1 Torch thread, exact 1M-step updates (488×2048 + 576), pinned versions, and normalize_images=False for symbolic inputs.' },
  { q: 'Q8 What else did you explore? What is the 99.90% result?', who: 'Any member', go: 'b2',
    a: 'Curriculum + one-hot LSTM across 5 seeds on 200 new deduplicated 8×8 maps: greedy 91.20% → pure policy sampling 99.13% ± 0.63%. The 99.90% figure adds a hand-written visible-goal local planner—not a learned policy, so kept out of primary claims. Different training recipe and maps.' },
];
