# 单镜头 → 生图 prompt

## 公式

```
[shot size + angle] + [subject + appearance] + [action frozen at moment] + [environment] + [lighting] + [color palette] + [lens / film / style] + [aspect ratio]
```

- **景别**：extreme wide shot / wide shot / full shot / medium shot / medium close-up / close-up / extreme close-up，可加 low angle / high angle / over-the-shoulder / top-down
- **主体**：先是谁、穿什么、手拿什么；外貌特征一次写清，后续镜头逐字复用
- **凝固瞬间**：选一个静止帧能看懂的姿态（雨珠将落、剑锋贴喉、袖口扬起）
- **环境**：地点 + 天气 + 时间 + 背景深度（bokeh / mist / crowd）
- **光线**：单点暖灯 / 月光 / 逆光轮廓 / 火光；写「光从哪来、打到什么上」
- **色调**：参照 `style.palette`，冷背景 + 一点暖色最容易稳
- **镜头与质感**：35mm film grain / anamorphic / shallow depth of field / Kodak-like
- **画幅**：`16:9`（或与 `style.aspect_ratio` 一致）

## 模板

```
Cinematic {shot_size} of {subject}, {action}, in {environment}, {lighting}, {palette} tones, {lens_texture}, {aspect_ratio}
```

示例（《竹林夜雨》S03）：

```
Cinematic medium shot of a white-robed swordsman and a black-clad assassin clashing blades in a rain-drenched bamboo forest at night, sparks flying at the point of impact, rain frozen mid-air, dramatic warm spark light on their wet faces, dark teal surroundings, dynamic composition, photorealistic, 35mm film grain, 16:9
```

负面词（负面词不匹配 Seedream / MJ 时写在单独字段或作为 `negative_prompt` 传入）：

```
modern clothing, text watermark, deformed hands, extra fingers, overexposed, blurry face
```

## 常见坑

- 词太多主体反而糊：先保主体 + 光 + 一丝动作，再加环境细节。
- 「电影感」这种空词不顶用；换成具体镜头/胶片/光线词。
- 多人物镜头分开写位置（left / right / center），别用「一群人」。
- 相邻镜头复用同一串角色描述，换镜头但别换描述，否则人脸/服装会漂移。
- 不要在画面里要求精确文字（牌匾、字幕），模型写不对就用后期。
