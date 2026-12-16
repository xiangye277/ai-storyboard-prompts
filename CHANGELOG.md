# Changelog

## v1.3.0 — 2026-12-17

学自 5 张外部 AI 画布截图（`docs/canvas-teardown.md`）：参考区打组 / 扇出连线 / 资产设定表 / 错误卡重试 / 工具栏动作。

### 资产层 v1.3（设定表）
- 清单新增可选字段：`label`（画布/资产库短标签，如 `白衣剑客·白袍`）、`variant`（变体键 `outfit:*` / `lighting:*` / `age:*`）、`sheet_views`（一张图同框多视角，如 `["front","side","back"]`）；`view` 收敛为允许表并校验 `sheet_views` 取值
- 素材上传清单新增「标签·造型」列；素材 prompt 元信息显示 `variant` 与 `sheet: front+side+back`
- **覆盖检查**（警告不阻断）：跨 ≥2 镜的角色无 `face`/`portrait` → 近景会飘；无全身锚点 → 另一条警告；跨 ≥2 镜的场景无 `scene_wide`/`scene` → 警告
- 注册表 `characters[]/props[]/locations[]` 的 `asset` 字段现在会校验是否存在于清单（未知 id 报错）
- 示例新增 `A-CH2-FACE`（黑衣刺客 · 斗笠下正脸，tier 2，parent `A-CH2-FRONT`，占位 PNG `CH2-face.png`）；S04 `refs` 与提示词补 `@A-CH2-FACE` → 渲染为 `@图片6`；全部示例素材补 `label` / `variant`

### 新命令 `canvas-plan`
- 输出 `storyboard-canvas-plan/1.0`：`zones`（参考素材区 / 清单与分镜表 / 生成列）、`groups`、`referenceCards`（`@图片N`、`label`、`variant`、`views`、`wiredTo`、坐标）、`nodes`（可 `create_node`）、`edges`（每个 `(assetId, shotId)` 一条，带 `via: @图片N`）、`actions`（打组 / 保存到资产 / 创建副本 / 创建为Skill / 重试）、`retry`（外部画布日文错误原文 + 处理规则）、`checklist`
- 修掉 `libtv-nodes --doc` 分镜表与 `S01` 在 `(0,0)` 重叠：分镜表移到 `(420,-560)`；`canvas-plan` 里板统一到 `y=-1120`

### 文档 / prompt
- 新增 `docs/canvas-teardown.md`：5 张外部画布截图拆解（三区结构、扇出连线、卡片解剖、可读错误原文与 `重试`、`保存到资产 / 创建副本 / 打组 / 栈叠 / 添加到Chat / 创建为Skill`、资产设定表 19 张图卡的构成、明确不臆造清单）
- `prompts/03-canvas-master.md`：新增「画布分区与连线」「资产设定表」「卡片解剖与命名」「画布动作」「批量变体纪律」；Step 0/2 接入 `canvas-plan`
- `prompts/12-asset-layer.md`：新增 §3.5 设定表（角色正脸 + 多套造型三视图、道具三视图、场景光照变体、年龄变体）+ 覆盖检查说明
- `prompts/06-continuity-check.md`：资产层检查第 5 条「设定表齐全」
- schema / 模板 / 示例版本升到 v1.3；CI 增加 `assets` + `libtv-nodes` + `canvas-plan` smoke；测试 35 → 42

## v1.2.0 — 2026-12-17

自用资产层 + 三段大师 prompt。

### 自用资产层（本地资产 / 图片 / 人物）
- 新增清单格式 `schema: "storyboard-assets/1.0"`：`id` / `type` / `name` / `file` / `sha256` / `status` / `tier`（1 锚点–4 额外）/ `parent`（派生视图只参考锚点）/ `view` / `owner` / `lock_phrase` / `prompt` / `updated_at`
- 分镜 v1.2：顶层 `assets_manifest`；`characters[]`/`props[]`/`locations[]` 可挂 `asset`；镜头 `refs[]`（顺序 = 上传顺序）
- 提示词写 `@A-CH1-FRONT`；按首次引用顺序渲染成 `@图片N`（`render` / `libtv-nodes` / `prompt` 全部替换）
- 新增 CLI `assets`：输出 `@图片N` 映射表、文件存在性、sha256 新鲜度、被哪些镜头引用；`--pin` 重钉哈希与 `updated_at`
- `validate` 默认带资产层校验（`--no-assets` 可关）：文件缺失、sha256 漂移（`STALE`）、未知 `refs`、未登记的 `@token`、`owner.lock_phrase` 不一致
- `gates` 新增 **G9 自用资产层**（声明 `assets_manifest` 时生效，8 → 9 道门）
- `render` 新增「素材上传清单」表 + 素材 prompt 列表 + 每镜「素材」行；`libtv-nodes` 新增置顶的素材清单节点 `(0,-560)`；CSV 新增 `refs` 列
- 示例新增 `assets/zhulin-yeyu/`（`assets.json` + 5 张程序生成的占位卡 PNG）并接入 `examples/zhulin-yeyu.json`

### 提示词：三段大师 + 重排编号
- **新增** `prompts/01-screenwriter-master.md`：电影/电视剧编剧大师（premise 四问、GOTR、价值翻转、late in/early out、潜台词、信息控制、节奏曲线、`screenplay-brief` 输出）
- **新增** `prompts/02-storyboard-master.md`：分镜大师（覆盖、轴线、30° 规则、景别呼吸、运镜动机、构图、光向、调度、首尾状态、连戏锁、`@` 资产引用、字段表、自检）
- **新增** `prompts/03-canvas-master.md`：AI 画布使用大师（LibTV 六步法、幂等节点、素材编号、模型选择、失败处理、成本纪律）
- **新增** `prompts/12-asset-layer.md`：自用资产层说明书
- 重写 `04-shot-to-image-prompt.md`（九槽 + 六种镜头配方 + 光的三条稳法 + 质感词表）、`05-shot-to-video-prompt.md`（七槽 + 动作写法 + 打戏 + 标秒分段）、`06-continuity-check.md`
- 旧 `01-idea-to-storyboard.md` 并入 `02-storyboard-master.md`；`05–09` 顺延为 `07–11`，并同步 `11-quality-gates.md`（9 门）、`09-failure-modes.md`（资产类症状）、`10-model-adapters.md`（`@A-` → `@图片N` 方言）
- `schema` 升 v1.2；`templates/storyboard.template.json` 升 v1.2（`assets_manifest`、`asset`、`refs`）

### Docs
- README 重写：三段大师 prompt、自用资产层、9 道门、新目录表
- `docs/how-to-write-prompts.md` / `docs/upstream-research.md` 链接与门数更新

## v1.1.0 — 2026-12-17

上游源码研究后的结构性升级（读的是 `drama-skills`、`DirectorSKILL`、`shuohao-skills`、`story-shot-agent` 等，见 `docs/upstream-research.md`）。

### Schema
- 新增 `version`、`target_model`、`prompt_language`；`style.lighting / camera / negative`
- 新增顶层注册表 `characters[]`、`props[]`、`locations[]`、`continuity_locks[]`、`beats[]`
- 镜头新增 `beat`、`purpose`、`camera_angle`、`lens`、`composition`、`lighting`、`start_state`、`end_state`、`blocking`、`props`、`dialogue_speaker`、`continuity_locks`、`frame_prompt`、`transition`（全部可选，向后兼容）

### CLI
- `validate`：交叉引用与类型校验（未知 lock/beat 引用、可选字段类型错误会报错）
- 新增 `gates`：8 道 editorial 质量门（镜号连续 / 总时长对拍 / 节拍覆盖 / 连戏锁逐字 / 景别节奏 / 台词预算 / 空泛词 / 起止状态）
- 新增 `libtv-nodes`：每镜一个 `create_node` 参数块（3 列网格，内容哈希 idempotencyKey）
- `render`：输出角色 / 连戏锁 / 拍表 / 新字段 / 分镜图 prompt

### Docs & prompts
- 新增 `prompts/05-continuity-locks.md`、`06-slot-order.md`、`07-failure-modes.md`、`08-model-adapters.md`、`09-quality-gates.md`
- 新增 `docs/upstream-research.md`（10 个上游仓库、commit 钉死、学什么/不抄什么）
- 新增 `upstream/upstream.json` + `scripts/check_upstream.py`（检查上游更新）
- 新增 `.github/workflows/ci.yml`（Linux/Windows × Python 3.9/3.12 测试；每周一上游检查）

### Example & tests
- `examples/zhulin-yeyu.json` 升级到 v1.1（5 镜 25 秒，3 条连戏锁、5 拍、每镜分镜图 prompt + 调度 + 起止状态）
- 测试 8 → 20 个（新增 gates / 交叉引用 / libtv-nodes / render 新段落）

## v1.0.0 — 2026-12-17

- 初始公开版本：`schema/storyboard.schema.json`、`prompts/01–04`、`examples/zhulin-yeyu.json`、`templates/storyboard.template.json`、`scripts/storyboard.py`（validate / render / export-csv / libtv-args / prompt / new）、8 个 unittest、README + MIT LICENSE
