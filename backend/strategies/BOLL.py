from .backtest_strategy_template import BacktestStrategyTemplate
from pandas import DataFrame
import pandas as pd
import numpy as np


def BBANDS(close, timeperiod=14, nbdevup=2, nbdevdn=2, matype=0):
    """布林带计算（不依赖talib）"""
    middle = close.rolling(window=timeperiod).mean()
    std = close.rolling(window=timeperiod).std()
    upper = middle + nbdevup * std
    lower = middle - nbdevdn * std
    return upper, middle, lower


class BOLLStrategy(BacktestStrategyTemplate):
    """BOLL指标策略"""

    def get_singal(self, df: DataFrame):
        upper, middle, lower = self.get_boll(df)
        # 获取最新价格
        current_price = df.close.iloc[-1]

        # 穿越上轨，买入信号
        if current_price > upper.iloc[-1]:
            return 1

        # 穿越下轨，卖出信号
        if current_price < lower.iloc[-1]:
            return 0

        return -1

    def get_boll(self, df: DataFrame):
        return BBANDS(df.close, timeperiod=14, nbdevup=2, nbdevdn=2, matype=0)

    def show_score(self, df, ax):
        upper, middle, lower = self.get_boll(df)
        df["upper"] = upper
        df["middle"] = middle
        df["lower"] = lower
        df[["close", "middle", "upper", "lower"]].plot(
            ax=ax, grid=True, title="BOLL", figsize=(20, 10)
        )
