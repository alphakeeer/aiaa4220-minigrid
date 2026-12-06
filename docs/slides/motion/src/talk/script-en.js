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
  '5a': 'Thanks, Zilang. Seeing only 7-by-7 limits the baseline on larger maps. Under the Memory option, we make one change: keeping the CNN, we add a 128-unit LSTM to actor and critic.',
  '5b': 'How does it help? Its hidden state carries across steps and resets each episode—so past step 8, out-of-view information can still persist.',
  '5c': 'To isolate memory, everything else stays locked. Only two things change: sequence training via RecurrentPPO, and parameters rise from 167k to 431k—tested in Scene 7b.',

  // Scene 6 · Zebin Chen (M2, ~42s)
  '6a': 'How do we compare fairly? Follow seed zero: both train for 1M steps, then face the same 6-by-6 and unseen 8-by-8 maps under one greedy evaluator; seeds 1 and 2 repeat this.',
  '6b': 'Which checkpoint goes to the test? PPO seed zero peaked at 98 percent at 550k, ending at 89. To avoid cherry-picking, we fixed the rule: only the final weights enter the test.',
  '6c': 'Each seed’s 100 test episodes collapse into one rate—98, 92, and 82 percent for PPO. Since one model’s episodes share weights, we take mean and SD across those three seeds.',

  // Scene 7a · Zebin Chen (M2, ~56s)
  '7a1': 'Here are the 6-by-6 dev curves with one-SD bands. Blue PPO climbs faster early but fluctuates; orange LSTM starts slower yet finishes higher and steadier.',
  '7a2': 'On the mean curve, PPO hits 80 percent at 350k steps, versus 450k for LSTM.',
  '7a3': 'On final 6-by-6, LSTM scores 100, 98, and 100 percent—up 2, 6, and 18 points, from 91 to 99. All three improve, supporting our hypothesis—though with n equals 3, no significance claim.',
  '7a4': 'On unseen 8-by-8, gains break down: two seeds hit 76 and 79 percent, yet seed 2 drops from 58 to 9, SD near 40—transfer is not reliable.',
  '7a5': 'Costs are clear too: lower AUC, 39 minutes per run—3 times baseline—and slightly longer paths. So is it memory or extra parameters? Over to Zishen for mechanism checks and failure cases.',

  // Scene 7b · Zishen Lai (M3, ~41s)
  '7b1': 'You may ask: does the gain really come from memory? To answer this question, we run a state-reset ablation: same weights, maps, and greedy rule—only wiping LSTM state before every step.',
  '7b2': 'All three seeds drop sharply: 6-by-6 falls from 99 to 71 percents, and 8-by-8 from 55 to 18 percents. This indicates that memory of history does help to achieve a better performance.',
  '7b3': 'To control for parameter count, we ran another ablation and used a parameter-matched MLP in place of the LSTM. It performed worse than PPO-LSTM on both grid sizes, so extra parameters are unlikely to be the main reason for the gain.',

  // Scene 8 · Zishen Lai (M3, ~75s)
  '8a': 'Let\'s look at detailed cases. Here are four runs on the first 8-by-8 test map. All four pick up the key at step 3 and open the door at step 6.',
  '8b': 'Once the door opens, only one goes through and reaches the goal. One keeps toggling the door, one turns left and right in place, and one turns back and forth in the doorway.',
  '8c': 'We group the failure modes by what the agent kept doing. The two main modes are looping and repeating trials to move forward while being blocked. PPO-LSTM cut looping from 141 to 67 timeouts. The biggest drop was in repeated interactions, like toggling the door over and over. But the other pattern went up to 18. The causes of these patterns remain unclear. Thus, for the next step we may keep the policy weights and test maps fixed, then replay individual failures to see why the agents get stuck.',

  // Scene 9 · Zishen Lai (M3, ~44s)
  '9a': 'So there are three main takeaways. First, PPO-LSTM raised mean success rate, with gains on all three seeds. Second, when we reset memory at every step, success rates dropped on both grid sizes, so memory does help. Third, a key limitation is that PPO-LSTM’s 8-by-8 success rate varied widely across just three seeds, which may need further testing. It also took about three times as long to train the recurrent version.',
  '9b': 'By the way, to achieve a better performance, we ran an additional follow-up study. Our best setup combining curriculum training, one-hot encoding and non-greedy policy reached a 99.90 percent transfer success.',
  '9c': 'That’s all for our DoorKey project. Thank you for listening. We’re happy to take your questions.',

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
  cases: 'Classify timeouts by their last 100 steps. The traces show which actions repeat. The cause remains open.',
  close: '“PPO-LSTM reached 99.90% in the main experiment.” This result comes from the follow-up setup with a local planner (see Backup B2).',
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
