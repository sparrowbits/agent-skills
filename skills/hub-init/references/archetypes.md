# Workspace Archetypes — 工作区原型体检与协议裁剪

根据 Step 1 实测目录结构将工作区归类为以下三种原型之一，并在 Step 2 问答中请用户确认。不同原型只生成与其匹配的规则段落，**严禁把代码仓专属条款硬塞进非代码工作区，也不要把多仓伞形复杂度硬套到单一工程**。

---

## 1. 单一代码工程（Single Repo / Monorepo）

### 识别信号
- 根目录本身是一个 Git 仓库（或无 Git 的单项目源码目录）；
- 顶层存在典型工程清单：`package.json`、`pyproject.toml`、`Cargo.toml`、`go.mod`、`pom.xml`、`*.csproj`、`CMakeLists.txt`、`Makefile` 等；
- 若含 `pnpm-workspace.yaml`、`workspaces`、`apps/`、`packages/`、`crates/` 等，则为 Monorepo 变体。

### 体检重点
1. **Git 状态**：用跨平台命令 `git rev-parse --is-inside-work-tree`、`git rev-parse --git-common-dir`、`git rev-parse --verify HEAD` 确认是否为有效仓库、是否 worktree、以及是否存在首次提交（无 HEAD 时不得依赖 `git diff HEAD`）。
2. **真实脚本与门禁**：只提取清单文件里**真实存在**的 `dev` / `typecheck` / `lint` / `test` / `build` 命令，绝不编造不存在的命令。
3. **模块边界**：扫顶层目录或 Monorepo 子包，整理轻量路由表（单仓模块少时可直接写在 `protocol.md`，无需强制生成 `map.md`）。
4. **文档与契约**：检查 `AGENTS.md`（是否缺失或仍为占位模板）、是否存在 > 40 KB 大型设计/需求文档（需在 `map.md` 建章节行号索引）、是否有接口契约源（OpenAPI / Swagger / Apifox / GraphQL / Proto）。

### 协议裁剪原则
- **保留**：瘦总控（不读业务源码、不派单前代查）、3 要素任务包、真实门禁命令、高风险改动强制复核、Git 写操作红线（禁止擅自 `commit/add/push/reset`）。
- **删减**：去掉多仓伞形归属、跨仓 `followUps`、多仓库并发隔离等无关段落，保持协议精简轻快。

---

## 2. 多仓 / 伞形工作区（Multi-Repo / Umbrella）

### 识别信号
- 根目录本身无 `.git`（或仅由外置 bare 仓跟踪），但下一级或二级子目录包含多个独立 `.git` 仓库或长期 worktree；
- 常见于多端协同（前端 + 后端 + 小程序 + 桌面端 + 共享脚本）。

### 体检重点
1. **完整仓库拓扑**：对每个子目录独立执行 `git rev-parse --git-dir`、`--git-common-dir`、`--verify HEAD`，区分：普通独立仓、长期 worktree、外置 bare 仓、以及**零提交子仓**（未建立初始提交的子仓不能开 worktree，也无法仅靠 `git diff HEAD` 审增量）。
2. **分仓脚本与构建边界**：按子仓分别记录真实的校验命令与工作目录（`cwd`）。
3. **跨仓契约与忽略配置**：检查跨仓接口/协议文档、以及宿主配置（如 T3 `t3.json` 的忽略目录）是否与可派单子仓一致。

### 协议裁剪原则
- **启用**：子仓归属信号表、跨仓任务拆单与 `followUps`（如 `cross_repo` / `backend`）、零提交子仓采用显式文件变更清单或内容基线审查。
- **注意**：总控先按归属表分拣到具体子仓，边界存疑时可派轻量只读探路或直接交给最可能的主责仓确认，不要在总控亲自通读多个子仓源码。

---

## 3. 非代码工作区（Non-Code Workspace）

适用于：知识库（Obsidian / Notion 导出）、文档工程、学术/行业研究、写作与出版、产品策划与 PRD 库、运维手册 / SOP、运营素材与数据处理目录等。

### 识别信号
- 根目录及主要子目录无代码工程清单（无 `package.json` / `Cargo.toml` / `pyproject.toml` 等），以 Markdown、PDF、Word、表格、图片、笔记、提示词或素材文件为主；
- 可能有 Git（如 Markdown 知识库），也可能**完全没有 Git**。

### 体检重点
1. **目录分类法（Taxonomy）**：扫描 1~2 层目录结构，理解工作区的组织方式（如按主题、按项目、按时间、输入/草稿/成稿分区）。
2. **超大文件与关键索引**：找出 > 40 KB 的长文、资料汇编或规范手册，在 `.hub/map.md` 中建立「文件 → 主题 → 章节/行号索引」，避免总控直接吞读全文。
3. **体例与输出规范**：检查是否已有风格指南、模板目录、命名规范、术语表、引用格式要求。
4. **版本/备份现状**：检测是否存在 Git 或云同步目录（如 iCloud / OneDrive / Obsidian Sync）。**无 Git 是完全正常的，不要报错或强行初始化 Git**。

### 协议裁剪原则（与代码工作区的核心映射）
| 代码工作区概念 | 非代码工作区等价物 |
| --- | --- |
| 不读业务源码（`src/`） | **不整篇吞读长正文/素材库**：总控仅读目录结构、`map.md` 索引与任务摘要，正文精读与撰写交给执行线程 |
| 构建/单测门禁（`lint`/`test`） | **质量核验清单（Checklist / Rubrics）**：如事实与引用来源核对、术语/格式统一、字数或结构达标、无虚构数据 |
| 独立代码审查（Code Review） | **独立审稿/事实核查（Editorial / Fact Review）**：对 M/L 级重要产出，另起干净上下文检查逻辑漏洞、事实依据、受众匹配度与格式合规 |
| 严禁擅自 `git commit/reset` | 若有 Git：严禁擅自提交/回滚；**若无 Git**：严禁破坏性覆盖或删除原稿/原始素材，改动前在指定草稿区落盘或明确列出新建/修改/替换的文件路径清单 |
| 跳过项 | 完全跳过 `AGENTS.md` 代码脚本体检、接口契约扫描、App Logo 扫描与 `package.json` 门禁 |

---

## 4. 跨平台路径与忽略策略（Windows / macOS / Linux）

### 全局底座目录定位
先探测当前操作系统，在生成的文档中按本机真实习惯落盘（如跨平台同步则标注通用表达）：
- **macOS / Linux**：`~/.hub/profile.md`（若检测到历史 `~/.coordinator/profile.md`，可在问答中询问迁移或兼容复用）
- **Windows**：`%USERPROFILE%\.hub\profile.md`（若在 Git Bash / WSL 混合使用，优先以宿主进程可见的 Windows 主目录为准，避免两份 `profile.md` 漂移）

### `.hub/` 忽略策略矩阵
| 场景 | 推荐策略 | 操作方式 |
| --- | --- | --- |
| 标准团队 Git 仓（单仓 / Monorepo / worktree） | **本地静默忽略**（不污染 `.gitignore`） | 定位 `git rev-parse --git-common-dir` 下的 `info/exclude`，幂等追加 `.hub/`；若已被跟踪则如实告知，不擅自 untrack |
| 个人私有 Git 仓 / 外置 bare 伞形仓 | 由用户选择：本地忽略 或 纳入版本控制 | 按用户问答选择执行；纳入版本控制时提醒勿在 `.hub/` 存放密钥/PII |
| 非 Git 工作区（常见于非代码目录、Windows 本地文件夹） | **无需配置 Git 忽略** | 直接创建 `.hub/` 隐藏目录（Windows 下普通 `.hub` 文件夹即可使用，无需特殊权限） |
