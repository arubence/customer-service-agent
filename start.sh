#!/bin/bash
# 智能客服 Agent 启动脚本

echo "=================================="
echo "  智能客服知识库 Agent 启动中..."
echo "=================================="

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "❌ 需要 Python 3，请先安装"
    exit 1
fi

# 安装依赖
echo "📦 安装依赖..."
pip3 install -r requirements.txt -q

# 检查 API Key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo ""
    echo "⚠️  未检测到 ANTHROPIC_API_KEY 环境变量"
    echo "请设置后重新运行："
    echo "  export ANTHROPIC_API_KEY=sk-ant-xxxxxx"
    echo "  ./start.sh"
    exit 1
fi

echo ""
echo "✅ 依赖已就绪"
echo "🚀 启动后端服务 (端口 8765)..."
echo ""
echo "📌 使用方式："
echo "  1. 在浏览器中打开 frontend/index.html"
echo "  2. 或直接访问 http://localhost:8765"
echo ""
echo "按 Ctrl+C 停止服务"
echo "=================================="

cd backend && python3 server.py
