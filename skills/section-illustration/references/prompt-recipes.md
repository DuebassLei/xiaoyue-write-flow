# 插画提示词配方

## 统一画风后缀

每张图都追加 `assets/style-lock.json` 的同一段 `prompt_suffix`，保证全篇风格一致：

```text
Minimal hand-drawn editorial illustration, white paper background, thin Klein blue and black ink lines, flat, generous negative space, subtle paper texture, deadpan.
```

提示词末尾再补 `Aspect ratio: 16:9.`。负向词：`watermark, logo, color fill, gradient, 3D render, photorealistic, crowded composition`。

## 画面文字（默认直接生成）

默认 `text_mode=inline`：把要画的文字写进提示词，让生图模型连文字一起生成，**不走本地叠字**：

```text
Hand-lettered Chinese text inside the illustration, drawn in the same ink and spelled exactly as given: small section number "一", main title "值不值得转", small caption "先筛，再决定". No other text or watermark.
```

只有生图模型中文支持不好（乱码/缺笔）时，才用 `plan.py --text-mode overlay` 生成无字提示词（追加 `No text, no letters, no numbers, no watermark in the image.`），出图后 `apply.py --annotate` 本地叠字。

## 常用隐喻

### 筛选 / 判断

```text
A large funnel formed by a curling film strip; many small play-button symbols fall into the funnel from above; two blank note cards slide out at the bottom.
```

### 转写 / 时间戳

```text
A long horizontal strip of paper with an audio waveform turning into evenly spaced segments; a fountain pen resting beside it; one segment lightly circled in blue.
```

### AI 处理 / 三步任务

```text
A vintage typewriter feeding a long sheet of paper in, and three short blank cards coming out; a small blue stamp mark on each card.
```

### 截图 / 证据帧

```text
A long horizontal film strip; a single frame is circled with a rough blue marker loop; a pair of scissors is cutting the strip near the circled frame.
```

### 模板 / 复用

```text
A clipboard with a blank grid template; several loose blank note cards being slotted into the grid like puzzle pieces; one hand-drawn arrow shows the flow.
```

### 清单 / 看点

```text
Five blank rectangular index cards fanned out on a desk, slightly overlapping, one card lifted by a paper clip, a small blue dot on each card.
```

### 结尾 / 行动

```text
A closed notebook with a blue ribbon bookmark and a pen resting on top; a single play-button symbol embossed on the cover, lightly circled in blue.
```

## 文案规则

- 标题：删掉编号和动词前缀，只留判断对象，如「值不值得转」
- 小注：一句判断或动作，不超过 12 字，如「先筛，再决定」
- 不写「本节讲什么」这类元叙述
- 不用感叹号，不堆 emoji
