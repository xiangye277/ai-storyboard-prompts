# 06 · 连续性检查清单（拿到分镜表后逐镜过一遍）

先跑机械检查，再做人工审片。有问题把「怎么改」写进对应镜头的 `notes`，或直接改字段。

```bash
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json   # 结构 + 资产层（文件 / sha256 / refs）
python3 scripts/storyboard.py gates    examples/zhulin-yeyu.json   # 9 道质量门
python3 scripts/storyboard.py assets   examples/zhulin-yeyu.json   # @图片N 映射 + 过期检查
python3 scripts/storyboard.py render   examples/zhulin-yeyu.json -o storyboard.md
```

## 机械能查的（交给命令）

| 项 | 谁查 | 规则 |
|---|---|---|
| 镜号连续唯一 | `validate` / G1 | `S01` 起不跳号 |
| 景别 / 时长 / 必填字段 | `validate` | 8 档景别、1–15 秒 |
| 拍覆盖 | G3 | 每拍恰好认领一次、按顺序 |
| 连戏锁逐字 | G4 | `phrase` 原字在 `image_prompt` + `video_prompt` |
| 景别节奏 | G5 | 不连续三镜同档 |
| 台词预算 | G6 | 字数 ≤ `duration_sec × 5` |
| 空泛词 | G7 | 无 `masterpiece` / `8K` 等 |
| 首尾状态 | G8 | 每镜有 `start_state` / `end_state` |
| 资产层 | `validate` + G9 + `assets` | 文件存在、sha256 未漂、`refs` 与 `@token` 对齐 |

## 人要看的（逐镜过）

| 项 | 检查什么 | 常见修法 |
|---|---|---|
| 角色外观 | 同一角色的服装、发型、配饰、武器在相邻镜是否逐字一致 | 用 `lock_phrase` + `continuity_locks`，复制不改写；近景/特写再挂 `@A-CH1-FACE` |
| 光向 | 主光从哪侧来（左/右/上）；相邻镜明暗方向是否一致 | 统一写 `key light from frame-left` 或「暖灯居中」；换向给戏内理由 |
| 道具状态 | 孤灯、剑、水洼等随剧情变化（灯灭/剑断/雨停） | 在 `props[].state` 与镜头 `notes` 写明状态进入下一镜 |
| 空间 / 轴线 | 两人左右位置（白衣左 / 黑衣右）是否翻转 | 越轴必须有中性镜头，并在 `notes` 写 `cross the line` 的理由 |
| 时间 / 天气 | 雨量、天色随镜头递进符合「雨停」等设定 | 同步更新 `action` / `sound` / `lighting` |
| 节奏 | 景别有递进，无三连同档 | 大远景 → 特写 → 中景 → 近景 → 远景 |
| 时长 | 各镜 `duration_sec` 之和 = 目标（±1s），= Σ beats | 调过渡镜，不砍每镜 |
| 画幅 | 所有 prompt 结尾画幅与 `style.aspect_ratio` 一致 | 批量替换 |
| 参考图 | 每镜 `refs` 都用得上；`@A-...` 替换成 `@图片N` 后指向正确 | `assets` 表对照；增删素材后重跑 `render` |
| 资产版本 | 素材换过图之后已 `--pin`，没有 `STALE` | `assets --pin` → 再跑 `validate` / `gates` |
| 安全 | 无真实名人名、无精确文字/数字要求、无版权 IP 名 | 改成通用描述 |

## 资产层专用检查（v1.2 / v1.3 设定表）

1. **tier 1 锚点齐全**：每个主要角色有正面全身，场景有 16:9 锚点，关键道具有独立图。
2. **派生图挂对 parent**：正脸/侧面/背面只参考锚点，不改锚点去迁就派生图。
3. **共享资产一致**：`A-CH1-FRONT` 同时用于 S01–S05，改一张就影响全部镜头 → 重新 `--pin` 后重出相关关键帧。
4. **编号稳定**：`assets` 输出的 `@图片N` 与上传到画布的顺序一致。
5. **设定表齐全**：跨 ≥2 镜的角色要有正脸 + 全身锚点；道具三视图；场景锚点（`assets` 会给 `coverage:` 警告）。
6. **占位图不是成品**：示例目录里的 PNG 是程序生成的占位卡（图上印着 PLACEHOLDER），进生成前必须换成真实素材。
