#!/usr/bin/env bash
# snowball-distill-skill 安装脚本（clone 式安装）
#
# 用法：
#   ./tools/install.sh                 # 开发者模式：软链当前仓库到 skills 目录
#   ./tools/install.sh --clone <url>   # 最终用户模式：克隆到 skills 目录
#   ./tools/install.sh --uninstall     # 卸载
#
# 环境变量：
#   SKILLS_DIR   skills 目录（默认 ~/.claude/skills）

set -euo pipefail

NAME="snowball-distill-skill"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SKILLS_DIR="${SKILLS_DIR:-$HOME/.claude/skills}"
TARGET="$SKILLS_DIR/$NAME"

usage() {
  sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

case "${1:-}" in
  -h|--help)
    usage
    exit 0
    ;;
  --uninstall)
    if [ -L "$TARGET" ]; then
      rm "$TARGET"
      echo "已卸载（软链）: $TARGET"
      exit 0
    fi
    if [ -d "$TARGET" ] && grep -q "name: $NAME" "$TARGET/SKILL.md" 2>/dev/null; then
      rm -rf "$TARGET"
      echo "已卸载（克隆）: $TARGET"
      exit 0
    fi
    echo "未发现已安装的 $NAME（$TARGET 不存在或不是本 skill）"
    exit 0
    ;;
  --clone)
    URL="${2:-}"
    if [ -z "$URL" ]; then
      echo "错误: --clone 需要仓库地址" >&2
      exit 2
    fi
    if [ -e "$TARGET" ] && [ ! -L "$TARGET" ]; then
      if [ -d "$TARGET/.git" ]; then
        echo "已安装，执行 git pull 更新…"
        git -C "$TARGET" pull --ff-only
        exit 0
      fi
      echo "错误: $TARGET 已存在且不是本 skill 的克隆，请先处理后重试" >&2
      exit 2
    fi
    mkdir -p "$SKILLS_DIR"
    git clone "$URL" "$TARGET"
    echo "已克隆安装: $TARGET"
    echo "更新方式：在该目录 git pull，或在 skill 内说『更新知识库』"
    exit 0
    ;;
  "")
    if [ -L "$TARGET" ]; then
      CURRENT="$(cd "$TARGET" && pwd -P)"
      if [ "$CURRENT" = "$REPO_DIR" ]; then
        echo "已安装（软链指向当前仓库），无需变更: $TARGET"
        exit 0
      fi
      echo "错误: $TARGET 已是指向其他位置的软链 (${CURRENT}), 请先 --uninstall" >&2
      exit 2
    fi
    if [ -e "$TARGET" ]; then
      echo "错误: $TARGET 已存在且不是指向本仓库的软链，请先处理后重试" >&2
      exit 2
    fi
    mkdir -p "$SKILLS_DIR"
    ln -s "$REPO_DIR" "$TARGET"
    echo "已安装（软链）: $TARGET -> $REPO_DIR"
    echo "更新方式：在 $REPO_DIR git pull，或在 skill 内说『更新知识库』"
    exit 0
    ;;
  *)
    echo "错误: 未知参数 $1" >&2
    usage >&2
    exit 2
    ;;
esac
