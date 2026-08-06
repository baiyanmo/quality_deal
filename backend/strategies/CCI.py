from .backtest_strategy_template import BacktestStrategyTemplate
from pandas import DataFrame
import pandas as pd
import numpy as np


def CCI(high, low, close, timeperiod=14):
    """CCI计算（不依赖talib）"""
    tp = (high + low + close) / 3
    sma = tp.rolling(window=timeperiod).mean()
    mad = tp.rolling(window=timeperiod).apply(lambda x: np.abs(x - x.mean()).mean())
    cci = (tp - sma) / (0.015 * mad)
    return cci


class CCIStrategy(BacktestStrategyTemplate):
    def get_singal(self, df: DataFrame):
        cci = self.get_scores(df)
        last_cci = cci.iloc[-1]
        previous_cci = cci.iloc[-2]

        # 上穿-100
        if last_cci > -100 > previous_cci or last_cci > 100 > previous_cci:
            return 1

        # 下穿-100
        if last_cci < 100 < previous_cci or last_cci < -100 < previous_cci:
            return 0

        return -1

    def get_scores(self, df: DataFrame):
        return CCI(df.high, df.low, df.close, timeperiod=14)
