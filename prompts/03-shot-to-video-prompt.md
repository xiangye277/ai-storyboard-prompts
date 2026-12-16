# 单镜头 → 生视频 prompt

## 公式

```
[camera move] + [subject motion → result] + [speed / slow-motion] + [environmental motion] + [lighting change] + [duration]
```

- **运镜**：static / slow push-in / pull-back / handheld follow / orbit / half-arc around / whip pan；一镜只用一种主运镜
- **主体动作**：写「从什么到什么的动作路径」，而不是静态描写（已由 image_prompt 承担）
- **速度与节奏**：slow motion 120fps / 240fps、real-time、brief freeze at contact
- **环境运动**：rain streaks slanting、bamboo bending in wind、lantern flame trembling
- **光线变化**：sparks illuminate faces、lantern glow flickers
- **时长**：文末写 `{n} seconds`；与 `duration_sec` 一致

## 模板

```
{camera_move}, {subject_motion}, {env_motion}, {light_change}, {speed}, {n} seconds
```

示例（《竹林夜雨》S04）：

```
Slow motion, camera arcs halfway around a white-robed swordsman bending backward as a blade passes within inches of his face, sleeve fabric and rain droplets suspended in air, bamboo leaves spin past the lens, shallow depth of field, 240fps feel, 5 seconds, no cuts
```

## 首尾帧 / 图生视频时

- 视频 prompt 只写「从这张首帧开始发生什么」，不重复首帧的静态描述。
- 动作量小于模型上限：5 秒内只安排一个主要动作链（一个转身 / 一次挥剑 / 一个镜头推移）。
- 慢动作镜头在 `notes` 里写明，拿到素材后可能在剪辑软件里再变速。

## 常见坑

- 在视频 prompt 里指定「切换场景 / 切镜头」通常无效或变糊：一个镜头一次生成，剪辑留给时间线。
- 多动作镜头拆成两个镜头，不要写「先…然后…再…」超过两拍。
- `no camera shake` 写进静态镜头能减少随机抖动；手持镜头则保留 handheld。
- 文末秒数不要和 `duration_sec` 冲突。
