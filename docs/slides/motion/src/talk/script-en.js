// English presenter script, redlines, and Q&A prep (academic Oral Talk register).
// Synced 1-to-1 with every beat id in src/talk/scenes/ and docs/slides/SCRIPT_ZH.md.

export const NOTES_EN = {
  // Scene 1 · Zilang Zeng (M1, ~20s)
  '1a': "(Pause briefly; point to the replay.) Watch this agent. It unlocks the door, then keeps opening and closing it until timeout.",
  '1b': "Hi, I’m Zilang, presenting with Zebin and Zishen. We ask whether memory helps an agent with limited vision complete DoorKey.",

  // Scene 2 · Zilang Zeng (M1, ~40s)
  '2a': "First, DoorKey: pick up the key, unlock the door, and reach the goal before timeout.",
  '2b': "It sees a seven-by-seven local view: object, color, and state codes, with walls blocking visibility.",
  '2c': "Seven actions let it move and interact with objects.",
  '2d': "We train on six-by-six maps, then test larger eight-by-eight maps without further training.",
  '2e': "Our hypothesis: memory improves final six-by-six success at the same budget. No mean improvement across three seeds would challenge it.",

  // Scene 3 · Zilang Zeng (M1, ~51s)
  '3a': "(Follow the network from left to right.) Our baseline uses the tutorial CNN with PPO. The CNN extracts features from the current view. The actor chooses an action; the critic estimates future reward to guide learning. There is no memory of previous views.",
  '3b': "Reward comes only at the goal, and finishing sooner earns more. Picking up the key or opening the door gives no immediate reward.",
  '3c': "We train three seeds for one million steps each. Both methods use the same budget and test maps. Final tests choose the highest-probability action, without sampling.",

  // Scene 4 · Zilang Zeng (M1, ~40s)
  '4a': "(Point to the dot grids.) Each dot is one test episode: filled means success, hollow means failure. Each block has one hundred episodes.",
  '4b': "Across three seeds, success averages about ninety-one percent on six-by-six, but only forty-eight percent on eight-by-eight. So, larger maps remain a challenge.",
  '4c': "We verified the full training budget, finite model weights, and consistent results after reloading the saved models.",
  '4d': "Earlier Windows runs stay separate; today’s comparison uses one machine. (Hand over.) Zebin will now explain how we add memory.",

  // Scene 5 · Zebin Chen (M2, ~46s)
  '5a': 'Thanks, Zilang. Baseline learns 6-by-6, but struggles to generalize from a 7-by-7 view alone. Under the handbook’s memory option, we make one change: keeping the same CNN, we add a 128-unit LSTM to both actor and critic.',
  '5b': 'How does that help? Within each episode, the hidden state carries across steps and resets on a new episode—so even after the door leaves view at step 8, earlier information can still persist.',
  '5c': 'To isolate memory, observations, CNN, reward, PPO settings, 1M steps, and greedy test all stay locked. Only two things change: ordered sequence training via RecurrentPPO, and parameters grow from 167k to 431k—tested directly in Scene 7b.',

  // Scene 6 · Zebin Chen (M2, ~42s)
  '6a': 'Now, how do we compare them fairly? Follow seed zero: both policies train for 1M steps, then face the same 100 maps per size—6-by-6 and unseen 8-by-8—under one greedy evaluator; seeds 1 and 2 repeat the same pairing.',
  '6b': 'Which checkpoint goes to the test? Look at PPO seed zero’s dev curve: it peaked at 98 percent at 550k steps, then ended at 89 percent at 1M. To avoid cherry-picking, we fixed the rule in advance: only the final post-update weights enter the final test.',
  '6c': 'On the final test maps, each seed’s 100 episodes collapse into one success rate—98, 92, and 82 percent for PPO. Since episodes from one model share weights, we compute the mean and sample SD across those three seeds, giving 90.67 percent, SD 8.08.',

  // Scene 7a · Zebin Chen (M2, ~56s)
  '7a1': 'With that protocol, let’s look at the 6-by-6 dev curves, shaded by one SD across the three seeds. Blue PPO climbs faster early but fluctuates later; orange LSTM starts slower yet finishes higher and steadier.',
  '7a2': 'Specifically, the mean curve first hits 80 percent at 350k steps for PPO, versus 450k for LSTM.',
  '7a3': 'How about the final test? On 6-by-6, LSTM scores 100, 98, and 100 percent—beating matched baseline seeds by 2, 6, and 18 points, from about 91 to 99 percent. All three seeds improve, supporting our hypothesis—though with n equals 3, we won’t claim significance.',
  '7a4': 'Switch to unseen 8-by-8, though, and gains break down: two seeds reach 76 and 79 percent, yet in column three, seed 2 drops from 58 to 9 percent, SD near 40—so we can’t claim reliable transfer.',
  '7a5': 'Higher 6-by-6 accuracy isn’t free either: lower dev AUC, 39 minutes per run—3 times baseline—and slightly longer 8-by-8 paths. So did LSTM truly use memory, or just more parameters? Over to Zishen for mechanism checks and failure analysis.',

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
  protocol: 'SD reflects variation across the three training runs. Note: 98% at 550k is on dev maps; seed 0’s final 98% is on test maps.',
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
