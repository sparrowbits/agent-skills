# Execution Backends & Host Adapters — 执行后端分层与宿主适配

不要假定所有设备都安装了 T3 Code，也不要假定 T3 Code 已开启或已稳定发布 Durable Workflows。Step 1 必须先只读探测宿主实际具备的能力以及 Workflow 的**启用状态 + 成熟度阶段**；在 Step 2 中，T3 宿主**默认推荐 L2**，同时以开放式方式让用户知情决定是否启用 L3，并在协议中诚实标注所选层级的保障边界。

---

## 1. 宿主环境与 Workflow 状态探测（Host & Maturity Detection）

### 1.1 宿主识别
按可用工具判断当前宿主：
- **T3 Code 宿主**：存在 `orchestrator_capabilities` / `delegate_task` 或 `t3_thread_*` / `t3_project_*` 工具（含延迟加载，可先通过 `tool_search` 确认，或检查 `T3_ACP_MCP_NODE` / `T3_ACP_MCP_CALL`）。
- **其他具备子代理能力的宿主**：如 Claude Code（`Agent`）、Codex（`spawn_agent`）、Antigravity 原生（`invoke_subagent`）。
- **纯单会话宿主**：无子代理或委派工具，总控以单会话分区协作（规划/看板与执行分步确认，必要时提示用户另开窗口独立复核）。

### 1.2 T3 Workflow 启用状态与实验成熟度探测（仅 T3 宿主只读执行）
不要写死“Workflow 永远是实验功能”，而是在每次初始化时通过多路只读信号实时判断，并在 Step 2 汇报中标注结论来源：

1. **成熟度判断（Labs 实验阶段 vs 已转正 GA）**：
   - **首选信号（随 T3 版本同步更新）**：检查当前会话是否提供 T3 内置的 `t3-workflows` Skill；只读查看其 `Quick start` 段落——若写明 `Labs feature` / `off by default` / `experimental`，标注为 **「Labs 实验阶段（默认关闭）」**；若已移除 Labs / 实验性说明且明确为常规功能，标注为 **「已转正（常规功能）」**；
   - **辅助信号（CLI 文案）**：若 `t3 workflow list` 返回关闭提示并指向 `Settings → Labs → Workflows`，同样印证为 Labs 阶段；
   - **保守兜底**：若上述信号均不可得（如未安装内置 Skill 或 CLI 不可用），标注为 **「成熟度未证实（按演进中特性提示）」**，绝不臆断为已完全稳定。
2. **本机启用与就绪状态判断（三态）**：
   - 只读执行 `t3 workflow list`（确认服务端是否开启）并检查 `~/.t3/workflows/`（Windows：`%USERPROFILE%\.t3\workflows\`）及本机派发脚本，归纳为：
     - **状态 A（已开启且引擎就绪）**：`t3 workflow list` 正常返回，且本机存在可用工作流定义与派发脚本；
     - **状态 B（已开启但无本地派发引擎）**：`t3 workflow list` 正常返回，但本机尚无对应的工作流定义或派发脚本；
     - **状态 C（当前已关闭 / CLI 不可用）**：服务端未开启 Workflows 或 `t3` CLI 不可用。
3. **只读红线**：探测全程只读，**严禁私自修改 `~/.t3/userdata/settings.json` 代用户开启 Workflows**。

---

## 2. 执行后端三层模型（L1 / L2 / L3）

### L1 · 原生子代理 / 轻量直派（零外部依赖，全平台通用）

**适用前提**：任意 OS（Windows / macOS / Linux）、任意宿主，无需 T3 Workflow，无需本地派发脚本。最适合非 T3 环境、Windows 轻量设备、单一工程与非代码工作区。

**工作方式**：
- 总控分拣并登记 `.hub/todo.md` 后，直接调用宿主原生子代理（如 `invoke_subagent`、`Agent`、`spawn_agent`）或单次轻量任务工具执行；
- 若配置了独立复核（M/L 或高风险任务），总控在执行完成后，再新开一个干净的只读子代理（或异构复核会话）对照目标文件/变更清单做独立审查/审稿；
- 若宿主完全无子代理能力，则采用「单会话两阶段」：总控先输出分拣方案与检查项，经用户确认后再执行，并在完成后做清单自检。

**保障边界（诚实声明）**：
- 依赖上下文会话存活，不具备跨进程崩溃恢复；
- 门禁/核验由执行或复核子代理实跑命令/逐条核查，不依赖外部守护进程。

---

### L2 · T3 `delegate_task` 多模型编排（无需开启 T3 Workflow 实验特性）

**适用前提**：运行在 T3 Code 中，能调用 `orchestrator_capabilities` 与 `delegate_task`（无需开启 Durable Workflows，也无需安装本地 `dispatch.mjs`）。**这是 T3 Code 跨平台（含 Windows）的默认推荐基线。**

**工作方式**：
1. **首次派单前能力核对**：调用 `orchestrator_capabilities` 确认可用 provider、实例与模型参数，按用户配置的 4 角色槽位路由（支持跨模型/跨实例错开）。
2. **异步派发执行**：总控用 `delegate_task(mode: "async", ...)` 派发 3 要素瘦任务包，记录返回的线程链接胶囊（原样保留给用户）与任务编号到 `.hub/todo.md` 的 `Doing`，立即返回不轮询。
3. **回调驱动独立复核**：
   - 收到执行完成通知后，若属 `S` 级低风险且门禁/核验通过，直接整理摘要结单；
   - 若属 `M/L` 级或高风险（按用户选定的审查策略），总控发起一次**新的只读 `delegate_task`**（优先使用 `Reviewer` 槽位模型或不同账号实例）核验变更与实跑结果；发现 P0/P1 时再发起返工委派（默认最多 1~2 轮），通过后统一汇总并可选 `settle` 归档子线程。
4. **并行与隔离**：默认同仓/同目标文件串行；需要并行开发独立代码任务时，可使用 `delegate_task` 的 `isolation: "worktree"`（前提是标准 Git 仓且有首次提交，并明确代码交接与合并归属）。
5. **拍板与阻塞**：遇到产品/方向分歧时，向用户呈现选项，用户拍板后直接用新的 `delegate_task` 或按约定续跑，并在完成后重新走核验流程。

**保障边界（诚实声明）**：
- 完全跨平台，不依赖本地 Node 派发器或实验性 Workflow API；
- 编排状态保存在 `.hub/todo.md` 与总控会话中；总控关闭或重启后由总控人工/半自动读取看板和子线程状态继续推进。

---

### L3 · T3 Durable Workflow 引擎（可选高阶增强，支持开放式启用询问）

**默认策略**：在 T3 Code 宿主中，即使本机 L3 已就绪，仍把 **L2 设为默认推荐**（维护成本最低、跨平台且不随 Workflow API 改版波动）；同时在 Step 2 中**以开放式选项向用户展示 L3**，并附上 §1.2 扫到的「启用状态 + 成熟度阶段」，让用户自行拍板：

- **状态 A（已开启且引擎就绪）**：展示为可选高阶项——“启用 L3（当前引擎已就绪；实测成熟度：`<Labs 实验阶段 / 已转正 / 未证实>`，适合高频长流水线与跨重启持久化）”；
- **状态 B（已开启但无本地派发引擎）**：默认推荐 L2，同时询问用户“是否要为本项目建置 L3（Workflow 已开启，实测成熟度：`<...>`，尚需按当前 `t3-workflows` 规范编写薄编排定义，或先落地 L2 后续升级）”；若用户选择现配，遵循**“业务规则放独立脚本、Workflow `.ts` 只做薄状态机壳”**原则以降低未来改版成本；
- **状态 C（当前关闭）**：默认推荐 L2，同时开放询问“是否希望启用 T3 Durable Workflow（当前关闭；实测成熟度：`<...>`）”——若用户明确想用，告知其手动前往提示路径（如 `Settings → Labs → Workflows`）开启后即可继续接入 L3；若暂不开启，则直接落地 L2 并在交付说明中留好升级路径。

> **严禁假装就绪**：在用户未实际开启 Workflow 或缺少可用引擎脚本前，**绝不能**在 `.hub/protocol.md` 中生成宣称已接入持久化 Workflow 闭环的假协议。

**若实测 L3 就绪且用户选择启用（以 v5 引擎为例的关键不变量）**：
1. **在途兼容**：修改或升级 Workflow 前先读 `t3-workflows` 技能并只读列出在途 run；保留在途旧版本与依赖，**严禁原地修改已有版本的步骤或 Schema**。
2. **强制入参**：通过本地启动器（如 `node <dispatch脚本> start -`）经 stdin 传入 JSON，明确 `targets`（允许改动路径）、`gates`（真实门禁命令 `cwd/command/args`）、`risk`（高风险至少 M）、显式 `implModel` 与 `reviewModel`。
3. **跨暂停项目租约与内容基线**：v5 默认在项目根串行持有跨暂停租约（等待租约时不占 Workflow pool，仅终态 `onEnd` 释放）；任务前保存原文内容与哈希基线，审查按本单原文差集核验并校验审查前后无文件改动；拒绝使用另建干净 worktree 进行审查的不可靠路径。
4. **原生拍板与通知恢复**：`needs_decision` 在原生 `ask` 中持久等待续跑（不 `return` 后裸发消息脱链）；通知失败使 notify 步骤进入 paused 可单独重试而不重跑开发与审查；接班或异常时通过只读 `reconcile` 按最新有效 attempt 对账，按 Event 去重，不承诺通知绝不失败。
5. **P2 透传与结单**：成功回执保留 `reviewFindings` 中的 P2 项回收进 `Ready/Inbox`，结单时按需 `settle` 回调列出的全部开发与审查线程。

---

## 3. 宿主专属增强项（按宿主按需启用）

### T3 Code 宿主增强（仅在 T3 环境下启用，非 T3 自动跳过）
1. **项目配置与图标（仅代码工程或有品牌标识时询问）**：
   - 可选生成符合 `https://t3.codes/schema/t3.json` 的 `t3.json`（根级与 `scripts[]` 均无 `id` / `autoPull` 字段），并调 `t3_project_update` 同步；
   - **安全清理守则**：若配置 settle/worktree 清理脚本，必须保护主工作区与待发布构建产物，不得无条件 `rm -rf` 主工作区产物；
   - **项目图标优先级**：若为代码/产品项目，先扫描真实 App Logo 并用 `read_file` **肉眼核验**排除框架默认占位图（如 Vite/Vue/uni-app 默认图标）；无自有 Logo 时可选配 Lucide 彩色图标。非代码工作区无需扫描 App Logo，可直接按主题选 Lucide 图标或跳过。
2. **拉起并置顶唯一总控台线程（`✦ 总控台`）**：
   - 先用 `t3_thread_list` 检查是否已有唯一活跃总控台线程（含历史命名的总控线程）：已有则复用核对，不重复创建；多条候选时先向用户确认唯一归属；
   - 新建时调用 `t3_thread_launch`（`title: "✦ 总控台"`、`workspaceStrategy: { type: "root" }`、显式传入用户确认的 `Hub` 槽位模型配置），随后 `t3_thread_organize(action: "pin")` 置顶，并确认首轮只读上岗成功。
3. **同会话原地换血**：总控累计约 15~20 轮后，可查询自身置顶 `threadId` 并通过 `t3_thread_send(mode: "queue", freshContext: true)` 原地清上下文并重读底座与 `.hub/`；用户手动 `/clear` 后回复「继续总控」也可原地接班。

### 非 T3 宿主（Codex / Claude Code / Antigravity / 通用终端）
- 跳过 `t3.json`、`t3_project_*` 与 `t3_thread_launch`；
- 交付时直接给出一段**可复制的总控台上岗启动语**，提示用户在新建的专属总控会话里粘贴它，即可按序只读加载全局底座与 `.hub/{protocol,memory,todo,map}.md` 上岗；上下文过长时执行 `/compact` 或 `/clear` 后再发「继续总控」即可无损接班。
