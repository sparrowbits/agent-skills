---
name: ke-shadow
description: 仅在用户明确要求使用 ke-shadow 时，对指定 JavaScript 文件做本机隔离语法检查。默认关闭。
---

# 只读旁路

限已获准的本机主工作区顶层会话。仅 macOS，需 Python 3.10+、已有可信 Node.js 和 sandbox-exec。Windows、Linux、工具缺失或隔离自检失败时跳过，禁止改成直接执行。不得自动安装、重试、扩大文件范围或改动正式检查。

将示例中的 <技能目录> 替换为已安装的本技能目录，在项目根调用该脚本，传入本次获准的普通文件相对路径，最多 8 个，每个不超过 512 KiB。编辑前后可用同一组输入分别检查，按位置和摘要核对变化。只将副本送入临时沙箱，用 Node --check 解析独立文件，不执行项目代码或加载项目配置。.js 模块模式可能与原工程不同。环境自检用合成数据。

```sh
python3 -IB "<技能目录>/scripts/shadow.py" --enable --probe
python3 -IB "<技能目录>/scripts/shadow.py" --enable -- src/example.mjs
```

只报告摘要与状态。异常用项目正式流程核实，跳过不计通过。结果不能代替项目构建、测试、审查或验收。没有项目绑定、后台任务、持久日志或外发。
