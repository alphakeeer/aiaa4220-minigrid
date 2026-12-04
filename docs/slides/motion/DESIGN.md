# 动态展示设计：学术纸面版（8 分钟主线）

本文是实现依据。叙事、时长、口播沿用 [../PRESENTATION_DESIGN.md](../PRESENTATION_DESIGN.md) 与 [../SCRIPT_ZH.md](../SCRIPT_ZH.md)：9 个场景，33 拍。本文只重新设计“怎么看起来、怎么动”。风格已定为**学术纸面**；`style-samples/` 里的试做只用来比较风格，不再沿用。

## 〇、一句话设计

**把一篇论文的图，变成会自己生长的图。**

- 每一拍只长出一样东西：一条论断，加上支撑它的那一个图形元素。
- 观众看到的不是一张张幻灯片，而是同一批对象在变形：同一张地图、同一种“一个点 = 一局测试”、同一张网络图。
- 停帧时，每一帧都能单独当作论文插图：有坐标轴、单位、样本数和来源。

## 一、试做页为什么不行

| 问题               | 表现                                                              | 新设计怎么改                                                                                                 |
| ------------------ | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| 焦点太多           | 第 2 页一屏 1,200 个点、6 个计数、2 组均值、批注同时可读          | 一拍一个焦点；其余对象退到 35% 并去饱和（focus pull）                                                        |
| 拼贴感             | 四宫格加歪斜的 `TIMEOUT` 印章，像游戏截图拼在论文上               | 取消印章。结局写成等宽字的“事件行”（`× timeout · step 640 · reward 0`），失败与成功只靠图形语法区分          |
| 地图是外来物       | 直接搬 MiniGrid 的黑底、黄门、红三角                              | 地图按纸面重画：浅格、墨色墙、线描钥匙和门；智能体是墨色箭头，轨迹颜色才表示方法                             |
| 颜色语义冲突       | 门和钥匙是黄色，LSTM 是橙色，“开门后失败”是红色，三者挤在一根条上 | 重新分配：蓝 = PPO，橙 = PPO-LSTM，红只用于批注和清空记忆，钥匙和门用浅金填充加墨线（靠形状区分）            |
| 成功和失败只靠颜色 | 灰点与浅色点投影后难分，打印成黑白就丢了                          | 成功是实心点，失败是空心圈：灰度打印和色弱观众都能分                                                         |
| 文字层级乱         | 标题、计数、批注、来源字号相近，没有主次                          | 固定五级字号（第五节）。每拍顶部只有一句论断式标题                                                           |
| 动画只是“出现”     | 元素淡入后不再与下一拍发生关系                                    | 对象在拍与拍之间变形：测试局 → 点 → 条；视野 → 张量 → 网络输入；网络图 → 插入 LSTM → 展开成时间链 → 擦除记忆 |

## 二、参考：高播放量讲解视频的做法

我们取的是“方法”，不是“皮肤”。只借鉴叙事和运动的做法，不模仿任何频道的外观。

| 参考                         | 它为什么好看、好懂                                                                                           | 我们拿来的                                                                         | 我们不拿的                                      |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------- | ----------------------------------------------- |
| **3Blue1Brown**              | 一次只变一样东西；同一个对象从一种表示连续变成另一种，观众看得到“为什么”；颜色从头到尾表示同一个量           | 连续变形（视野块 → 张量 → 网络输入；点阵 → 条形）；颜色即语义；先给形状，后给公式  | 黑底和 LaTeX 式公式墙                           |
| **Primer**（Justin Helps）   | 模拟本身就是主角，统计图从模拟里长出来；同一个场景先给个体，再给群体                                         | 第一张测试图当主角：单局回放 → 300 局统计。个体轨迹先于汇总条形                    | 卡通角色和拟人化                                |
| **Welch Labs**               | 纸面与手写批注，读起来像研究笔记                                                                             | 纸面质感、页边批注（红色、带引线）、图号 `Fig. n`                                  | 手写体正文（投影读不清）                        |
| **回形针 PaperClip**         | 每期先把选题拆成具体问题，按问题组织画面；把信息做成票据、文件等实物；据制作人讲，动效不难，难在理清内容逻辑 | 每拍标题都是一个可检验的论断；配置做成“协议卡”，假设做成“预注册卡”；动效服务于逻辑 | 高密度快剪（我们是 8 分钟口播，节奏由讲者控制） |
| **Distill / 顶会 Oral 插图** | 图注完整、直接标注（不用图例框）、小多图、误差带说明口径                                                     | 曲线末端直接标方法名；每张数据图写清 `3 seeds · ±1 SD`；页边批注写口径             | 纯滚动交互                                      |
| **Apple 发布会的数字页**     | 一个大数字，一个单位，一句话                                                                                 | 主结果的大数字计数到位后不再动                                                     | 广告式形容词                                    |

学习科学方面的依据（决定“怎么动”而非“好不好看”）：

- **Mayer 多媒体学习原则**
  - 信号：用高亮和聚焦指出重点。
  - 一致：删去无关装饰。
  - 冗余：屏上不重复口播全文。
  - 分段：一拍一段，由讲者翻页。
  - 时间邻近：口播与对应画面同时出现。
- **Tversky, Morrison & Bétrancourt (2002)**：动画只有在与概念结构一致（congruence）、速度慢到能看清（apprehension）时才有帮助。因此轨迹回放先放慢、只在“重复行为”段加速，停帧永远是静止可读的。
- **Heer & Robertson (2007)**：数据图的过渡分阶段执行（先轴、再标记、再数值），并保持对象恒常（同一局测试始终是同一个点），观众更容易跟住变化。
- **Alley 的“论断 + 证据”结构**：每页标题是一句完整论断，下方只放支撑它的证据，不用“Results”这类主题词作标题。

## 三、设计概念

1. **主角：第一张 8×8 测试图（episode seed 2000000）。**
   - 冷开场：基线超时。
   - 场景 2 用来讲视野。
   - 场景 5 展开 LSTM 时间链时，用它的真实观测。
   - 场景 8 四个智能体同图分叉。
   - 结尾亮起成功路径。
2. **单位：一个点 = 一局测试。** 实心 = 成功，空心 = 失败。点阵在场景 4 第一次出现，在 7a 加入 LSTM，在 7b 被清空记忆后变空心，在 8d 汇成阶段条形。
3. **图号：** 每个场景的主图带论文式图注（`Fig. 4 · Baseline final test, one dot per episode.`），PDF 每页就是一张带图注的论文图。
4. **页边批注：** 所有口径限制（`n = 3`、`one seed: 9%`、`cause untested`、`wiping also shifts the state distribution`）用红色衬线小字，加一条引线指向数据，像审稿人的批注。它在数据到位之后才出现。

## 四、画布与版式

- 画布 1920 × 1080，所有坐标都在这个逻辑尺寸内。
- 左右边距 120。
- 版式分区：

| 区域   | 纵向位置    | 内容                                                          |
| ------ | ----------- | ------------------------------------------------------------- |
| 页眉轨 | y 40–76     | 幕导航 `I Question · II Fair test · III Evidence`，加讲者胶囊 |
| 论断区 | y 112–250   | 等宽小标（场景号 · 主题），下接衬线论断标题，最多两行         |
| 证据区 | y 280–950   | 主图与页边批注                                                |
| 页脚   | y 1000–1060 | 左：来源（等宽 15px），右：场景编号，底边一条 3px 全片进度线  |

- 主图偏左，页边批注栏在右侧 x 1480–1800；全屏图例外。

## 五、设计令牌

### 5.1 颜色（全片只有一种含义）

| 令牌                             | 值                                            | 含义                                           |
| -------------------------------- | --------------------------------------------- | ---------------------------------------------- |
| `paper`                          | `#F6F3EC`                                     | 纸面；带极淡纤维纹理与缓慢移动的柔光           |
| `card`                           | `#FCFAF6`                                     | 卡片                                           |
| `ink` / `ink2` / `ink3` / `ink4` | `#1B2027` / `#3C444E` / `#6B737C` / `#9AA0A7` | 正文 / 次要 / 注释 / 弱化                      |
| `rule`                           | `#DAD3C6`                                     | 细线、网格线                                   |
| `ppo`                            | `#2C5F9E`（浅 `#DCE6F2`）                     | PPO 基线                                       |
| `lstm`                           | `#D2731C`（浅 `#F7E1CB`）                     | PPO-LSTM、记忆状态                             |
| `fail`                           | `#B9B2A6`                                     | 失败（空心圈）、未达到                         |
| `note`                           | `#B3362B`                                     | 页边批注、清空记忆、限制说明（不用于任何方法） |
| `goal`                           | `#4F9163`                                     | 终点格，只在地图里出现                         |
| `brass`                          | `#E9CF7A`，描边 `ink`                         | 钥匙与门的填充，只在地图里出现                 |

### 5.2 字体（全部 SIL OFL，随工程分发）

| 级别 | 字体                               | 字号   | 用途                   |
| ---- | ---------------------------------- | ------ | ---------------------- |
| D    | Source Serif 4 Semibold（opsz 大） | 96–120 | 大数字、片名           |
| H    | Source Serif 4 Semibold            | 52     | 每拍论断标题           |
| L    | Inter Medium                       | 26–30  | 图中标签、卡片正文     |
| S    | Inter Regular                      | 20–22  | 坐标轴、图注、批注     |
| M    | IBM Plex Mono                      | 15–22  | 小标、来源、配置、步数 |

- 数字一律等宽数字（tabular nums）。
- 观众需要读的字不小于 20px。

### 5.3 地图（纸面版 MiniGrid）

| 元素   | 画法                                                                             |
| ------ | -------------------------------------------------------------------------------- |
| 格子   | `paper` 底，`rule` 细线                                                          |
| 墙     | `#3A4049` 实心                                                                   |
| 钥匙   | 线描钥匙，`brass` 填充                                                           |
| 门     | 关：`brass` 实心加锁孔；开：只剩门框和一条打开的门扇线                           |
| 终点   | `goal` 实心，内有细格纹                                                          |
| 智能体 | 墨色箭头（指向朝向）                                                             |
| 轨迹   | 方法色细线，越早越淡                                                             |
| 视野   | 7×7 窗口用细线框加淡色；被墙挡住的格子加斜线阴影（与 MiniGrid 的可见性计算一致） |

### 5.4 动效令牌

| 动作     | 时长               | 缓动                 | 说明                                             |
| -------- | ------------------ | -------------------- | ------------------------------------------------ |
| 入场     | 拍长的 40–60%      | 四次方缓出           | 上浮 14px，模糊从 4px 到 0                       |
| 标题     | 0.9 s              | 四次方缓出，逐词错峰 | 标题逐词升起，之后关键词下方扫出荧光笔           |
| 镜头     | 拍长的 60–90%      | 三次方缓入缓出       | 推拉时保持焦点不动                               |
| 画线     | 0.8–1.6 s          | 缓入缓出             | 曲线、箭头、轨迹                                 |
| 计数     | 0.9 s              | 指数缓出             | 停下后数字不再动                                 |
| 点阵     | 1.2–2.0 s          | 逐点错峰             | 点沿弧线飞入，到位时由空心变实心（失败保持空心） |
| 聚焦     | 0.5 s              | 缓入缓出             | 非焦点降到 35% 透明度，去饱和，轻微模糊          |
| 退场     | 0.3 s              | 缓入                 | 后退：缩小 2.5%、轻微模糊、淡出，不滑出画面      |
| 停帧     | 由讲者决定         | 静止                 | 读图时保留完整数据与图注                         |
| 场景交接 | 下一场首拍的前 22% | 缓入缓出             | 旧场淡出，镜头按各场分镜移动                     |

禁止的做法：

- 线性运动；
- 弹跳和弹簧（数据元素一律不用）；
- 闪烁频率超过每秒 3 次（开关门回放会抽帧）；
- 文字打字机效果（只用于配置卡里的等宽行）。

## 六、逐拍分镜

拍号对应口播稿。“动画”是按下翻页笔后的运动时长。动画结束即停帧，讲者开口。★ = 进入 PDF 与 PPTX。

### 第一幕 · 问题（成员 1）

#### 场景 1 · 冷开场与标题

**1a ★（7.5 s）**

- 画面：纸面中央是第一张 8×8 测试图（格宽 88）。图下方是图注 `Fig. 1 · PPO (seed 1), unseen 8×8 test map #2000000, greedy actions.`。再下方是一条“回合时间轴”：0–640 的刻度尺。
- 运动：
  - 智能体按真实轨迹走（第 0–6 步，每步 0.45 s）；
  - 第 3 步时间轴落一个钥匙标记，第 6 步落一个门标记；
  - 开门后停顿，推近到与场景 8 相同的 3.5 格宽门口视野。展示两次开关后，时间轴加速到第 640 步；
  - 地图左侧出现计数 `toggle door × 634`；
  - 到 640 时，时间轴末端出现等宽事件行 `× timeout · step 640 · reward 0`，红色细线下划。
- 设计意图：Primer 式的个体故事；先让观众看到问题，再告诉他们问题是什么。

**1b ★（3.2 s）**

- 运动：地图连同图注向右后退（缩到 0.66，停在右半屏），时间轴收起。左侧标题逐词升起：
  - 小标 `AIAA 4220 · PROJECT 3 · MINIGRID TRACK`
  - 标题 `Does memory help an agent that only sees 7×7?`，“memory”下扫出橙色荧光笔；
  - 副标题 `One controlled change to PPO — a recurrent policy — under a fixed protocol, three seeds.`
  - 成员行：三人姓名与学号，等宽字。
- 与此同时，地图上沿智能体画出 7×7 视野框，标题里的 `7×7` 与它同时描边：标题里的词与画面里的形状对上。

#### 场景 2 · 任务与可检验的假设

**2a（2.6 s）** 标题 `The task: pick up the key, unlock the door, reach the goal.`

- 场景交接：镜头向前推。地图换成 6×6 训练图（第一张 6×6 测试图），大尺寸放在左半屏。
- 三个编号针 ①②③ 依次落在钥匙、门、终点上。
- 基线种子 0 的真实 12 步成功路径用蓝色虚线描出。
- 右侧三行动词列表与针号对应。

**2b（3.0 s）** 标题 `It sees a 7×7 window, as symbols, not pixels.`

- 镜头推近智能体（地图停在路径第 2 步的位置），7×7 视野框展开；墙后格子加斜线，标 `occluded`。
- 视野框从地图上“揭下”，飞到右侧，分成三层叠起的格子：`OBJECT · COLOR · STATE`。
- 每格写真实整数编码（墙 2、钥匙 5、门 4、终点 8……）。
- 层侧标注 `7 × 7 × 3`。

**2c（2.2 s）** 标题不变，副行改为 `7 discrete actions`。

- 张量下方一行 7 个动作胶囊，逐个升起：`↺ left · ↻ right · ↑ forward · pick up · drop · toggle · done`。
- 地图上的智能体同步演示“前进”和“拾取”两步，与胶囊高亮联动。

**2d（2.6 s）** 标题 `Train on 6×6. Test zero-shot on unseen 8×8.`

- 张量与动作退场。6×6 地图缩到左侧，标 `TRAIN · 6×6`，身后叠两张错位的纸片，表示每局随机生成。
- 右侧 8×8 地图从小长大，标 `TEST · 8×8 · never seen in training`。
- 两图之间画一根箭头，标 `zero-shot`。

**2e ★（3.4 s）** 标题 `Hypothesis: carrying history within an episode raises final 6×6 success.`

- 8×8 测试图移到左侧，智能体放在开门之后的位置，7×7 视野框里已经看不到门（钥匙在手上，按 MiniGrid 的编码仍出现在智能体自己那一格）；批注 `the door is behind it: out of view`。
- 右侧落下一张“预注册卡”（左边一条橙色竖线）：
  - `H₁` 同样 1M 步预算下，循环策略的最终 6×6 成功率（3 种子均值）更高；
  - `Falsified if` 3 种子均值没有提高；
  - `Primary metric` final 6×6 success · greedy · 100 fixed test maps。

#### 场景 3 · 精确的基线与技术理解

**3a ★（3.8 s）** 标题 `Baseline: the official MiniGrid + SB3 tutorial, reproduced as written.`

- 网络从左到右生长：
  1. 输入块 `7×7×3`（从 2b 的张量位置飞入，保持形状）；
  2. 三片卷积层，厚度表示通道数：`Conv 2×2 · 16 → 32 → 64`；
  3. 128 维特征条 `128-D features`；
  4. 分成两支：`Actor MLP 64→64 → π (7 actions)` 与 `Critic MLP 64→64 → V`。
- 一个光点沿数据流走一遍，经过之处依次点亮。
- 右下角两枚小标：`normalize_images = False · symbolic input` 与 `167,096 parameters`。

**3b（2.6 s）** 标题 `Sparse reward: only the goal pays, and faster pays more.`

- 网络缩到上方变成一条细带，下方长出奖励图：横轴步数 `t`（0 → T），纵轴奖励 0–1。
- 直线从 (0, 1) 画到 (T, 0.1)，在 T 处跌到 0，标 `timeout → 0`。
- 公式 `r = 1 − 0.9 · t / T` 用衬线字。
- 两个刻度 `T = 360 (6×6)` 与 `T = 640 (8×8)`。
- 曲线上落两个真实样本点（8×8）：
  - LSTM 种子 0 第 18 步到达：`0.975`；
  - 冷开场的基线：`timeout · 0`。

**3c ★（3.0 s）** 标题 `Protocol frozen before any comparison.`

- 奖励图后退，中央落下一张“协议卡”（卡片自上而下展开），等宽字逐行打出：
  - `3 seeds × 1,000,000 env steps · same PPO hyper-parameters`
  - `eval every 50k on 100 dev maps · final greedy test on fixed maps`
  - `MiniGrid 3.1.0 · Gymnasium 1.2.2 · SB3 2.7.1 · PyTorch 2.5.1 (CPU)`
  - `macOS ARM64 · 1 env · 1 thread · commit 6a9e600`

#### 场景 4 · 基线复现证据

**4a（3.4 s）** 标题 `Baseline reproduced: strong on 6×6, weak on unseen 8×8.`

- 左侧一张缩小的 6×6 地图“吐出”点：每局测试一个点，沿弧线飞到 3 个 10×10 点阵（种子 0–2）。
- 第二行 8×8 同理（地图换成 8×8）。
- 点到位时，成功的填实蓝色，失败的保持空心。
- 每块下方计数：`98 · 92 · 82` / `42 · 45 · 58`。
- 图注 `Fig. 4 · Final test, one dot = one episode, 100 fixed maps per block.`

**4b ★（2.4 s）**

- 每行三个点阵右侧，一个花括号把三块收拢，指向大数字：`90.67% ± 8.08` 与 `48.33% ± 8.50`，计数到位。
- 数字下方常驻小字 `mean ± sample SD over 3 training seeds`。

**4c（2.4 s）**

- 点阵后退；右侧页边升起三行检查，每行前的勾逐个画出：
  - `exactly 1,000,000 steps (488 × 2,048 + 576)`
  - `final weights finite (no NaN)`
  - `checkpoint reload reproduces the test score`

**4d（2.2 s）**

- 页边底部一张小卡，虚线边框（表示“不进入比较”）：`Earlier Windows cohort: 65.33% / 28.33%, seed 1 never learned → reported separately, never mixed.`

### 第二幕 · 公平地检验（成员 2）

交接时左下角升起名条：`2 · Zilang Zeng · the change & the protocol`。

#### 场景 5 · 一个受控改动

**5a（3.2 s）** 标题 `Add an LSTM inside each branch.`

- 场景 3 的网络图回到原位，与 3a 停帧完全一致。
- 128 维特征之后的连线“裂开”：右半部分平移让出空间，两个橙色方块 `LSTM · 128` 落入 actor 与 critic 两支，标 `NEW`。
- 参数计数从 `167,096` 滚到 `431,288`。

**5b（3.4 s）** 标题 `The hidden state carries over steps and resets each episode.`

- LSTM 方块沿时间轴“展开”成一排 6 个单元（t = 0 · 2 · 5 · 8 · 12 · 17，含拾取与开门两步），单元之间橙色箭头传递 `h`，单元下方是该步真实动作。
- 每个单元上方是第一张 8×8 测试图上 LSTM 种子 0 对应步的真实 7×7 视野缩略图。
- 画到穿过门之后、门已不在视野里的那一格，标注 `door out of view`。
- 时间链右端一条竖虚线 `new episode → h = 0`。

**5c ★（3.4 s）** 标题 `Everything else is held fixed.`

- 时间链收起。两栏对照：
  - 左栏 `HELD FIXED`：七行，每行前一把锁依次落下：`observation · CNN · sparse reward · PPO hyper-parameters · 1M steps · seeds 0–2 · greedy test`；
  - 右栏 `CHANGED`：两行，橙色：`167k → 431k parameters` 与 `sequence minibatches (SB3-Contrib RecurrentPPO)`。
- 右栏下方一个指向后文的引线批注 `→ parameter count controlled in Scene 7b`。
- 角标 `Project handbook, p. 3 · primary improvement option 2: Memory`。

#### 场景 6 · 受控协议

**6a（2.8 s）** 标题 `Both methods run through the identical pipeline.`

- 两条横向轨道（蓝、橙）并行，各有一个小方块代表一次训练，同步穿过四道闸：`1M budget` → `seeds 0 · 1 · 2` → `same fixed test maps` → `same evaluator`。
- 每过一道闸，闸亮一下。

**6b（3.2 s）** 标题 `Dev maps draw curves. Test maps are opened once.`

- 两个“地图盒”：
  - `DEV · maps 1,000,000–1,000,099`：引线连到一枚小曲线图标，写 `curves only, no tuning`；
  - `TEST · maps 2,000,000–2,000,099`：带锁；时间轴走到 `1M · final model` 时锁打开一次。
- 页边批注 `no best-checkpoint picking`。

**6c ★（3.2 s）** 标题 `The unit of uncertainty is the training seed (n = 3).`

- 上半：主指标大字 `Final 6×6 success` 与 `8×8 zero-shot success`；下方一行次要指标胶囊：`mean return · median steps (successes) · dev AUC · steps to 80% · wall-clock`。
- 下半是不确定性图解：
  - 三个种子图标，各自牵着一块 100 点小点阵；
  - 右侧写 `n = 3 independent runs`；
  - 旁边一行被红线划掉的 `n = 300 episodes`。

#### 场景 7a · 主结果

**7a-1 ★（3.8 s）** 标题 `On 6×6, the LSTM ends higher and steadier.`

- 分阶段画图：
  1. 坐标轴与网格；
  2. 两条均值线从左到右生长（蓝先、橙后，错开 0.2 s）；
  3. ±1 SD 阴影铺开；
  4. 方法名直接标在线末端。
- 图注 `Fig. 7a · 6×6 dev success, 3 seeds, 100 dev maps per point, band = ±1 SD.`

**7a-2（2.2 s）**

- 80% 虚线水平画过；两根竖线从各自均值线首次达到 80% 处落下：`350k`（蓝）与 `450k`（橙）。
- 标签 `first reaches 80%: 350k → 450k`。

**7a-3 ★（3.6 s）** 标题 `Final 6×6 test: all three seeds improve.`

- 曲线图退场（向后退一步淡出）。
- 三个种子从左到右依次出现。每列配对显示 PPO 和 PPO-LSTM 的点阵、成功率与差值。
- 先读三组差值（+2、+6、+18 个百分点），再读下方均值 90.67% → 99.33%。图注给出样本标准差与每个点的含义。

**7a-4 ★（2.8 s）** 标题 `On unseen 8×8, the gain does not hold across seeds.`

- 三列原位换为 8×8 测试。前两列均提高 34 个百分点，第三列从 58% 降至 9%，细框圈出对应点阵。
- 下方汇总均值 48.33% → 54.67%，样本标准差分别为 8.50 和 39.58 个百分点。

**7a-5 ★（3.0 s）** 标题 `The price: slower learning and about 3× training time.`

- 点阵退场。四行“哑铃图”（同一刻度上，蓝点 → 橙点，中间一条连线），逐行画出：
  - `dev AUC 0.743 → 0.642`
  - `steps to 80% 350k → 450k`
  - `training time 12.5 → 38.9 min`
  - `median steps to goal, 8×8` 从数据计算
- 每行右端一个红色小标写明代价：`−0.101` · `+100k steps` · `3.1× longer` · `+2.3 steps`。

### 第三幕 · 证据与边界（成员 3）

交接名条：`3 · Zishen Lai · mechanism, cases & conclusions`。

#### 场景 7b · 机制检验

**7b-1（2.8 s）** 标题 `Is it the memory? Wipe it before every action.`

- 5b 的时间链回来（同一位置、同一组视野缩略图）。
- 一块红色细线“擦除条”从左扫到右；每经过一个单元，`h` 箭头断开，单元内部变成斜线阴影，标 `h ← 0`。
- 上方一行固定条件：`same weights · same maps · same greedy rule`。

**7b-2 ★（3.2 s）** 标题 `Without memory, success falls on every seed and both sizes.`

- 两组“斜率图”（6×6、8×8）。每组三条线，从 `normal`（橙实心点）连到 `wiped`（红空心圈），逐条落下：
  - 6×6：`100 → 63 · 98 → 83 · 100 → 68`
  - 8×8：`76 → 35 · 79 → 17 · 9 → 3`
- 组均值大字 `−28.0 pp` 与 `−36.3 pp`（红）。
- 页边批注 `wiping also shifts the state distribution → "uses history", not "learned a map"`。

**7b-3 ★（3.0 s）** 标题 `More parameters alone do not close the gap.`

- 横向条形，两组（6×6、8×8），三种模型：`PPO 167k` · `param-matched MLP 431k` · `PPO-LSTM 431k`。条从 0 长出，数值在条端计数：
  - 6×6：`95.67 · 83.33 · 99.67`
  - 8×8：`38.67 · 15.67 · 58.67`
- 匹配 MLP 用墨色斜线填充。
- 顶部标签 `separate common test pool (maps 5,000,000+) · 3 seeds`。
- 页边批注 `architectures still differ`。

#### 场景 8 · 成功与失败（8a–8c 同时导出为演示视频）

**8a（6.0 s）** 标题 `Same map: all four take the key at step 3 and open the door at step 6.`（四者前 6 步的转向方向不完全相同，所以不说“前 6 步完全一致”。）

- 四张地图一行排开（格宽 44），图上方标签：`PPO-LSTM · seed 0` · `PPO · seed 1` · `PPO-LSTM · seed 2` · `PPO-LSTM · seed 0 · memory wiped`。
- 四图下方共用一条回合时间轴。
- 四个智能体同步走第 0–6 步（每步 0.6 s），时间轴在第 3、6 步同时落下钥匙和门标记。

**8b ★（14.0 s）** 标题 `Only one agent goes through the door.`

- 第 6 步之后：
  - LSTM 种子 0 按常速走到终点（第 18 步），橙色轨迹描出，终点格亮起，事件行 `✓ goal · step 18 · reward 0.975`；
  - 共用时间轴淡出。依次推近三张图的门口，各自回放开门后的四次真实动作，再切至第 640 步的终局；
  - 三格依次出现事件行：`× timeout at step 640 · toggled the door 634×`、`… turned left / right 634×`、`… turned in the doorway 633×`（按轨迹逐条计数）。
- 三张失败图边框变成空心虚线，与“空心 = 失败”一致。

**8c ★（4.6 s）** 标题 `Two successes, two failures, picked by rule.`

- 四图缩成一行，上移。下方第五张小图：6×6 第一张测试图，基线种子 0，12 步成功（蓝色轨迹快放）。
- 底部规则（与 trace manifest 一致）：`Each case is the first test map or the first failure of its run`；成功 = LSTM s0 与 PPO s0（6×6）的首张测试图；失败 = PPO s1 的首个 8×8 失败、LSTM s2 的首个“开门后” 8×8 失败；清空记忆一格是诊断，不计入四条。

**8d ★（3.6 s）** 标题 `Memory gets more agents to the door. Failures move to after it.`

- 小图退场。300 局点阵（每种方法 3 块 × 100）在镜头里重新排序，按阶段分成三段，再压扁成堆叠横条：
  - `failed before the door`：空心灰
  - `failed after the door`：空心红边
  - `success`：实心方法色
- 数值：PPO `78 · 77 · 145`；LSTM `34 · 102 · 164`。LSTM 的“开门后失败”段里，种子 2 的 74 局用斜线标出。
- 顶行标签 `door opened 222 → 266 of 300`。
- 页边批注 `observed: door toggling, left–right turns · cause not yet tested`。

#### 场景 9 · 结论与提问

**9a ★（3.2 s）** 标题 `What we can claim, ordered by strength of evidence.`

- 三行结论逐行展开，每行左侧是证据强度刻度（三格）：
  1. `●●●` `6×6: 90.67 → 99.33%, all 3 seeds up → hypothesis supported`
  2. `●●○` `Wiping memory: −28.0 / −36.3 pp → the policy uses history`
  3. `●○○` 虚线边框：`8×8 transfer unstable across seeds (SD ≈ 40) · ~3× training time`

**9b ★（3.2 s）**

- 结论卡上移，一条细分隔线下方是灰底区，左上角标 `FOLLOW-UP DIAGNOSTIC · different recipe & maps · not the primary comparison`。
- 一根横条从 `91.2%` 长到 `99.1%`，标 `same frozen weights: greedy → sampled actions`。
- 三枚标签依次贴上：`curriculum + one-hot` · `5 seeds` · `200 new 8×8 maps`。
- 角标 `planner & full chain → backup`。

**9c（3.0 s）**

- 右侧 `Fig. 1` 的地图回来（与冷开场同一张图），LSTM 种子 0 的成功路径用橙色描出，终点亮起：首尾呼应。
- 左侧：
  - `Next: the same decoding test on the primary weights.`
  - 三人分工各一行；
  - `Thank you — questions welcome.`

### 备用页（问答时用数字 + 回车跳转，不计时）

| 页  | 内容                                                                                              |
| --- | ------------------------------------------------------------------------------------------------- |
| B1  | 帧堆叠对照：`64.33 ± 55.72`，一个种子完全失败                                                     |
| B2  | 后续诊断全链：课程 + one-hot → 采样 → 加局部规划器 `99.90 ± 0.15`；规划器不是学到的，不作主线结论 |
| B3  | 环境与平台：版本表、Windows 批次                                                                  |
| B4  | 逐种子次要指标全表                                                                                |

## 七、工程与交付

| 产物                | 怎么来                                                                  | 用途                                                     |
| ------------------- | ----------------------------------------------------------------------- | -------------------------------------------------------- |
| 现场放映 `player/`  | `python3 tools/serve.py` 后打开 `http://127.0.0.1:8767/player/`         | 上台，翻页笔逐拍；`P` 打开演讲者视图（讲稿、计时、问答） |
| 整片 MP4            | `mh render exports/talk-v1.mp4`                                         | 电脑出问题时的备用                                       |
| 演示视频（约 32 s） | `node tools/render-demo.mjs`：只渲染场景 8（8a–8d），从空白纸面开始     | 单独提交的演示视频                                       |
| PDF                 | `node tools/export-pdf.mjs exports/talk.pdf --final`（每个 ★ 停帧一页） | 提交的幻灯片                                             |
| PPTX                | 由 PDF 页图生成（每页一张整页图，讲稿放进备注）                         | 格式要求                                                 |

- 工程沿用 motion-essay 的结构：同一份场景代码，每一帧都是时间的纯函数，现场放映与 `mh` 渲染画面完全一致。
- 数据全部由 `tools/build_data.py` 从仓库里的 CSV 与轨迹 JSON 生成，不手抄。

## 八、验收清单

- [ ] 每拍停帧只有一个视觉焦点；标题是一句完整论断。
- [ ] 每张数据图有轴名与单位、`n = 3 seeds`、不确定性定义、来源行。
- [ ] 所有上屏数字来自 `build_data.py` 生成的数据。
- [ ] 观众需要读的字不小于 20px；文字之间无遮挡、不出画。
- [ ] 成功 / 失败在灰度下可分（实心 / 空心）。
- [ ] 红色只出现在批注、清空记忆与限制说明上。
- [ ] 动画无线性运动、无弹跳、无每秒 3 次以上的闪烁。
- [ ] 演示视频 30–60 秒；PDF 每页可单独阅读。
