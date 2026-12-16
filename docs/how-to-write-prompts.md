# 写 prompt 的速查表

> 配套阅读：[`prompts/07-continuity-locks.md`](../prompts/07-continuity-locks.md)（连戏锁）、[`prompts/08-slot-order.md`](../prompts/08-slot-order.md)（9 槽 / 7 槽）、[`prompts/10-model-adapters.md`](../prompts/10-model-adapters.md)（模型语法）、[`prompts/12-asset-layer.md`](../prompts/12-asset-layer.md)（自用资产 / `@图片N`）。

配套 `prompts/04-shot-to-image-prompt.md` 与 `prompts/05-shot-to-video-prompt.md`。查词、避坑用。

## 景别（中 / 英）

| 中文 | English | 用途 |
|---|---|---|
| 大远景 | extreme wide shot / establishing shot | 建立空间、交代环境 |
| 远景 | wide shot / long shot | 人物与环境关系 |
| 全景 | full shot | 全身动作 |
| 中景 | medium shot | 对话、上半身动作 |
| 中近景 | medium close-up | 情绪 + 手势 |
| 近景 | close shot | 面部表情 |
| 特写 | close-up | 细节、情绪 |
| 大特写 | extreme close-up | 眼睛、水滴、刃口 |

## 运镜（中 / 英）

固定机位 static；缓推 slow push-in；后拉 pull-back；横移 tracking shot；摇镜 pan；俯仰 tilt；环绕 orbit / arc；半环 half-arc around；手持跟拍 handheld follow；升格 slow motion；俯拍 top-down / bird's-eye；仰拍 low angle；过肩 over-the-shoulder；主观 POV。

## 光线词

| 想要的感觉 | 写什么 |
|---|---|
| 深夜孤灯 | single warm lantern, pool of warm light in darkness |
| 雨夜轮廓光 | cold rim light, backlit rain streaks |
| 火光 / 火花 | flickering firelight, sparks illuminating faces |
| 月光 | soft moonlight, blue hour |
| 室内窗光 | window light from camera-left, volumetric dust |
| 高对比 | chiaroscuro, deep shadows, high contrast |
| 柔 | diffused overcast light, soft shadows |

## 质感 / 镜头词

35mm film grain、anamorphic lens、shallow depth of field、wide-angle 24mm、telephoto compression、Kodak-like color、photorealistic、cinematic grading、volumetric fog、bokeh、wet surfaces、practical lights。

## 负面词

通用起手式：

```
modern clothing, text watermark, deformed hands, extra fingers, overexposed, blurry face
```

按题材加：`anime, cartoon`（要写实时）、`daylight`（要夜景时）、`clean dry ground`（要雨时）、`logo, brand`、`plastic skin`。

## 常见废片与修法

| 现象 | 原因 | 修法 |
|---|---|---|
| 两镜之间人脸 / 服装变了 | 角色描述每镜都重写 | 固定一段英文角色短语，逐镜逐字复用 |
| 画面糊、主体不清 | prompt 塞了太多环境细节 | 保「主体 + 动作 + 光」，环境压到半句 |
| prompt 被"穿帮"忽略 | 写了抽象词（悲伤、命运） | 改成可见的东西（低头、指节发白、雨滴） |
| 视频里乱切镜头 | video prompt 写了"然后""接着" | 一镜只留一个动作链；切镜交给剪辑 |
| 画面里文字乱码 | 要求了招牌 / 字幕 | 画面里不写字，后期加 |
| 雨夜发灰 | 没写光从哪来 | 写 single warm lantern / cold rim light |
| 人物多出来 | 写了 crowd / 一群人 | 只点 1–2 个主角，其余用「两个剪影」 |
| 构图太满 | 全是特写，没有建立空间 | 开场补一个大远景/远景，景别递进 |

## 模型适配速查

| 模型族 | Prompt 语言 | 时长约束 | 负面词 |
|---|---|---|---|
| Seedream / 即梦 | 中英皆可 | — | 字段支持 |
| Flux | 英文更稳 | — | 多数入口不支持，正面词里回避 |
| Midjourney | 英文 | — | 用 `--no` 参数 |
| Kling 可灵 | 中英皆可 | 5s / 10s 档 | 入口不一 |
| Seedance | 中英皆可 | 5s / 10s 档 | 入口不一 |
| Runway / Veo / Sora | 英文 | 按档位 | 少用负面词，正面写清 |

原则：`duration_sec` 只需落在模型支持的档位附近；最终成片时长靠剪辑时间线收敛。

## 检查命令

```bash
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json --json
python3 scripts/storyboard.py assets   examples/zhulin-yeyu.json
python3 scripts/storyboard.py canvas-plan examples/zhulin-yeyu.json --project-id <uuid>
python3 scripts/storyboard.py prompt   examples/zhulin-yeyu.json S01 --kind all
```
