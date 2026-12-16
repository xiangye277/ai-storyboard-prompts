# Changelog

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
