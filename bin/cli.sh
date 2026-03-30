#!/bin/bash
#
# 医嘱级联生态链断裂检测器 - CLI 入口脚本
# Order Cascade Ecosystem Detector CLI Entry Point
#
# 用法:
#   ./bin/cli.sh analyze --input data/sample_orders.json --dry-run
#   ./bin/cli.sh visualize --input data/report.json --output data/report.html
#

set -e

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 打印带颜色的消息
info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检测Python环境
detect_python() {
    PYTHON_CMD=""
    # 尝试python3
    if command -v python3 &> /dev/null; then
        if python3 --version &> /dev/null; then
            PYTHON_CMD="python3"
        fi
    fi
    # 尝试python
    if [ -z "$PYTHON_CMD" ] && command -v python &> /dev/null; then
        if python --version &> /dev/null; then
            PYTHON_CMD="python"
        fi
    fi
    # 尝试python.exe
    if [ -z "$PYTHON_CMD" ] && command -v python.exe &> /dev/null; then
        if python.exe --version &> /dev/null; then
            PYTHON_CMD="python.exe"
        fi
    fi

    if [ -z "$PYTHON_CMD" ]; then
        error "未找到可用的Python，请安装Python 3.10+"
        exit 1
    fi

    PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
    if [ -z "$PYTHON_VERSION" ]; then
        # Windows Git Bash might output differently
        PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | sed 's/.*Python \([0-9.]*\).*/\1/')
    fi
    info "检测到Python版本: $PYTHON_VERSION"

    # 检查版本
    if [ -n "$PYTHON_VERSION" ]; then
        PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d. -f1)
        PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d. -f2)
        if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 10 ]); then
            error "Python版本需要3.10+，当前版本: $PYTHON_VERSION"
            exit 1
        fi
    else
        warn "无法检测Python版本，继续安装..."
    fi
}

# 安装Python依赖
install_python_deps() {
    info "安装Python依赖..."

    cd "$PROJECT_DIR"

    if [ -f "requirements.txt" ]; then
        $PYTHON_CMD -m pip install -r requirements.txt --quiet
        info "Python依赖安装完成"
    else
        warn "未找到requirements.txt，跳过Python依赖安装"
    fi
}

# 检测Node.js环境
detect_nodejs() {
    if command -v node &> /dev/null; then
        NODE_VERSION=$(node --version 2>&1)
        info "检测到Node.js版本: $NODE_VERSION"
        HAVE_NODE=true
    else
        warn "未找到Node.js，将使用Python CLI"
        HAVE_NODE=false
    fi
}

# 安装Node.js依赖
install_nodejs_deps() {
    if [ "$HAVE_NODE" = false ]; then
        return
    fi

    info "安装Node.js依赖..."

    cd "$PROJECT_DIR/src/cli"

    if [ -f "package.json" ]; then
        if [ -d "node_modules" ]; then
            info "Node.js依赖已存在，跳过安装"
        else
            npm install --silent
            info "Node.js依赖安装完成"
        fi
    else
        warn "未找到package.json，跳过Node.js依赖安装"
    fi
}

# 解析CLI参数
parse_args() {
    CLI_TYPE="python"  # 默认使用Python CLI

    if [ "$HAVE_NODE" = true ]; then
        # 检查是否有--cli python/node 参数
        for arg in "$@"; do
            if [ "$arg" = "--cli" ] || [ "$arg" = "--cli=python" ]; then
                CLI_TYPE="python"
                break
            elif [ "$arg" = "--cli=node" ]; then
                CLI_TYPE="node"
                break
            fi
        done

        # 如果用户没有指定，默认检查是否安装了TypeScript编译产物
        if [ "$CLI_TYPE" = "python" ]; then
            if [ ! -d "$PROJECT_DIR/src/cli/dist" ] && [ -d "$PROJECT_DIR/src/cli/node_modules" ]; then
                warn "检测到Node.js环境但未编译，将使用Python CLI"
            fi
        fi
    fi
}

# 运行Python CLI
run_python_cli() {
    info "使用Python CLI..."

    cd "$PROJECT_DIR"

    # 设置PYTHONPATH
    export PYTHONPATH="$PROJECT_DIR/src/python"

    # 构建命令
    CMD="$PYTHON_CMD -m order_cascade $@"

    info "执行: $CMD"
    eval $CMD
}

# 运行Node.js CLI
run_node_cli() {
    info "使用Node.js CLI..."

    cd "$PROJECT_DIR/src/cli"

    # 检查是否已编译
    if [ ! -d "dist" ]; then
        warn "TypeScript未编译，开始编译..."
        npm run build
    fi

    # 使用编译后的JS或ts-node
    if [ -f "dist/index.js" ]; then
        CMD="node dist/index.js $@"
    else
        CMD="npx ts-node src/index.ts $@"
    fi

    info "执行: $CMD"
    eval $CMD
}

# 主函数
main() {
    echo "========================================"
    echo "  医嘱级联生态链断裂检测器 CLI"
    echo "  Order Cascade Ecosystem Detector"
    echo "========================================"
    echo ""

    # 检测环境
    detect_python
    detect_nodejs

    # 询问是否安装依赖（静默模式，自动安装）
    install_python_deps
    install_nodejs_deps

    # 解析参数，确定使用哪个CLI
    parse_args "$@"

    # 运行CLI
    if [ "$CLI_TYPE" = "node" ]; then
        run_node_cli "$@"
    else
        run_python_cli "$@"
    fi
}

# 显示帮助
show_help() {
    echo "医嘱级联生态链断裂检测器 CLI"
    echo ""
    echo "用法:"
    echo "  $0 <command> [options]"
    echo ""
    echo "命令:"
    echo "  analyze                    分析医嘱数据，检测级联断裂点"
    echo "  visualize                  生成HTML可视化报告"
    echo ""
    echo "选项:"
    echo "  --cli python|node          指定使用Python或Node.js CLI (默认: 自动检测)"
    echo "  -h, --help                 显示帮助信息"
    echo "  -v, --version              显示版本信息"
    echo ""
    echo "示例:"
    echo "  $0 analyze --input data/sample_orders.json --dry-run"
    echo "  $0 visualize --input data/report.json --output data/report.html"
    echo "  $0 analyze --input data/sample_orders.json --department 呼吸科 --dry-run"
    echo ""
}

# 如果没有参数，显示帮助
if [ $# -eq 0 ]; then
    show_help
    exit 0
fi

# 运行主函数
main "$@"
