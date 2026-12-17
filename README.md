# agent-skills

通用、跨平台（Windows / macOS / Linux）的 AI Agent Skills 合集，适用于 **T3 Code / Kettu / Codex / Claude Code / Antigravity / Cursor** 等支持 Agent Skills 规范的客户端。

## 包含的 Skills

| Skill | 一句话说明 | 触发示例 |
| --- | --- | --- |
| [`solo-orchestrator`](./skills/solo-orchestrator/SKILL.md) | 为任意代码仓或非代码工作区（文档/知识库/写作/科研）初始化或原位升级专属 **「✦ 总控台」**：先自动扫描 OS、宿主能力与本机真实可用模型，再通过 1~2 轮问答生成 `.orch/{protocol,memory,todo}.md`（`map.md` / `backlog.md` 按需）与全局 `~/.orch/profile.md`；已有总控台先备份再改写，保留在途任务与项目增量。 | `$solo-orchestrator` / `给这个项目初始化一个总控台` / `升级总控台规范` |

---

## 快速安装

### 方式 1：一行命令安装（推荐，跨平台通用）

使用 [skills.sh](https://skills.sh) CLI 自动安装到你本机的客户端（支持 Windows / macOS / Linux）：

```bash
# 安装整个仓库里的 skills
npx skills add sparrowbits/agent-skills

# 或仅安装 solo-orchestrator
npx skills add sparrowbits/agent-skills --skill solo-orchestrator
```

### 方式 2：Magpie 技能库安装

在 Magpie 的 Skills Library 中直接输入仓库地址 `sparrowbits/agent-skills`，即可同步并分发到已启用的各客户端。

### 方式 3：手动克隆 / 复制

```bash
git clone https://github.com/sparrowbits/agent-skills.git
```

将 `skills/solo-orchestrator` 整个目录复制到你客户端的全局 skills 目录（放完后新开会话或重启客户端生效）：

- **macOS / Linux**：`~/.codex/skills/`、`~/.claude/skills/`、`~/.gemini/config/skills/` 等
- **Windows**：`%USERPROFILE%\.codex\skills\`、`%USERPROFILE%\.claude\skills\` 等
- **仅单项目试用**：复制到目标项目根目录下的 `.agents/skills/solo-orchestrator`

---

## `solo-orchestrator` 使用方法

在你想配总控台的**项目或工作区根目录**打开一个新对话，发送：

```text
$solo-orchestrator
```

（或直接用自然语言说：`给这个项目初始化一个总控台`）

接下来向导会自动走完 4 步：

1. **只读扫描体检**：识别操作系统、宿主能力、工作区形态（单仓 / Monorepo / 多仓伞形 / 非代码目录）以及你当前设备上真实可用的模型与合法参数；
2. **1~2 轮问答定型**：
   - 确认工作区类型与 Git 忽略策略（团队 Git 仓默认写本地 `.git/info/exclude`，不污染 `.gitignore`；无 Git 目录直接跳过）；
   - 选择执行后端（有托管委派能力时默认推荐 **L2 多模型编排**，只有原生子代理时走 **L1**；持久化工作流只在探测齐备且用户选择后接入）；
   - 按 T0~T3 任务梯度确认模型与思考强度路由（只写入本机实测可用的参数与档位，日常不自动选最高档），以及审查模式与并发策略；
3. **按需组装落盘并自检**：全局个人底座（`~/.orch/profile.md` 或 `%USERPROFILE%\.orch\profile.md`）只写通用规则，当前工作区的 `.orch/` 只写项目增量（`protocol` / `memory` / `todo` 热启动加载，`map.md` 与 `backlog.md` 按需读取）；落盘后核对占位符、预算、指针与能力声明；
4. **总控台上岗**：
   - 在 T3 Code 中自动拉起并置顶 **`✦ 总控台`** 线程；
   - 在其他客户端中输出一段可直接复制的总控台上岗启动语。

日常使用时，直接把新需求、Bug 或资料整理任务发给 **`✦ 总控台`** 即可；会话过长时先把在途状态落盘，再按宿主方式刷新上下文，发一句 `继续总控` 接班。

---

## License

[MIT](./LICENSE)
