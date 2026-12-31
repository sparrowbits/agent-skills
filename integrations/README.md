# 按需安装与更新

日常编程使用 [k-engineering](../skills/k-engineering/SKILL.md)，无需先初始化。手动建立或升级旧总控时再使用 [solo-orchestrator](../skills/solo-orchestrator/SKILL.md)。

每台设备自行克隆仓库，已有副本从 main 快进同步。先检查工作区，有冲突时保留本地改动。使用 Python 3.10+ 标准库，在仓库根执行。首次安装省略 `--update`。

**macOS / Linux**

```sh
git pull --ff-only origin main
python3 -IB -m unittest discover -s tests
python3 -IB tools/export_skills.py kettu-desk "$HOME/.local/share/agent-skills"
```

**Windows PowerShell**

```powershell
git pull --ff-only origin main
py -3 -IB -m unittest discover -s tests
py -3 -IB tools/export_skills.py kettu-desk "$env:LOCALAPPDATA/agent-skills"
```

逐条执行，前一步失败就停止。输出父目录选在仓库和宿主自动扫描目录之外。核对同一已审版本的导出文件后，在 Kettu 插件管理中从 kettu-desk 子目录安装。只启用一个来源，确认一个技能和八条命令。技能内的只读判定脚本按需运行，不注册后台任务。

更新前固定源版本，确认没有并发写入。同一命令末尾追加 `--update` 可从原版 1.4.3 升级，内容相同不重写，替换时保留同级备份。已有定制、额外文件或未识别的旧布局请导出到新目录。中断或报错后先核目标目录和备份，确认版本及文件完整再重载。两次移动之间发生断电或强制结束进程时，原路径可能暂缺，保留现场并从核实的备份恢复。不得覆盖后来出现的其他目录。

- 插件只带编程技能与 /k-init、/k-dev、/k-improve、/k-focus、/k-handoff、/k-verify、/k-visual、/k-report。项目规范、操作卡及其相对链接留在项目内。
- 其他宿主可把导出参数 kettu-desk 换成 k-engineering，按宿主说明加载独立技能。避免与插件重复安装。
- [ke-board](../skills/ke-board/SKILL.md) 与 [ke-shadow](../skills/ke-shadow/SKILL.md) 分别使用同名参数单独导出。两者默认关闭，每次调用均需明确授权及显式开关。不要覆盖已有定制安装或同步状态目录。后者仅支持 macOS，其他系统跳过，不能绕过沙箱。测试只用临时合成输入，不接入实际项目。
