# 封面提示词模板

默认交付「中文 + 英文」两份。图文模式保留主标题，纯图模式不带文字。

## 一、图文模式（公众号首图）

```text
主题：{title} · 公众号文章封面
用途：微信公众号首图，{ratio} 横版
受众：{audience}
情感基调：{tone}
内容背景：{summary}
画风：风格编号 {style_id}，{style_name}。核心特征：{style_features}
主题色：{color}，单色统领画面，最多一个点缀色
构图要求：
1. 先设计一个视觉隐喻，再出图，不要直接堆叠文章里的名词
2. 画面主体明确，留白充足，缩到手机列表尺寸仍能辨认
3. 主标题文字必须准确呈现：「{title}」，字号最大，最多两行
4. 最多一行副标题，其他小字尽量没有
5. 文字参与构图，图文一体，不要做成后期贴上的横条
禁止：错别字、乱码、水印、二维码、logo、密集小字、多人合影、无关装饰
```

## 二、纯图模式

去掉主标题相关要求，其余不变。适合标题由排版层叠加的场景。

```text
主题：{title} · 公众号文章配图
用途：微信公众号首图，{ratio} 横版
情感基调：{tone}
内容背景：{summary}
画风：{style_id} · {style_name}。{style_features}
主题色：{color}
构图：先设计隐喻，再出图；主体明确，留白充足，无文字
禁止：任何文字、错别字、水印、二维码、logo、密集元素
```

## 三、英文版（模型对英文更稳时使用）

```text
Editorial cover illustration for a WeChat article.
Topic: {title}
Audience: {audience}
Mood: {tone}
Context: {summary}
Visual style: {style_name} ({style_id}); {style_features_en}
Color: {color_en}, single dominant color, at most one accent.
Aspect ratio: {ratio}.
Composition: design a visual metaphor first, then render. One clear subject,
generous negative space, readable at mobile thumbnail size.
Main title text (render exactly, largest element, max two lines): "{title}".
At most one short subtitle; avoid any other small text. Text must be part of
the composition, not a pasted banner.
Negative: gibberish text, typos, watermark, QR code, logo, dense small text,
crowded collage, unrelated decoration.
```

## 四、负向约束（通用）

```text
错别字，乱码，残缺文字，水印，二维码，logo，密集小字，多人合影，
杂乱拼贴，多个视觉焦点，过度饱和，塑料质感，3D 渲染感，无关装饰
```

## 五、风格特征描述（写进提示词，降低模型漂移）

| 编号 | 中文特征 | English |
| :--- | :--- | :--- |
| `#FA-018` | 极简线条、大面积留白、冷幽默、低饱和 | Minimal line art, generous white space, deadpan humor, low saturation |
| `#FE-053` | 毛笔与墨线、松弛断续、纸面微暖、少量点染 | Loose brush and ink lines, broken strokes, warm paper, sparse color accents |
| `#FC-029` | 当代水墨、手写感、纸面肌理、低饱和 | Contemporary ink wash, handwritten feel, paper texture, muted palette |

编号只是辅助。模型不认编号时，以上特征描述必须保留。

## 六、出图后检查

- 主标题是否准确，有没有缺笔或乱码
- 缩略到手机尺寸，标题是否仍可读
- 是否只有一个主色和一个视觉焦点
- 遮住标题，画面是否仍能猜到主题
- 有没有多余小字、水印或 logo
