# DoorKey 架构 × 课程与类别编码实验

比较前馈 CNN 与 PPO-LSTM 在固定 6×6 和分阶段课程中的表现，并用失败轨迹选择一项改进。
每组使用种子 0、1、2，每种子训练恰好 100 万步。课程组前 50 万步只使用 6×6，随后按局等概率采样 6×6、7×7。五组在同一留出集上评测，每尺寸每种子 100 局，共 3,000 局。

## 策略架构和课程

成功率按百分比表示，括号给出种子 0、1、2 的成绩。均值后的量为跨种子的样本标准差，单位为百分点。

| 方法 | 6×6 成功率 | 零样本 8×8 成功率 | 6×6 开发曲线 AUC |
|---|---:|---:|---:|
| CNN/PPO | 88.00 ± 2.65 (90, 89, 85) | 42.33 ± 5.51 (37, 42, 48) | 74.31 ± 15.37 |
| CNN/PPO + curriculum | 95.33 ± 3.06 (96, 98, 92) | 60.67 ± 13.65 (67, 70, 45) | 75.47 ± 12.70 |
| PPO-LSTM | 98.33 ± 2.08 (100, 99, 96) | 55.33 ± 37.23 (70, 83, 13) | 64.17 ± 9.87 |
| PPO-LSTM + curriculum | 97.67 ± 3.21 (100, 99, 94) | 88.67 ± 8.33 (82, 98, 86) | 63.85 ± 9.41 |
| PPO-LSTM + curriculum + one-hot | 99.33 ± 0.58 (100, 99, 99) | 92.00 ± 9.54 (98, 81, 97) | 59.37 ± 34.59 |

课程收益为同架构的课程组减固定尺寸组。交互差值为 LSTM 的课程收益减 CNN 的课程收益，单位为百分点。

| 尺寸 | CNN 课程收益 | LSTM 课程收益 | 交互差值 | 逐种子交互差值 |
|---|---:|---:|---:|---:|
| 6×6 | 7.33 ± 1.53 | -0.67 ± 1.15 | -8.00 ± 1.73 | -6, -9, -9 |
| 8×8 | 18.33 ± 18.50 | 33.33 ± 34.39 | 15.00 ± 52.89 | -18, -13, +76 |

在 8×8 上，课程训练对 CNN 的平均变化为 **+18.33** 个百分点，对 LSTM 为 **+33.33**，两者相差 **+15.00**。差值反映这两种架构在固定预算下的课程响应，同时包含网络结构、容量和优化的差异。

历史 8×8 评测中，参数量匹配的前馈对照为 19.33%，同一评测中的固定尺寸 LSTM 为 58.00%。另一组 8×8 记忆消融中，固定尺寸 LSTM 从正常状态的 54.67% 降至每步重置状态的 18.33%。两项使用各自的评测地图。 [容量对照](../../../../runs/curriculum_formal_20261110/analysis/aggregate.csv) · [记忆消融](../../../../runs/memory_formal_20261110/comparison/memory_reset.csv)

## 失败诊断与正式候选

历史课程策略的 600 局重放与原记录一致。新开发集上，冻结 LSTM 推理屏蔽使 8×8 变化 **+3.67** 个百分点，停滞超时变化 **-26** 局，左右交替超时变化 **+1** 局。按预设门槛，正式候选为 **PPO-LSTM + curriculum + one-hot**。

正式候选相对分阶段 LSTM 的 8×8 平均变化在开发集为 **+0.67** 个百分点，在留出集为 **+3.33**。留出集 6×6 变化 **+1.67**，8×8 有 2/3 个种子持平或改善。按预置阈值，开发结果**未达到**标准，留出结果**达到**标准。

| 尺寸 | 训练种子 | 救回 | 损失 | 成功率变化（百分点） | 停滞超时（参考 → 候选） |
|---|---:|---:|---:|---:|---:|
| 6×6 | 0 | 0 | 0 | +0 | 0 → 0 |
| 6×6 | 1 | 1 | 1 | +0 | 1 → 1 |
| 6×6 | 2 | 6 | 1 | +5 | 6 → 1 |
| 8×8 | 0 | 18 | 2 | +16 | 18 → 2 |
| 8×8 | 1 | 1 | 18 | -17 | 2 → 15 |
| 8×8 | 2 | 13 | 2 | +11 | 14 → 3 |

8×8 停滞超时在全部评测局中从 34/300 降至 20/300。按失败局计，分别为 34/34 和 20/24。

| 8×8 方法 | 未拿钥匙 | 拿钥匙未开门 | 开门未到终点 | 开门后到达 / 开门局 |
|---|---:|---:|---:|---:|
| CNN/PPO | 55 | 37 | 81 | 127/208 |
| CNN/PPO + curriculum | 60 | 16 | 42 | 182/224 |
| PPO-LSTM | 20 | 21 | 93 | 166/259 |
| PPO-LSTM + curriculum | 14 | 3 | 17 | 266/283 |
| PPO-LSTM + curriculum + one-hot | 5 | 4 | 15 | 276/291 |

## 训练审计与复现

| 方法 | 三种子的 7×7 步数 | 首次 7×7 步 | 6×6 留出与训练重合数 / 100 | 平均训练及评测（分钟） |
|---|---:|---:|---:|---:|
| CNN/PPO | 0, 0, 0 | —, —, — | 100, 100, 100 | 13.3 |
| CNN/PPO + curriculum | 291,730, 292,143, 288,809 | 500019, 500107, 500022 | 100, 100, 100 | 15.7 |
| PPO-LSTM | 0, 0, 0 | —, —, — | 100, 100, 100 | 40.3 |
| PPO-LSTM + curriculum | 287,634, 286,780, 281,138 | 500002, 500063, 500035 | 100, 100, 100 | 58.7 |
| PPO-LSTM + curriculum + one-hot | 289,967, 276,599, 282,204 | 500475, 500022, 500031 | 97, 100, 100 | 59.7 |

50 万步快照与各自固定尺寸模型的逐参数匹配数为 CNN 3/3、LSTM 3/3。训练布局由运行种子和 Monitor 回合长度重建，逐回合核对有记录的尺寸，并核对步数汇总。新开发和留出布局分别去重并与历史评测布局互斥。6×6 留出有上表所列的训练布局重合，8×8 在所有训练预算中均未出现。训练时间按各运行原有串并行条件记录。

- [逐局留出结果](../../../../runs/next_experiments_20261119/holdout_episodes.csv) · [检查点冻结记录](../../../../runs/next_experiments_20261119/frozen.json) · [训练审计](../../../../runs/next_experiments_20261119/training_audit.json) · [局部动作诊断](../../../../runs/next_experiments_20261119/mask_diagnostic_pairs.csv) · [无效动作分类](../../../../runs/next_experiments_20261119/mask_diagnostic_behavior.csv) · [逐步动作](../../../../runs/next_experiments_20261119/mask_diagnostic_actions.jsonl.gz)
- [成功率图](../../../../runs/next_experiments_20261119/holdout_success.png) · [学习曲线](../../../../runs/next_experiments_20261119/learning_curves.png) · [8×8 失败阶段图](../../../../runs/next_experiments_20261119/failure_stages_8x8.png)
- 8×8 同图轨迹，训练种子 0，地图种子 8000001。 [参考策略](../../../../runs/next_experiments_20261119/trace_1_recurrent_curriculum.json) · [候选策略](../../../../runs/next_experiments_20261119/trace_2_curriculum_one_hot.json)

保留项目原始历史运行和本轮目录后，可从仓库根目录重放固定评测与生成报告。

```bash
ROOT=runs/next_experiments_20261119
python -m src.experiments.next_experiments historical --root "$ROOT"
python -m src.experiments.next_experiments diagnose --root "$ROOT"
python -m src.experiments.next_experiments mask-actions --root "$ROOT"
python -m src.experiments.next_experiments development --root "$ROOT"
python -m src.experiments.next_experiments freeze --root "$ROOT"
python -m src.experiments.next_experiments holdout --root "$ROOT"
python -m src.reporting.next_experiments --root "$ROOT"
```

如需重训，使用不同的运行目录，并用 `train.py --config configs/ppo_baseline_curriculum.json` 为种子 0、1、2 分别写入该目录的 `baseline_curriculum_seed<seed>_1000000`。完成开发集动作诊断后，运行 `python -m src.experiments.next_experiments train-candidate --root <目录>` 生成配置并训练选定的 one-hot 候选。

评测局共享固定地图，训练稳定性依据三次独立训练呈现。配对结果应结合各训练种子的波动解读。
