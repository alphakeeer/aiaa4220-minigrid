# 动效版 Pre（学术纸面）

设计与分镜见 [DESIGN.md](DESIGN.md)，口播见 [../SCRIPT_ZH.md](../SCRIPT_ZH.md)。整片是一条时间线：同一份场景代码，现场放映、`mh` 渲染的视频和 PDF 画面完全一致。

## 现场放映

```bash
python3 tools/serve.py
```

打开 `http://127.0.0.1:8767/player/`。首次打开停在开场第 0 步静帧，点击画面或按 → / 空格开始播放冷开场，Home 可重播。翻页笔 / → 播放下一拍，← 回到上一拍的停帧，停帧可一直保留到讲者翻页，`P` 打开演讲者视图（讲稿、计时、问答预案），`End` 跳到结论页，结论页之后继续按 → 是备用页 B1–B4。电脑偏慢时在网址后加 `?lite`。

## 导出

| 产物 | 命令（在本目录运行） |
|---|---|
| 整片 MP4 | `mh render exports/talk.mp4` |
| 演示视频（场景 8，约 32 秒） | `node tools/render-demo.mjs exports/demo-scene8.mp4` |
| 提交用 PDF（每个场景的结论停帧 + 标 ★ 的停帧） | `node tools/export-pdf.mjs exports/talk.pdf --final` |
| PPTX（每页一张整页图，讲稿在备注里；先导出上一行的 PDF） | `node tools/export-pptx.mjs exports/talk.pptx` |
| 逐拍 PDF | `node tools/export-pdf.mjs exports/talk-beats.pdf` |
| 单文件离线 HTML（双击即可放映，含字体与演讲者视图） | `node tools/bundle-single.mjs exports/talk-standalone.html` |

`exports/`、`.tmp/`、`.mh/` 都是生成物，已在 `.gitignore` 中。导出 PDF 和演示视频时脚本会临时改写 `mh.json` 的入口，结束后自动还原；两者不要同时运行。

## 数据

主要上屏数据由 `tools/build_data.py` 从结果 CSV 与轨迹 JSON 生成到 `src/talk/data.js`。结果更新后重跑：

```bash
python3 tools/build_data.py
```

备用页 B1 的帧堆叠逐种子成功率取自 `docs/EXPERIMENT_HISTORY.md`。9b 训练对照的逐种子成功率取自 `docs/results/summary/next_experiments/REPORT.md`，在 `src/talk/scenes/s9-close.js` 中计算均值和百分点变化。

## 结构

- `src/talk/scenes/`：每个场景一个文件（`s1-open.js` … `s9-close.js`，备用页 `sb-backup.js`），顺序在 `index.js`。
- `src/talk/world.js`：MiniGrid 地图、回放与 7×7 视野（按 MiniGrid 3.1 的 `process_vis` 计算遮挡）。
- `src/talk/net.js`、`chain.js`、`dots.js`：网络图、LSTM 时间链、“一点一局”点阵，跨场景复用同一坐标。
- 改完场景后运行 `node tools/timeline.mjs` 同步 `mh.json` 的总时长。
