# 按需核对工程决定

在允许本地只读运行且有 Python 3.10+ 时，从技能目录用 `python3 -IB scripts/decide.py`（Windows 可用 `py -3 -IB scripts/decide.py`）。从标准输入传 UTF-8 JSON，勿把动态值拼进命令。每次一个对象或最多 64 个对象的数组，合计最多 64 KiB。输出同形的 `decision` 与 `reason`，不联网、不落盘、不调用 Kettu。输入无效整批返回 `hold` 和退出码 2。出现执行错误或无输出时回到[总控核对单](controller.md)，不得据此放行。

只选有关项。输入来自已核实的记录，ID 用一次核对内一致、互不混淆的短代号，禁止传凭据、原文和业务数据。所有字段均必填，另标可选的除外。编号为非空字符串，轮次为正整数。缺证不能补造，冲突先查原件。程序只比较传入的观察，不能证明来源真实，不产生授权，不替代最终回读或保证排他。读到结果时不得直接执行任何动作。只读请求始终只建议。

## 派单与交接

`dispatch` 的 `scope` 绑定目标主机、项目、仓和事项，含同范围历史轮次与重叠写入者。`controller` 是本总控，`owner` 是已核唯一调度者。`sources` 的每项为 [实际核到的范围, 状态]。不可把目标主机填作本机空结果的来源。仅证实当前无重复、未知或冲突才填 `clear`。外部执行器确证不适用可填 `clear`。已完成待收填 `finished`，运行、排队、等待、占用填 `running/queued/waiting/busy`，截断、失联、中断、超时未证实等填 `unknown`。资源须实际确认可用或已获独占，瞬时空闲不代表已取得使用权。开工复核时加 `planned` 与 `actual`，各为 [模型, 档位, 有效模式]，差异交总控核对硬性条件与偏好。`track` 沿原任务查，`wait` 排队，`reconcile` 先对账，`clear` 仅表明未见冲突。

`review` 输入同版 `candidate/current`、完整作者核对 `complete`，`writers` 列出初写、合写与返修的 [实际模型, 会话]。`reviewers` 是新会话 [实际模型, 会话, 只读依据] 列表。模型使用规范 ID，不拼账号与强度。默认仅认系统只读 `native`。仅当项目明确允许提示级只读且已核前后冻结摘要与写入范围时，额外传 `allow_verified=true` 才能接受 `verified`。有原生只读硬要求、未授权或无法核实均不得启用该例外。`policy` 取 `independent`、明确允许同模型单审的 `project_single` 或严格双审 `dual`（还须 `blind=true` 确认互盲）。`independent` 只认资格，`same_model` 仅是项目同模型复核。`ineligible` 不满足，不能据此放行。

`approval` 的 `request` 为 [范围, 动作, 轮次, 候选或授权对象]，`history` 表示已查原文及有效期和消耗记录，`pending` 列已有待决键。`grant` 无则 null，有则给 `key`（同形）、`source`（用户原件 `user` 或项目认可的授权原件 `project`）、`ref` 定位符和 `state`（仅 `approved` 仍有效）。`pending` 复用原入口，`ask` 表示缺决定，`blocked/reconcile` 不继续。`granted` 仅匹配本次范围。实际使用前再核并在原账登记，不重用已消耗的批准。

```json
[
  {"kind":"dispatch","scope":"H/P/R/T","controller":"C","owner":"C","sources":{"board":["H/P/R/T","clear"],"sessions":["H/P/R/T","clear"],"workflow":["H/P/R/T","queued"],"tree":["H/P/R/T","clear"],"external":["H/P/R/T","clear"],"resources":["H/P/R/T","clear"]}},
  {"kind":"review","policy":"project_single","candidate":"v2","current":"v2","writers":[["A","W"]],"complete":true,"reviewers":[["A","R","native"]]},
  {"kind":"approval","request":["H/P/R/T","rework",3,"v2"],"history":true,"pending":[],"grant":{"key":["H/P/R/T","rework",2,"v1"],"source":"user","ref":"e7","state":"approved"}}
]
```

上例输出依次为 `track`、`same_model`、`ask`。

## 收尾

`archive` 的 `sent/live` 分别取开工记录和最新回读，依次为 [主机, 项目, 父会话, 子会话, 轮次, 代理, 模型, 档位, 有效权限模式]。本机用相同明确标识，父会话须来自真实 `parent_id`，不可填猜测值。`controller` 是本总控。`ordinary` 确认为普通直属，`authorized` 仅在非只读且获派单及归档双授权时为真。`event` 为 `new/duplicate/pending`。`started_by_you/status/archived/pinned` 从最新观察取，`running_work/waiting_requests` 若返回须照录为脱敏列表和数量，省略仍要交叉核实。`holds` 列所有阻碍，包括待批、排队、异常、接管、变更、重复使用、子任务或写权未释放，不确定也列入。

`checked` 只填已有证据的结论。`terminal` 对应终态通知，`complete` 全文已收取，`latest` 最新轮次无续投，`handoff` 结论、遗留责任与写权交接完，`idle` 历史与工具交叉确认无待办和后台，`unchanged` 无异常变化或接管，`final` 不再复用，`sandbox` 核实实际权限。`eligible` 后仍须临操作复核，`keep/skip/recheck` 均不发归档调用。

`receipt` 的 `target/seen` 分别绑定原回报与实际回读的 [主机, 项目, 会话, 轮次, 结论摘要指纹]。`archived` 取回读值。复核前后归属、状态转移、配置及轮次，确无接管、续投、置顶或新活动时 `stable=true`，否则填 false。出现 `conflict` 保留记录并提示用户核对，不重复调用。`outcome` 取实际结果，`after_turn` 或拒绝先记 `pending`，下个自然检查点只回读，填 `recheck`。仅 `recorded` 记已归档。

```json
[
  {"kind":"archive","controller":"C","sent":["H","P","C","S",1,"X","A","high","read-only"],"live":["H","P","C","S",1,"X","A","high","read-only"],"ordinary":true,"authorized":true,"started_by_you":true,"status":"ready","event":"new","pinned":false,"archived":false,"checked":["terminal","complete","latest","handoff","idle","unchanged","final","sandbox"],"holds":[]},
  {"kind":"receipt","target":["H","P","S",1,"e1"],"seen":["H","P","S",1,"e1"],"outcome":"after_turn","archived":false,"stable":true}
]
```

上例依次为 `eligible`、`pending`。

## 交付与兼容

- `delivery` 的 `candidate/current` 绑定冻结版和实际组合的输入、版本与环境。`required` 按原验收条件列出每项和所需层级，`proof` 按项给 [实测版本, 真实层级, 结果, 凭据索引]，仅同版同层 `pass` 可抵扣。失败、跳过、待核分别报 `fail/skipped/pending`，不得混作通过。`open` 列 [遗留问题, 责任人, 恢复动作或条件]。`incomplete` 附 `missing` 及逐项原因 `gaps`，`partial` 有未结责任，`evidenced` 仅表示所列条件有证据，不能推断发布、签认或清理权。
- `budget` 用 `sizes` 给全部待核文件的实际字节数，`affected` 列各受影响项目和所用文件代号。按原约束逐项目填 `limits`，`single` 逐文件列上限，`total` 列总上限，`groups` 列所有 [组上限, 文件代号列表]（无分组填空数组）。仅确证无单项或总量限制时该值填 `uncapped`，未核留缺不可放行。`compatible` 须核过命令、参数、只读边界与角色。`fits` 仅表示给定约束相符，`over` 或 `hold` 不覆盖。
- `coverage` 核实际授权绑定 `enabled`、`bound/actual` 的 [项目, 账号, 入口, 候选]。每次只核一个候选，`expected/supplied/checked` 分列目标、实传和有回执的项，`state` 取实际状态，仅 `complete` 且范围一致为 `covered`，表示已覆盖，不代表验收通过。缺失或 `unverified` 不阻塞正常开发。

```json
[
  {"kind":"delivery","candidate":"v2","current":"v2","required":{"api":"live"},"proof":{"api":["v2","mock","pass","e2"]},"open":[]},
  {"kind":"budget","sizes":{"base":5130,"rest":12000},"affected":{"P":["base","rest"]},"limits":{"P":{"single":{"base":5120,"rest":"uncapped"},"total":18432,"groups":[]}},"compatible":true},
  {"kind":"coverage","enabled":true,"bound":["P","A","T","v2"],"actual":["P","B","T","v2"],"expected":["x"],"supplied":["x"],"checked":[],"state":"skipped"}
]
```

上例依次为 `incomplete`、`over`、`unverified`。
