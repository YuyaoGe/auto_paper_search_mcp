#!/usr/bin/env python3
"""
学术论文递归分析MCP系统 - SSE模式启动脚本
专门用于启动SSE模式的MCP服务器，包含更好的错误处理
"""

import logging
import time
import signal
import sys
from paper_analysis_mcp import mcp_app

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 全局变量用于优雅关闭
server_running = False

def signal_handler(signum, frame):
    """处理中断信号"""
    global server_running
    logger.info("收到中断信号，正在优雅关闭服务器...")
    server_running = False
    sys.exit(0)

def start_sse_server(host='localhost', port=8001):
    """启动SSE模式的MCP服务器"""
    global server_running
    
    # 注册信号处理器
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        logger.info("="*60)
        logger.info("学术论文递归分析MCP系统 - SSE模式")
        logger.info("="*60)
        logger.info(f"服务器地址: http://{host}:{port}")
        logger.info(f"SSE端点: http://{host}:{port}/mcp/sse")
        logger.info(f"消息端点: http://{host}:{port}/mcp/messages/")
        logger.info("正在初始化服务器...")
        
        # 等待服务器完全初始化
        time.sleep(3)
        
        logger.info("服务器初始化完成，开始监听连接...")
        logger.info("按 Ctrl+C 停止服务器")
        
        server_running = True
        
        # 启动SSE模式服务器
        mcp_app.run("sse", host=host, port=port)
        
    except KeyboardInterrupt:
        logger.info("用户中断，正在关闭服务器...")
    except Exception as e:
        logger.error(f"服务器启动失败: {e}")
        logger.error("可能的解决方案:")
        logger.error("1. 检查端口是否被占用")
        logger.error("2. 确保有足够的权限")
        logger.error("3. 尝试使用不同的端口")
        return False
    
    return True

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='学术论文递归分析MCP系统 - SSE模式启动器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main.py                    # 使用默认端口8001
  python main.py --port 8080        # 使用指定端口
  python main.py --host 0.0.0.0     # 允许外部连接
        """
    )
    
    parser.add_argument('--port', type=int, default=8001, help='服务器端口 (默认: 8001)')
    parser.add_argument('--host', default='localhost', help='服务器主机地址 (默认: localhost)')
    parser.add_argument('--debug', action='store_true', help='启用调试模式')
    
    args = parser.parse_args()
    
    # 设置调试模式
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("调试模式已启用")
    
    # 启动服务器
    success = start_sse_server(host=args.host, port=args.port)
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main() 