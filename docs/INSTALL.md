# 安装与更新

## 安装

### 模式一：开发者模式（已有仓库 checkout）

如果你已经 clone 了本仓库（例如 `~/Project/Android/github/snowball-distill-skill`），
安装 = 把仓库软链进 Claude Code 的 skills 目录：

```bash
./tools/install.sh
```

默认软链到 `~/.claude/skills/snowball-distill-skill`；可用环境变量
`SKILLS_DIR` 覆盖目标目录。脚本幂等，重复执行提示无需变更。

### 模式二：最终用户模式（无 checkout）

直接把仓库克隆进 skills 目录：

```bash
./tools/install.sh --clone https://github.com/<you>/snowball-distill-skill.git
```

### 安装后

重启 Claude Code（或新开会话），即可使用 `/snowball-distill-skill …`。

## 更新

两种模式统一：**`git pull` 即更新**（语料、蒸馏知识、脚本一起更新）。

- 模式一：在你的 checkout 里 `git pull`
- 模式二：在 `~/.claude/skills/snowball-distill-skill` 里 `git pull`
- **懒人方式**：在 skill 会话里说"更新知识库"，skill 会执行 `git pull`
  并汇报新增的蒸馏修订（changelog）与新增语料时段

更新后如提示"语料有更新但蒸馏尚未跟上"，说明维护者还没跑增量再蒸馏，
按 `docs/DISTILL.md` 处理（或等下一次发布）。

## 卸载

```bash
./tools/install.sh --uninstall
```

软链直接删除；克隆目录确认是本 skill（SKILL.md 名称匹配）后删除。
