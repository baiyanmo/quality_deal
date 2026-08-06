"""
量化策略模块
包含从 Qbot 整合的策略模板
"""

from .backtest_strategy_template import BacktestStrategyTemplate
from .MACD import MACDStrategy
from .RSI import RSIStrategy
from .BOLL import BOLLStrategy
from .CCI import CCIStrategy

__all__ = [
    'BacktestStrategyTemplate',
    'MACDStrategy',
    'RSIStrategy',
    'BOLLStrategy',
    'CCIStrategy',
]
