@AGENTS.md

# Claude Code 补充入口

- 本文件通过 `@AGENTS.md` 引入项目唯一规范真源，请严格遵守其中全部规则。
- 跨会话 / 跨 Agent 协同工作时，请结合已安装的 `planning-with-files` 与 `coding-standards` 技能：
  - 开始复杂修改前：先读取根目录 [task_plan.md](./task_plan.md)、[findings.md](./findings.md)、[progress.md](./progress.md) 以及 [.workbuddy/memory/2026-11-13.md](./.workbuddy/memory/2026-11-13.md)。
  - 每次阶段推进、遇到报错或沉淀新结论时，及时同步更新 `task_plan.md` / `findings.md` / `progress.md`，确保后续切换回 WorkBuddy、Antigravity 或 ZCode 时无缝衔接。
