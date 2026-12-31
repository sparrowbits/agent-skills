---
name: ke-board
description: 仅在用户明确要求使用 ke-board 时，在本机登记或查询任务进度、返工与待验收项。默认关闭。
---

# 本地任务看板

只在已确认的本机主工作区顶层会话使用。排除子任务、远程、临时工作树、普通问答和通知。不读会话历史，不写项目，不启动后台。已有专用看板时沿用原流程。

用户明确授权后在项目根运行 Python 3.10+，将下面的脚本路径替换为本技能内的实际位置。每次调用都需要显式开关。仅用不含个人或业务数据的任务短编号与证据编号。按项目根隔离，在用户主目录下的 .ke-board-local 保存 SQLite 事件。共享主机需要私有用户目录。

```sh
python3 -IB "<技能目录>/scripts/board.py" --enable start T1
python3 -IB "<技能目录>/scripts/board.py" --enable tested T1 --ref E1
python3 -IB "<技能目录>/scripts/board.py" --enable list
```

续做复用原编号，返工用 rework，受阻用 blocked，待验收用 pending。tested 只表示自测。确认同版独立复审后用 reviewed，用户明确验收后才用 accepted，两者均附独立证据定位符。返工后重新核证。查询用 list 或 history T1。失败时跳过，不自动重试、不据此变更正式状态。
