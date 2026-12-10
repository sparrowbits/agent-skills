---
name: hub-init
description: >-
  ONLY when the user explicitly asks to initialize, bootstrap, or upgrade a dedicated
  workspace control hub (总控台 / 任务总控) for a workspace (e.g., "$hub-init",
  "给这个项目初始化总控台", "配一个总控台", "初始化总控"). Cross-platform (Windows/macOS/Linux),
  supports single-repo, monorepo, multi-repo umbrella, and non-code workspaces, adapts to host
  capabilities (defaulting to L2 delegate_task in T3 Code while openly detecting and offering
  optional T3 Durable Workflows), scans available models to configure role-based routing via
  interactive Q&A, generates isolated .hub/{protocol,memory,todo,map}.md wired to the user's
  global ~/.hub/profile.md, and optionally launches + pins the "✦ 总控台" thread.
  NEVER load during normal coding, writing, bugfixing, or routine dispatch turns.
---

# hub-init — 通用自适应总控台初始化向导

本 Skill 用于在**任意操作系统（Windows / macOS / Linux）**、**任意宿主环境（T3 Code / Codex / Claude Code / Antigravity 等）**及**任意工作区形态（单一工程、Monorepo、多仓伞形、或非代码工作区）**中，通过**「实测扫描 → 问答定型 → 按需组装」**生成物理隔离的双层总控台体系（本机全局底座 `~/.hub/profile.md` + 工作区 `.hub/`），并在宿主支持时拉起置顶线程 **`✦ 总控台`**。

> **核心原则**：
> 1. **零硬编码**：不假设 macOS、不假设已开启 T3 Workflow 实验特性、不假设存在 Git、不硬编码任何私有模型名或思考档位。
> 2. **渐进按需加载**：按 Step 1 探测结果只读取命中的 `references/` 段落，不把无关复杂度塞进目标工作区。
> 3. **隔离边界**：不在项目 `.agents/skills/` 安装运行态总控 Skill，不在 `AGENTS.md` 添加总控入口。`.hub/` 仅由明确指定的总控台按需加载（隐藏目录与提示约定减少误加载，但不是权限隔离）。

---

## Step 1：只读环境与工作区体检（Read-Only Audit）

先通过只读方式快速摸清**宿主能力**与**工作区现状**（只看骨架，不通读源码或大文档正文）：

1. **操作系统与宿主识别**（参考 [references/backends.md](./references/backends.md)）：
   - 确认 OS（Windows / macOS / Linux）及对应的本机全局底座路径（macOS/Linux 为 `~/.hub/profile.md`，Windows 为 `%USERPROFILE%\.hub\profile.md`），检查是否已有 `profile.md`（若检测到历史旧目录 `~/.coordinator/profile.md` 也如实记录，供问答确认是否沿用或迁移）；
   - 识别当前宿主类型（T3 Code / 其他支持子代理的宿主 / 纯单会话宿主）；
   - **分层探测执行后端**（只标记实测结果，并区分启用状态与成熟度）：
     - **L1（原生子代理 / 轻量直派）**：全平台兜底可用；
     - **L2（T3 `delegate_task` 多模型编排）**：确认 `orchestrator_capabilities` / `delegate_task` 可用（不依赖 Workflow，**T3 Code 跨平台默认推荐**）；
     - **L3（T3 Durable Workflow 引擎）**（仅 T3 宿主探测）：
       1. **启用状态探测**：只读运行 `t3 workflow list`（或等效检查），并查看 `~/.t3/workflows/`（Windows 为 `%USERPROFILE%\.t3\workflows\`）及本机派发脚本（macOS/Linux 兼容 `~/.hub/bin/` 与历史 `~/.coordinator/bin/`，Windows 对应 `%USERPROFILE%\.hub\bin\` 等），归类为 `已关闭` / `已开启但无本地派发引擎` / `已开启且引擎就绪`（若有在途 run，只读列出并严禁原地修改其版本 Schema）；
       2. **实验/成熟度探测**：优先只读检查宿主随版本内置的 `t3-workflows` Skill 是否标明 `Labs` / `experimental` / `off by default`，并结合 `t3 workflow list` 的提示文案判断当前处于 `Labs 实验阶段`、`已转正（GA）` 还是 `未能证实（保守按演进中提示）`。**严禁私自修改 T3 `settings.json` 代开开关。**
2. **动态模型能力扫描**（参考 [references/model-routing.md](./references/model-routing.md)）：
   - 在 T3 Code 中调用一次 `orchestrator_capabilities`，获取本机真实可用的 provider、实例数、模型列表及每个模型合法参数枚举（如 `thought_level` / `thought` / `reasoningEffort`）；
   - 非 T3 环境则检查可用模型配置或记录当前会话模型作为基线，不瞎猜不可见配置；
   - 若已有全局 `profile.md`，将其模型配置与本次扫描结果做交叉核对，标出失效项。
3. **工作区原型与结构体检**（参考 [references/archetypes.md](./references/archetypes.md)）：
   - 判断原型：**单一代码工程（单仓 / Monorepo）**、**多仓 / 伞形工作区**、还是**非代码工作区**（文档/知识库/研究/写作/运营）；
   - 检查是否已有 `.hub/`（或历史旧版 `.coordinator/`），识别为「全新初始化」「升级更新」还是「旧目录迁移」；
   - **有 Git 时**：用 `git rev-parse` 核实仓库类型（普通仓 / worktree / bare / 多独立子仓）及是否存在首次提交（无 HEAD 时不得假定可开 worktree 或用 `git diff HEAD` 审查）；**无 Git 时视为正常，不报错**；
   - **代码工作区**：只提取真实存在的 `dev / typecheck / lint / test / build` 命令，检查 `AGENTS.md` 与契约源；
   - **非代码工作区**：扫 1~2 层目录分类法、体例/模板文件与备份方式，跳过代码脚本、契约与 App Logo 扫描；
   - **通用大文档扫描**：找出 > 40 KB 的大型设计稿/资料/手册，准备建立章节行号索引。
4. **T3 项目配置体检（仅 T3 宿主执行）**：
   - 检查 `t3.json` 并读取当前项目配置；仅当为有自有品牌的代码/产品工程时，才扫描真实 App Logo（并用 `read_file` 肉眼确认排除框架默认占位图）。

---

## Step 2：扫描汇报 + 问答式定制（1~2 轮交互向导）

先用精简表格向用户汇报 Step 1 的**实测扫描结果**（OS/宿主、识别的工作区原型与 Git 状态、可用后端 L1/L2/L3 与 Workflow 成熟度、扫描到的真实模型及基于本机能力的 **4 角色槽位默认推荐映射**），随后按需发起 **1~2 轮简洁问答**（优先使用宿主的交互提问工具如 `ask_question`，无该工具时用简洁编号选项）。

> **不重复啰嗦**：用户本次指令中已明确的选项、或本机已有全局 `profile.md` 且校验通过的项直接列作默认推荐，只问尚未确定的关键决策。

问答覆盖以下 4 个核心维度（按实际情况合并，跳过不适用项）：
1. **工作区原型与版本策略**：
   - 确认识别的原型（单仓 / 多仓伞形 / 非代码）；
   - 有 Git 时选 `.hub/` 策略：写入本地 `.git/info/exclude`（团队仓默认推荐，不碰 `.gitignore`）或纳入版本控制；无 Git 时跳过。
2. **执行后端层级**：
   - **T3 Code 宿主**：默认把 **L2（`delegate_task` 多模型编排）** 设为推荐项（稳定、跨平台、不随 Workflow 改版波动），同时以**开放式选项**询问用户是否希望启用 **L3（T3 Durable Workflow）**，并如实展示 Step 1 扫到的「当前启用状态 + 成熟度阶段（如是否仍处于 Labs 实验功能）」与 L1 轻量选项；
   - **严禁伪装就绪**：若用户对尚未开启或缺少本地引擎的 L3 表达启用意愿，先引导用户自行在设置中打开开关并决定是现配工作流还是先落地 L2 留升级口，绝不生成宣称已就绪的假 L3 协议；
   - **非 T3 宿主**：直接默认 L1，不提 T3 Workflow。
3. **模型编排与角色映射**（按 [references/model-routing.md](./references/model-routing.md)）：
   - 是否采纳基于本机扫描结果的 4 角色槽位建议（`Hub` 总控台 / `Fast Worker` / `Deep Worker` / `Reviewer`），或沿用已有全局底座，或由用户指定自定义映射 / 单模型折叠 / 领域覆盖（如 UI 与后端分工、写作与审稿分工）。
4. **审查严格度、并发与可选顺手项**：
   - 审查严格度：标准分层（S 低风险直通，M/L 与高风险强制独立复核）/ 轻量模式（仅高风险复核）/ 严格模式（全量复核）；
   - 并发策略：按工作树与变更域资源锁排队（默认推荐：跨子仓或无共享构建树时，不同子仓/互不重叠目录且 `targets` 与共享契约/文档无交集允许直接并行，路径有交集串行；同一代码仓/同一子仓内不同模块默认按该仓/子仓锁串行，或在标准已提交 Git 仓且宿主支持隔离工作区时（如 T3 下的 `isolation: "worktree"`）并行开发并回补验收，仅当各模块/子包的门禁命令（独立 `cwd`）与变更审查（如按 `targets` 路径或内容基线差集审查）完全隔离且 `targets` 无交集时才允许同一工作树直接并行）/ 全工作区保守串行；
   - 派前需求对齐门禁（默认生效，可按需调整；判定优先级 `手动覆盖 > 自动豁免 > 自动触发`）：复杂（初估 `M/L` 级）、模糊/多义或高风险需求派发前先用自己的话复述目标与问题待确认，明确 `S` 级及已拍板任务的后续执行、独立复核与返工轮次（未引入新范围/新歧义）自动豁免直通，支持「先对齐 / 先复述」「直接派」手动覆盖（「直接派」仅跳过派前复述确认，不免除安全红线及 `L` 级补位约束），且 `L` 级任务包附带源码/原文层目标假设复核约束（完整条款写入全局 `profile.md` §1 第 4 条，项目协议简明呼应；若旧版全局底座暂未升级则按 Step 3 内联精简条款避免断链；无需调整门槛时直接沿用默认，不额外增加问答轮次）；
   - 仅当体检发现缺口且适用时询问：是否顺手补齐 `AGENTS.md`（代码仓）、`t3.json` / 项目图标（T3 宿主）；以及是否补充项目/工作区专属业务或体例红线。

---

## Step 3：按确认方案生成与落盘

参考 [references/templates.md](./references/templates.md) 及命中的 `references/*.md` 组装生成。**升级/迁移模式**必须先备份将改文件，合并保留已有业务红线、决策与任务流水，绝不清空历史 `memory.md` / `todo.md`，也不擅自改变既有 Git 策略。

1. **初始化或按需更新本机全局底座**（`<全局路径>/profile.md`，默认 `~/.hub/profile.md` 或 `%USERPROFILE%\.hub\profile.md`）：
   - 缺失时按模板 §1 写入本机实测 OS、后端层级、经核验的模型角色表与通用习惯；已存在时仅在用户授权更新或修复失效模型参数时增量更新；
   - **旧版全局底座升级防断链**：若检测到已有全局 `profile.md` 缺少新增基线条款（如 `§1 第 4 条` 派前需求对齐门禁），须在 Step 2 提示用户是否增量补齐；若用户暂不更新全局底座，则在项目 `.hub/protocol.md` 中直接内联精简条款（含判定优先级与 `L` 级补位约束），严禁留下指向不存在条款编号的悬空引用。
2. **生成 `.hub/protocol.md`（上限 16 KB）**：
   - 开头声明依赖本机全局底座路径，不重复抄写大段通用规则；
   - 代码工作区选用模板 §2A，非代码工作区选用模板 §2B；**只写入用户选定的那一层执行后端（L1 / L2 / L3）**，删除其余分支与所有 `<...>` 占位符；
   - 确认所有写入的模型名与参数枚举均经过 Step 1 能力核验。
3. **按需生成 `.hub/map.md`（上限 15 KB）**：
   - 当工作区模块/目录较复杂、缺少现成地图、或存在 > 40 KB 大型文档时生成；小型单仓结构极简时可合并在 `protocol.md`，不必硬凑空文件。
4. **生成 `.hub/memory.md`（上限 8 KB）与 `.hub/todo.md`（上限 20 KB）**：
   - `memory.md` 只写本工作区特有口径、技术栈/目录结构与专属红线；
   - `todo.md` 初始化 `Doing / Ready / Blocked / Inbox / Done` 看板。
5. **配置本地 Git 忽略（仅当有 Git 且用户选择本地忽略）**：
   - 跨平台定位 `git rev-parse --git-common-dir` 下的 `info/exclude`，幂等追加 `.hub/`；**绝不修改 `.gitignore`**，亦不擅自 untrack 已被跟踪的文件。
6. **按勾选补齐可选配置**：
   - 若补齐 `AGENTS.md`：**严禁出现 `.hub`、`总控台` 或总控字样**；
   - 若在 T3 宿主补齐 `t3.json` / 项目图标：遵守 [references/backends.md](./references/backends.md) §3 的 Schema 与清理安全守则。

---

## Step 4：自检、启动上岗与诚实交付

1. **静态自检**：
   - 确认 `.hub/` 各文件未超体积上限、无残留 `<...>` 占位符、无未核验的模型或参数枚举；
   - 确认协议没有宣称未启用的后端能力（如未装 L3 却写了 `dispatch.mjs` 闭环）；
   - 有 Git 且选本地忽略时，核对 `git status` 符合预期；补齐了 `AGENTS.md` 时核对无 `.hub` 泄露。
2. **拉起或交付总控台入口**：
   - **T3 Code 宿主**：先查 `t3_thread_list`——已有唯一活跃总控台线程则复用核对，不重复创建；需新建时调用 `t3_thread_launch`（`title: "✦ 总控台"`、`workspaceStrategy: { type: "root" }`、显式传入用户确认的 `Hub` 模型配置），随后 `t3_thread_organize(action: "pin")` 置顶，并等待验证首轮只读上岗成功。
   - **非 T3 宿主**：输出一段可直接复制的**总控台上岗启动语**（指明按序只读加载全局 `profile.md` + `.hub/{protocol,memory,todo,map}.md`、不改文件、简报铁律与看板现状）。
3. **清晰交付**：
   - 列出改动文件绝对路径、总控台线程原样链接（T3）或启动语（非 T3）；
   - 明确写清本次选定的**工作区原型、执行后端层级（L1/L2/L3）、并发与锁范围策略、派前需求对齐与审查策略、模型角色映射、以及未自动实跑的边界说明**。
