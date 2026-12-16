# 质量门与镜头表节奏（可执行的 editorial gates）

> 来自 `zenstory-ai/drama-skills` 的 `shot-craft.md` 与 `shuohao-skills` 的 `novel-storyboard` 18 道质量门的精简版，本仓用 `storyboard.py gates` 实现其中可机械检查的 9 条（第 9 条查自用资产层，仅当分镜声明了 `assets_manifest` 时生效）。

## 为什么要有 gates

分镜 JSON 能 `validate` 通过，只能说明格式对；`gates` 检查的是**创作上的硬伤**：
节拍漏了、锁定词丢了、台词装不下、景别三连同框、资产过期。每条 gate 都是确定性的，能跑 CI。

```bash
python3 scripts/storyboard.py gates examples/zhulin-yeyu.json
python3 scripts/storyboard.py gates examples/zhulin-yeyu.json --json
python3 scripts/storyboard.py assets examples/zhulin-yeyu.json   # 资产层细查（@图片N 映射 / 文件 / sha256）
```

| # | 门 | 级别 | 规则 |
|---|---|---|---|
| G1 | 镜号连续 | fail | `id` 必须从 `S01` 起连续（S01..S0n），不跳号 |
| G2 | 总时长一致 | warn | Σ `duration_sec` 与 Σ `beats[].seconds` 相等（±0.01s） |
| G3 | 节拍覆盖 | fail | 有 `beats[]` 时：每个拍恰好被一个镜头认领、不重不漏、顺序不乱；`shot.beat` 必须存在 |
| G4 | 连戏锁逐字 | fail | 每个适用的 `LOCK` 的 `phrase` 原字出现在该镜 `image_prompt` 与 `video_prompt`；`scope=images` 还要在 `frame_prompt` |
| G5 | 景别节奏 | warn | 不允许连续 3 镜同一景别 |
| G6 | 台词预算 | fail | `len(dialogue) ≤ duration_sec * 5`（中文 4–5 字/秒） |
| G7 | 空泛词 | warn | prompt 里不出现 `masterpiece` / `8K` / `hyperrealistic` / `ultra detailed` |
| G8 | 起止状态 | warn | 每镜都有 `start_state` 和 `end_state` |
| G9 | 自用资产层 | fail | 声明 `assets_manifest` 时：清单可读、每项素材 id 唯一/类型合法、`ready` 素材文件存在且 sha256 与钉定值一致（否则 `STALE`）、镜头 `refs` 都指向已存在且非 `planned`/`rejected` 的素材、prompt 里的 `@id` 都已列进 `refs`、`owner` 的 `lock_phrase` 与注册表一致 |

## 背景规则（写在提示词里的创作规范）

### 节拍认领（beat claiming）

- `beats[]` 是剧本层面的节拍清单；每个镜头用 `beat` 认领它。
- 一个拍只拍一个镜头（可拍成多镜时拆拍）。镜头不能跨拍。
- 镜头表里写清每镜 **purpose**（这镜让观众新看懂什么 / 谁的处境变了），不要用「中景展示两人说话」敷衍。

### 景别呼吸

- 一场戏开场可比核心交锋区放宽半档；主力景别（多为中景或中近景）上下浮动，大远景 / 大特写留给重音，用完退回主力景别。
- 竖屏 9:16：上下窄长，少用大俯仰（会拉扁人物）；强弱靠站坐高低、前后距离、正侧角度。
- 横屏 16:9：可兼顾左右空间张力。
- 方向、机位高度、焦段分开写：`水平角度`（正面/四分之三侧/正侧/背面）、`机位高度`（平视/低仰/高俯）、`lens`（24mm 广角 / 35–50mm 标准 / 85–135mm 压缩）。

### 时长与对白

- 每镜只装得下 1–2 个连贯动作；4–5 秒镜头硬塞 3–4 个大动作必然抽帧。
- 有对白 / VO / OS 的镜头，按台词字数与停顿留秒数；长台词拆成两三镜接力。
- 全集总时长与目标差得多时，回剧本精简重复戏份，不要把每镜砍一秒。

### 首尾 / 续接

- 尾帧只在收尾构图非卡不可、且模型支持首尾帧时写（写进 `end_state` / `notes` / 独立 `frame_prompt`）。
- 跨镜硬接同一动作：优先用上一镜成片尾端续接。
- 一镜到底适合情绪连贯长戏；短于模型下限的快切可提议同场多镜合生（由目标模型格式支持）。

## 修改流程

1. 改 JSON（`validate` 保证格式）。
2. 跑 `gates`，逐条修到 `FAIL` 消失；`WARN` 看情况。
3. 用 `render` 出 Markdown 给人审，或用 `libtv-nodes` 把每镜推到画布。

## 和上游 gates 的对应

| 上游规则 | 本仓实现 |
|---|---|
| drama-skills `SHT-01` 场次覆盖 | G3 拍覆盖（用 `beats[]` 近似） |
| drama-skills `SHT-16` 全集总时长核对 | G2 |
| drama-skills `CON-07` 连戏锁锁定词 | G4 |
| shuohao `第 3 道` 每切 2–5s | G1/G6 与镜头时长（审核可人工确认 2–15s 内节奏） |
| shuohao `第 4 道` 台词装进分镜 | G6 |
| shuohao `第 14 道` 视频提示词不含角色名 | 未自动查（H3 / Seedance 规则，见 `10-model-adapters.md`） |
| 本仓自用资产层 | G9（文件 / sha256 过期 / refs / `@token`） |
