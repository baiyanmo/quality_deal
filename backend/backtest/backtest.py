"""
量化因子回测程序
基于 12 个技术因子进行策略回测
使用 Alpha Feed SDK 获取 A 股数据
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime
from stockstats import wrap
from alphafeed import AlphaFeed
import matplotlib.pyplot as plt

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False


def get_api_key():
    """获取 FEED_API_KEY

    .env 位于项目根目录，而本文件在 backend/backtest/ 下，
    因此需要逐级向上查找，不能只看同目录。
    """
    api_key = os.getenv("FEED_API_KEY")
    if not api_key:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        for _ in range(5):
            env_file = os.path.join(current_dir, '.env')
            if os.path.exists(env_file):
                with open(env_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip().startswith('FEED_API_KEY='):
                            api_key = line.strip().split('=', 1)[1].strip()
                            break
                if api_key:
                    break
            current_dir = os.path.dirname(current_dir)
    if not api_key:
        raise ValueError("FEED_API_KEY 未设置")
    return api_key


class BacktestEngine:
    """回测引擎"""

    # 单次请求拉取的日K根数上限（SDK 上限 10000，约覆盖 40 年）
    MAX_KLINES = 10000
    # 长周期指标（SMA200）需要的预热根数
    WARMUP_BARS = 200

    # 可用策略列表
    STRATEGIES = {
        'MULTI_FACTOR': '多因子综合策略',
        'MACD': 'MACD策略',
        'RSI': 'RSI策略',
        'BOLL': '布林带策略',
        'CCI': 'CCI策略',
        'SMA_CROSS': '均线交叉策略',
    }

    def __init__(self, symbol: str, start_date: str, end_date: str,
                 initial_capital: float = 100000, strategy: str = 'MULTI_FACTOR'):
        """
        初始化回测引擎

        Args:
            symbol: 股票代码，如 000001.SZ, 600519.SS
            start_date: 开始日期 YYYY-MM-DD
            end_date: 结束日期 YYYY-MM-DD
            initial_capital: 初始资金
            strategy: 策略名称
        """
        self.symbol = symbol
        self.start_date = start_date
        self.end_date = end_date
        self.initial_capital = initial_capital
        self.strategy = strategy
        self.data = None
        self.signals = None
        self.trades = []
        self.portfolio_value = []

    def fetch_data(self) -> pd.DataFrame:
        """使用 Alpha Feed SDK 获取 A 股历史数据"""
        print(f"正在获取 {self.symbol} 数据 (Alpha Feed)...")

        client = AlphaFeed(api_key=get_api_key())

        # 获取日K线数据
        # count 必须显式指定：SDK 默认只返回 100 根，按日期筛选后极易为空。
        # 免费版对日K不限历史，一次请求即可，10000 根约覆盖 40 年。
        df = client.klines.get(
            self.symbol,
            period='1d',
            count=self.MAX_KLINES,
            to_dataframe=True,
        )

        if df is None or df.empty:
            raise ValueError(f"无法获取 {self.symbol} 的数据")

        # 转换时间戳
        df['Date'] = pd.to_datetime(df['timestamp'], unit='ms')
        df = df.set_index('Date').sort_index()

        # 回测窗口内必须有数据，否则直接报错（此处还未截断，留作指标预热）
        in_window = df[(df.index >= self.start_date) & (df.index <= self.end_date)]
        if in_window.empty:
            raise ValueError(
                f"{self.symbol} 在 {self.start_date} 至 {self.end_date} 期间无数据"
                f"（可用区间 {df.index[0].date()} ~ {df.index[-1].date()}）"
            )

        # 保留完整历史，供 calculate_indicators 预热 SMA200 等长周期指标，
        # 计算完再截断到回测窗口。
        self.data = df
        print(f"获取到 {len(df)} 条数据，窗口内 {len(in_window)} 条")
        return df

    def calculate_indicators(self) -> pd.DataFrame:
        """计算 12 个技术指标"""
        print("正在计算技术指标...")

        df = self.data.copy()
        df = wrap(df)

        # 1. 趋势指标
        df['sma_50'] = df['close_50_sma']
        df['sma_200'] = df['close_200_sma']
        df['ema_10'] = df['close_10_ema']

        # 2. 动量指标
        df['macd'] = df['macd']
        df['macd_signal'] = df['macds']
        df['macd_hist'] = df['macdh']
        df['rsi'] = df['rsi']

        # 3. 波动率指标
        df['boll_mid'] = df['boll']
        df['boll_upper'] = df['boll_ub']
        df['boll_lower'] = df['boll_lb']
        df['atr'] = df['atr']

        # 4. 成交量指标
        df['vwma'] = df['vwma']

        # 指标算完再截断到回测窗口：
        # 若先截断再算，窗口开头的 SMA200 等长周期指标会全是 NaN。
        df = df[(df.index >= self.start_date) & (df.index <= self.end_date)]
        if df.empty:
            raise ValueError(f"{self.symbol} 在回测窗口内无数据")

        self.data = df
        print(f"技术指标计算完成，回测窗口 {len(df)} 条")
        return df

    def generate_signals(self) -> pd.DataFrame:
        """根据策略生成交易信号"""
        print(f"正在生成交易信号 (策略: {self.strategy})...")

        df = self.data.copy()
        df['signal'] = 0  # 0: 持有, 1: 买入, -1: 卖出

        if self.strategy == 'MACD':
            # MACD策略: MACD > Signal 买入, MACD < Signal 卖出
            df.loc[df['macd'] > df['macd_signal'], 'signal'] = 1
            df.loc[df['macd'] < df['macd_signal'], 'signal'] = -1

        elif self.strategy == 'RSI':
            # RSI策略: RSI < 30 超卖买入, RSI > 70 超买卖出
            df.loc[df['rsi'] < 30, 'signal'] = 1
            df.loc[df['rsi'] > 70, 'signal'] = -1

        elif self.strategy == 'BOLL':
            # 布林带策略: 价格跌破下轨买入, 突破上轨卖出
            df.loc[df['close'] < df['boll_lower'], 'signal'] = 1
            df.loc[df['close'] > df['boll_upper'], 'signal'] = -1

        elif self.strategy == 'SMA_CROSS':
            # 均线交叉策略: 短期均线 > 长期均线 买入, 反之卖出
            df.loc[df['sma_50'] > df['sma_200'], 'signal'] = 1
            df.loc[df['sma_50'] < df['sma_200'], 'signal'] = -1

        elif self.strategy == 'MULTI_FACTOR':
            # 多因子综合策略（默认）
            df['score'] = 0
            df['score'] += (df['close'] > df['sma_50']).astype(int)
            df['score'] += (df['close'] > df['sma_200']).astype(int)
            df['score'] += (df['sma_50'] > df['sma_200']).astype(int)
            df['score'] += (df['macd'] > df['macd_signal']).astype(int)
            df['score'] += (df['rsi'] < 70).astype(int)
            df['score'] += (df['rsi'] > 30).astype(int)
            df['score'] += (df['close'] > df['boll_mid']).astype(int)
            df['score'] += (df['close'] < df['boll_upper']).astype(int)
            df['score'] += (df['close'] > df['boll_lower']).astype(int)
            df['score'] += df['vwma'].notna().astype(int)

            df.loc[df['score'] >= 7, 'signal'] = 1
            df.loc[df['score'] <= 3, 'signal'] = -1

        else:
            # 默认使用多因子策略
            df['score'] = 0
            df['score'] += (df['close'] > df['sma_50']).astype(int)
            df['score'] += (df['close'] > df['sma_200']).astype(int)
            df['score'] += (df['sma_50'] > df['sma_200']).astype(int)
            df['score'] += (df['macd'] > df['macd_signal']).astype(int)
            df['score'] += (df['rsi'] < 70).astype(int)
            df['score'] += (df['rsi'] > 30).astype(int)
            df['score'] += (df['close'] > df['boll_mid']).astype(int)
            df['score'] += (df['close'] < df['boll_upper']).astype(int)
            df['score'] += (df['close'] > df['boll_lower']).astype(int)
            df['score'] += df['vwma'].notna().astype(int)

            df.loc[df['score'] >= 7, 'signal'] = 1
            df.loc[df['score'] <= 3, 'signal'] = -1

        # 去除信号重复 - 将0替换为前一个非零值
        df['position'] = df['signal'].ffill()
        df['position'] = df['position'].fillna(0)

        self.signals = df
        print(f"生成信号: 买入 {sum(df['signal'] == 1)} 次, 卖出 {sum(df['signal'] == -1)} 次")
        return df

    def run_backtest(self) -> dict:
        """执行回测"""
        print("正在执行回测...")

        df = self.signals.copy()

        # 初始化
        capital = self.initial_capital
        position = 0
        portfolio_values = []
        trades = []

        for i in range(len(df)):
            current_price = df['close'].iloc[i]
            current_date = df.index[i]
            signal = df['signal'].iloc[i]

            # 计算当前组合价值
            portfolio_value = capital + position * current_price
            portfolio_values.append({
                'date': current_date,
                'value': portfolio_value,
                'capital': capital,
                'position': position,
                'price': current_price
            })

            # 执行交易
            if signal == 1 and position == 0:
                shares = int(capital / current_price)
                if shares > 0:
                    cost = shares * current_price
                    capital -= cost
                    position = shares
                    trades.append({
                        'date': current_date,
                        'action': 'BUY',
                        'price': current_price,
                        'shares': shares,
                        'value': cost
                    })

            elif signal == -1 and position > 0:
                revenue = position * current_price
                capital += revenue
                trades.append({
                    'date': current_date,
                    'action': 'SELL',
                    'price': current_price,
                    'shares': position,
                    'value': revenue
                })
                position = 0

        # 最终组合价值
        final_value = capital + position * df['close'].iloc[-1]
        portfolio_values.append({
            'date': df.index[-1],
            'value': final_value,
            'capital': capital,
            'position': position,
            'price': df['close'].iloc[-1]
        })

        self.portfolio_value = pd.DataFrame(portfolio_values)
        self.trades = trades

        results = self._calculate_results()
        return results

    def _calculate_results(self) -> dict:
        """计算回测结果"""
        df = self.portfolio_value.copy()
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date')

        # 计算收益率
        df['returns'] = df['value'].pct_change()

        # 计算累计收益
        df['cumulative_returns'] = (1 + df['returns']).cumprod() - 1

        # 计算基准收益（买入持有）
        initial_price = df['price'].iloc[0]
        df['benchmark_returns'] = df['price'] / initial_price - 1

        # 计算最大回撤
        df['peak'] = df['value'].cummax()
        df['drawdown'] = (df['value'] - df['peak']) / df['peak']

        # 统计结果
        total_return = (df['value'].iloc[-1] / df['value'].iloc[0]) - 1
        benchmark_return = df['benchmark_returns'].iloc[-1]
        max_drawdown = df['drawdown'].min()
        sharpe_ratio = self._calculate_sharpe(df['returns'])

        # 交易统计
        num_trades = len(self.trades)
        win_trades = 0
        lose_trades = 0
        if num_trades > 0:
            for i in range(0, len(self.trades) - 1, 2):
                if i + 1 < len(self.trades):
                    buy_price = self.trades[i]['price']
                    sell_price = self.trades[i + 1]['price']
                    if sell_price > buy_price:
                        win_trades += 1
                    else:
                        lose_trades += 1

        results = {
            'symbol': self.symbol,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'initial_capital': self.initial_capital,
            'final_value': df['value'].iloc[-1],
            'total_return': total_return,
            'benchmark_return': benchmark_return,
            'alpha': total_return - benchmark_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'num_trades': num_trades,
            'win_trades': win_trades,
            'lose_trades': lose_trades,
            'win_rate': win_trades / (win_trades + lose_trades) if (win_trades + lose_trades) > 0 else 0,
            'dataframe': df
        }

        return results

    def _calculate_sharpe(self, returns: pd.Series, risk_free_rate: float = 0.02) -> float:
        """计算夏普比率"""
        if returns.std() == 0:
            return 0
        excess_returns = returns - risk_free_rate / 252
        return np.sqrt(252) * excess_returns.mean() / returns.std()

    def plot_results(self, results: dict):
        """绘制回测结果"""
        print("正在绘制图表...")

        df = results['dataframe']

        fig, axes = plt.subplots(3, 1, figsize=(12, 10))

        # 图1: 组合价值 vs 基准
        axes[0].plot(df.index, df['value'], label='策略组合', linewidth=2)
        axes[0].plot(df.index, df['value'].iloc[0] * (1 + df['benchmark_returns']),
                     label='买入持有', linewidth=1, linestyle='--')
        axes[0].set_title(f'{self.symbol} 回测结果', fontsize=14)
        axes[0].set_ylabel('组合价值')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)

        # 图2: 收益率对比
        axes[1].plot(df.index, df['cumulative_returns'] * 100, label='策略收益', linewidth=2)
        axes[1].plot(df.index, df['benchmark_returns'] * 100, label='基准收益', linewidth=1, linestyle='--')
        axes[1].set_title('累计收益率对比', fontsize=14)
        axes[1].set_ylabel('收益率 (%)')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)

        # 图3: 回撤
        axes[2].fill_between(df.index, df['drawdown'] * 100, 0, alpha=0.3, color='red')
        axes[2].plot(df.index, df['drawdown'] * 100, color='red', linewidth=1)
        axes[2].set_title('回撤', fontsize=14)
        axes[2].set_ylabel('回撤 (%)')
        axes[2].grid(True, alpha=0.3)

        plt.tight_layout()

        save_path = os.path.join(os.path.dirname(__file__), f'backtest_{self.symbol}.png')
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
        print(f"图表已保存: {save_path}")

        plt.show()

    def print_results(self, results: dict):
        """打印回测结果"""
        print("\n" + "=" * 60)
        print("回测结果报告")
        print("=" * 60)
        print(f"股票代码: {results['symbol']}")
        print(f"回测期间: {results['start_date']} 至 {results['end_date']}")
        print("-" * 60)
        print(f"初始资金: {results['initial_capital']:,.2f}")
        print(f"最终价值: {results['final_value']:,.2f}")
        print(f"总收益率: {results['total_return']:.2%}")
        print(f"基准收益率: {results['benchmark_return']:.2%}")
        print(f"超额收益(Alpha): {results['alpha']:.2%}")
        print("-" * 60)
        print(f"最大回撤: {results['max_drawdown']:.2%}")
        print(f"夏普比率: {results['sharpe_ratio']:.2f}")
        print("-" * 60)
        print(f"交易次数: {results['num_trades']}")
        print(f"盈利次数: {results['win_trades']}")
        print(f"亏损次数: {results['lose_trades']}")
        print(f"胜率: {results['win_rate']:.2%}")
        print("=" * 60)


def main():
    """主函数"""
    # A 股配置
    SYMBOL = "000001.SZ"       # 平安银行（深圳）
    START_DATE = "2026-03-01"  # 开始日期
    END_DATE = "2026-08-05"    # 结束日期
    INITIAL_CAPITAL = 100000   # 初始资金

    engine = BacktestEngine(
        symbol=SYMBOL,
        start_date=START_DATE,
        end_date=END_DATE,
        initial_capital=INITIAL_CAPITAL
    )

    try:
        engine.fetch_data()
        engine.calculate_indicators()
        engine.generate_signals()
        results = engine.run_backtest()
        engine.print_results(results)
        engine.plot_results(results)

    except Exception as e:
        print(f"回测失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
