# agent-skills

通用、跨平台（Windows / macOS / Linux）的 AI Agent Skills 合集，适用于 **T3 Code / Codex / Claude Code / Antigravity / Cursor** 等支持 Agent Skills 规范的客户端。

## 包含的 Skills

| Skill | 一句话说明 | 触发示例 |
| --- | --- | --- |
| [`hub-init`](./skills/hub-init/SKILL.md) | 为任意代码仓或非代码工作区（文档/知识库/写作/科研）一键配置专属 **「✦ 总控台」**：先自动扫描 OS、宿主能力与本机真实可用模型，再通过 1~2 轮问答生成 `.hub/{protocol,memory,todo,map}.md` 与全局 `~/.hub/profile.md`。 | `$hub-init` / `给这个项目初始化一个总控台` |

---

## 快速安装

### 方式 1：一行命令安装（推荐，跨平台通用）

使用 [skills.sh](https://skills.sh) CLI 自动安装到你本机的客户端（支持 Windows / macOS / Linux）：

```bash
# 安装整个仓库里的 skills
npx skills add sparrowbits/agent-skills

# 或仅安装 hub-init
npx skills add sparrowbits/agent-skills --skill hub-init
```

### 方式 2：Magpie 技能库安装

在 Magpie 的 Skills Library 中直接输入仓库地址 `sparrowbits/agent-skills`，即可同步并分发到已启用的各客户端。

### 方式 3：手动克隆 / 复制

```bash
git clone https://github.com/sparrowbits/agent-skills.git
```

将 `skills/hub-init` 整个目录复制到你客户端的全局 skills 目录（放完后新开会话或重启客户端生效）：

- **macOS / Linux**：`~/.codex/skills/`、`~/.claude/skills/`、`~/.gemini/config/skills/` 等
- **Windows**：`%USERPROFILE%\.codex\skills\`、`%USERPROFILE%\.claude\skills\` 等
- **仅单项目试用**：复制到目标项目根目录下的 `.agents/skills/hub-init`

---

## `hub-init` 使用方法

在你想配总控台的**项目或工作区根目录**打开一个新对话，发送：

```text
$hub-init
```

（或直接用自然语言说：`给这个项目初始化一个总控台`）

接下来向导会自动走完 4 步：

1. **只读扫描体检**：识别操作系统、宿主能力、工作区形态（单仓 / Monorepo / 多仓伞形 / 非代码目录）以及你当前设备上真实可用的模型与合法参数；
2. **1~2 轮问答定型**：
   - 确认工作区类型与 Git 忽略策略（团队 Git 仓默认写本地 `.git/info/exclude`，不污染 `.gitignore`；无 Git 目录直接跳过）；
   - 选择执行后端（T3 Code 下默认推荐跨平台且稳定的 **L2 `delegate_task` 多模型编排**，同时自动探测并开放询问是否启用 T3 Durable Workflow；非 T3 宿主自动走 **L1 原生子代理**）；
   - 按 4 个抽象角色槽位（`Hub` 总控台 / `Fast Worker` / `Deep Worker` / `Reviewer`）确认本机模型分工与审查严格度；
3. **按需组装落盘**：生成全局个人底座（`~/.hub/profile.md` 或 `%USERPROFILE%\.hub\profile.md`）与当前工作区隔离目录 `.hub/{protocol,memory,todo,map}.md`；
4. **总控台上岗**：
   - 在 T3 Code 中自动拉起并置顶 **`✦ 总控台`** 线程；
   - 在其他客户端中输出一段可直接复制的总控台上岗启动语。

日常使用时，直接把新需求、Bug 或资料整理任务发给 **`✦ 总控台`** 即可；会话过长后执行 `/clear` 再发一句 `继续总控` 即可无损接班。

---

## License

[MIT](./LICENSE)
