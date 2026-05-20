import logging
import sys
from typing import Optional

# 定义公共接口，允许其他模块通过"from module import *"导入这些对象
__all__ = ["logger", "setup_logger", "progress"]

# ANSI颜色编码，用于彩色输出
COLORS = {
    'DEBUG': '\033[0;36m',  # 青色
    'INFO': '\033[0;32m',  # 绿色
    'WARNING': '\033[0;33m',  # 黄色
    'ERROR': '\033[0;31m',  # 红色
    'CRITICAL': '\033[0;35m',  # 品红
    'RESET': '\033[0m'  # 重置颜色
}


class ColoredFormatter(logging.Formatter):
    """自定义格式化器，根据日志级别为整个日志行着色"""

    def format(self, record):
        # 先使用父类的格式化方法处理日志记录
        formatted = super().format(record)
        # 根据日志级别获取对应的颜色代码
        color = COLORS.get(record.levelname)
        if color:
            # 为日志行添加颜色前缀和重置后缀
            return f"{color}{formatted}{COLORS['RESET']}"
        return formatted


def setup_logger(name: str = 'colorful_logger',
                 level: int = logging.INFO,
                 log_file: Optional[str] = None) -> logging.Logger:
    """
    设置并返回一个带有彩色输出的日志记录器实例

    参数:
        name: 日志记录器名称
        level: 日志级别(默认: INFO)
        log_file: 可选的日志文件路径，用于保存日志

    返回:
        logging.Logger: 配置好的日志记录器实例
    """
    # 获取指定名称的日志记录器
    logger = logging.getLogger(name)
    # 设置日志级别
    logger.setLevel(level)

    # 清除已有的处理器，避免日志重复输出
    logger.handlers.clear()

    # 阻止日志传播到根日志记录器
    # 这可以防止根处理器输出额外的日志行，如"INFO:logger-name:message"
    logger.propagate = False

    # 创建控制台处理器，用于彩色输出
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)

    # 日志格式: [时间] 级别名称 模块:行号 - 消息
    formatter = ColoredFormatter(
        fmt='[%(asctime)s] %(levelname)-8s %(module)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 如果指定了日志文件，则添加文件处理器
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        # 文件处理器不使用颜色
        file_formatter = logging.Formatter(
            fmt='[%(asctime)s] %(levelname)-8s %(module)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)

    return logger


# 创建默认的日志记录器实例
logger = setup_logger()

# *是一个语法标记，用于强制其后的所有参数必须以关键字（keyword-only）方式传入，不能作为位置参数（positional argument）使用。
def progress(stage: str, message: str, *, done: bool | None = None):
    """统一的进度日志辅助函数
    参数:
        stage: 简短的阶段/类别名称
        message: 详细消息
        done: 可选的完成标志(显示✅/❌)
    """
    suffix = ""
    if done:
        suffix = " ✅"  # 完成标志
    elif done is False:
        suffix = " ❌"  # 失败标志
    logger.info(f"[{stage}] {message}{suffix}")


# 使用示例
if __name__ == "__main__":
    logger.debug("这是一条调试消息")
    logger.info("这是一条信息消息")
    logger.warning("这是一条警告消息")
    logger.error("这是一条错误消息")
    logger.critical("这是一条严重错误消息")