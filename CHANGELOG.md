# Changelog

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
