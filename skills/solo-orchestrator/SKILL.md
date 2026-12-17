---
name: solo-orchestrator
description: >-
  ONLY when the user explicitly asks to initialize, bootstrap, or upgrade a dedicated
  workspace orchestrator (总控台 / 任务总控) for a workspace, e.g. "$solo-orchestrator",
  "给这个项目初始化总控台", "升级总控台规范". Probes read-only (OS/shell, host, backend
  capabilities, measured models, workspace archetype, existing .orch/ or legacy .hub/), asks only for
  undecided choices, then generates or in-place upgrades a compact .orch/{protocol,memory,todo}.md
  (optional map/backlog) wired to the global ~/.orch/profile.md: T0-T3 task gradient,
  T3 Code and Kettu host adapters, model routing from measured capabilities, lock scope and
  review mode matched to the host. NEVER load during normal coding, writing, bugfixing,
  or routine dispatch turns.
disable-model-invocation: true
---

# solo-orchestrator — 总控台初始化 / 原位升级向导

为任意 OS 与工作区生成双层总控台。全局底座 `<用户目录>/.orch/profile.md` 保存通用规则，工作区 `.orch/` 保存项目增量。T3 Code 与 Kettu 共用业务决策、依赖和任务编号，按会话实际工具选择 [宿主适配](./references/hosts.md)。热启动只读底座、`protocol`、`memory`、`todo`（默认合计 ≤ 18 KiB）恢复上下文；首单派发与收口按指针冷读展开细则与宿主适配。

## 红线（任何状态都不破）

- **先探测后落盘**：本次新增或改写的后端、模型、参数名与枚举只写本次实测值；共用底座保留其他宿主的有效路由时注明适用宿主与既有来源。未启用或未实测的能力如实标注或省略；不代用户打开宿主实验开关。
- **Git**：禁止未经用户授权的 `add / commit / push / reset`。`.git/info/exclude` 仅在用户选择本地忽略时幂等追加；不改 `.gitignore`，不 untrack。
- **写盘范围**：仅 `.orch/`、全局底座、用户确认的忽略项与可选项（`AGENTS.md`、`t3.json`、项目图标）。其余先问。
- **升级不丢状态**：先做真实文件备份再原位改写；在途任务、看板、用户与项目增量逐项核对。`.orch/` 通常不被 Git 跟踪，不能当作用 Git 可恢复。
- **不夸大**：协议不宣称系统级只读隔离、绝不重复投递或未实测的恢复能力；生成物不含密钥与个人信息。

## 状态流

| 状态 | 做什么 | 读什么 | 出口 |
| --- | --- | --- | --- |
| **1 探测** | 只读识别 OS/Shell、宿主、后端能力、模型与参数、工作区原型；分别盘点项目目录与共用底座。只看骨架，不通读源码或长文 | [backends](./references/backends.md) §1~3 · [archetypes](./references/archetypes.md) §1~2 · [model-routing](./references/model-routing.md) §1 · [templates](./references/templates.md) §6 的判定与盘点 | 一张实测清单 |
| **2 定型** | 汇报推荐值，只问未定项；需改共用底座或旧目录名时单独征询，已有授权直接沿用 | archetypes §3~5 · backends §3 · model-routing §2~5 · templates §6 | 用户确认的方案 |
| **3 生成** | 无项目目录则新建；已有 `.orch/` 或旧目录（如 `.hub/`、`.coordinator/`）则升级（备份 → 原位改写 → 合并增量）。复用底座不等于升级项目 | templates §1~6 · 派发片段取 backends §4 · `AGENTS.md` 取 templates §6，`t3.json` 与图标取 backends §5 · 选了 L3 才读 [l3-invariants](./references/l3-invariants.md) | 文件落盘 |
| **4 核验** | 占位符、总预算、指针语义与链接、能力声明、`git status`、脱敏 | templates §7 | 全过才交付；失败先修，仍失败还原本次改动并报告 |
| **5 交付** | 拉起或复用总控台入口；汇报改动路径、所选原型/后端/并发/审查/模型路由、备份位置与未实测边界 | backends §5 | 用户可以发第一单 |

一个状态的出口条件满足后才进下一个；探测与定型全程只读。

## 定型只问未定项

决策包括原型与 Git 策略（archetypes §1、§5）、后端与审查模式（backends §3）、模型与强度（model-routing §2~5）、锁范围（archetypes §3）、共用底座及旧目录升级（templates §6）。多宿主按 [hosts](./references/hosts.md) 核对调度者、开发与审查槽、集成目标和授权边界。仅在明确要求时配置项目 Bot 或自动合入。

- 用户本次已经说明的直接定案；推荐的默认值只用来填用户没说的部分。
- 能用宿主的交互提问工具就合并成 1 轮，最多 2 轮。
- 用户指定的宿主、后端、模型或范围照办，不替换成推荐项；只要求做一部分（如只升底座、只升某个工作区）就只做那一部分。
- 升级时沿用未变化的既有选择，只就失效项、影响其他项目的底座变更与旧目录改名征询；用户拒绝改底座时采用项目内补齐分支。
