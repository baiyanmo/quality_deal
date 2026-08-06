"""
选股模块
支持三种选股方式：
1. 全市场选股 - 从所有股票中筛选
2. 板块选股 - 在特定板块中筛选
3. 自选股票 - 用户手动选择
"""

import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class StockInfo:
    """股票基本信息"""
    symbol: str
    name: str
    industry: str = ""
    pe: float = 0
    pb: float = 0
    roe: float = 0
    revenue_growth: float = 0
    profit_growth: float = 0


class StockScreener:
    """股票筛选器"""

    # A股板块列表
    SECTORS = {
        '主板': ['600xxx', '000xxx'],
        '创业板': ['300xxx'],
        '科创板': ['688xxx'],
        '北交所': ['8xxxxx'],
    }

    # 行业列表
    INDUSTRIES = [
        '银行', '保险', '证券', '房地产', '建筑建材',
        '钢铁', '有色金属', '煤炭', '石油化工', '基础化工',
        '机械', '电力设备', '国防军工', '汽车', '家用电器',
        '食品饮料', '纺织服饰', '医药生物', '传媒', '电子',
        '计算机', '通信', '公用事业', '交通运输', '商贸零售',
        '农林牧渔', '社会服务', '环保', '美容护理', '综合',
    ]

    # 预设选股策略
    STRATEGIES = {
        'value': {
            'name': '价值选股',
            'description': '低PE、低PB、高ROE',
            'conditions': {
                'pe_max': 15,
                'pb_max': 1.5,
                'roe_min': 15,
            }
        },
        'growth': {
            'name': '成长选股',
            'description': '高营收增长、高利润增长',
            'conditions': {
                'revenue_growth_min': 20,
                'profit_growth_min': 20,
            }
        },
        'quality': {
            'name': '质量选股',
            'description': '高毛利率、高净利率、高ROE',
            'conditions': {
                'gross_margin_min': 30,
                'net_margin_min': 10,
                'roe_min': 15,
            }
        },
        'undervalued': {
            'name': '低估值选股',
            'description': 'PB<2、流动性好',
            'conditions': {
                'pb_max': 2,
                'current_ratio_min': 1.2,
            }
        },
        'dividend': {
            'name': '高股息选股',
            'description': '高股息率、稳定分红',
            'conditions': {
                'dividend_yield_min': 3,
            }
        },
    }

    def __init__(self):
        self.stocks_data = None

    def load_stocks(self, data: pd.DataFrame):
        """加载股票数据"""
        self.stocks_data = data

    def screen_all(self, strategy: str = 'value', top_n: int = 10) -> List[Dict]:
        """
        全市场选股
        从所有股票中根据策略筛选
        """
        if self.stocks_data is None or self.stocks_data.empty:
            return []

        df = self.stocks_data.copy()
        conditions = self.STRATEGIES.get(strategy, {}).get('conditions', {})

        # 应用筛选条件
        if 'pe_max' in conditions:
            df = df[df['pe'] <= conditions['pe_max']]
        if 'pe_min' in conditions:
            df = df[df['pe'] >= conditions['pe_min']]
        if 'pb_max' in conditions:
            df = df[df['pb'] <= conditions['pb_max']]
        if 'roe_min' in conditions:
            df = df[df['roe'] >= conditions['roe_min']]
        if 'revenue_growth_min' in conditions:
            df = df[df['revenue_growth'] >= conditions['revenue_growth_min']]
        if 'profit_growth_min' in conditions:
            df = df[df['profit_growth'] >= conditions['profit_growth_min']]

        # 按得分排序
        df = self._calculate_score(df)

        return df.head(top_n).to_dict('records')

    def screen_by_sector(self, sector: str, strategy: str = 'value', top_n: int = 10) -> List[Dict]:
        """
        板块选股
        在特定板块中筛选
        """
        if self.stocks_data is None or self.stocks_data.empty:
            return []

        df = self.stocks_data.copy()

        # 按板块筛选（通过代码前缀）
        if sector == '主板':
            df = df[df['symbol'].str.startswith(('600', '000'))]
        elif sector == '创业板':
            df = df[df['symbol'].str.startswith('300')]
        elif sector == '科创板':
            df = df[df['symbol'].str.startswith('688')]
        elif sector == '北交所':
            df = df[df['symbol'].str.startswith('8')]

        # 应用策略筛选
        conditions = self.STRATEGIES.get(strategy, {}).get('conditions', {})
        if 'pe_max' in conditions:
            df = df[df['pe'] <= conditions['pe_max']]
        if 'pb_max' in conditions:
            df = df[df['pb'] <= conditions['pb_max']]
        if 'roe_min' in conditions:
            df = df[df['roe'] >= conditions['roe_min']]

        df = self._calculate_score(df)
        return df.head(top_n).to_dict('records')

    def screen_by_industry(self, industry: str, strategy: str = 'value', top_n: int = 10) -> List[Dict]:
        """
        行业选股
        在特定行业中筛选
        """
        if self.stocks_data is None or self.stocks_data.empty:
            return []

        df = self.stocks_data.copy()
        df = df[df['industry'] == industry]

        conditions = self.STRATEGIES.get(strategy, {}).get('conditions', {})
        if 'pe_max' in conditions:
            df = df[df['pe'] <= conditions['pe_max']]
        if 'roe_min' in conditions:
            df = df[df['roe'] >= conditions['roe_min']]

        df = self._calculate_score(df)
        return df.head(top_n).to_dict('records')

    def screen_custom(self, filters: Dict) -> List[Dict]:
        """
        自定义选股
        用户自定义筛选条件
        示例: {"pe_max": 20, "roe_min": 10, "industry": "银行"}
        """
        if self.stocks_data is None or self.stocks_data.empty:
            return []

        df = self.stocks_data.copy()

        # 应用自定义筛选条件
        if 'pe_max' in filters:
            df = df[df['pe'] <= filters['pe_max']]
        if 'pe_min' in filters:
            df = df[df['pe'] >= filters['pe_min']]
        if 'pb_max' in filters:
            df = df[df['pb'] <= filters['pb_max']]
        if 'pb_min' in filters:
            df = df[df['pb'] >= filters['pb_min']]
        if 'roe_min' in filters:
            df = df[df['roe'] >= filters['roe_min']]
        if 'industry' in filters:
            df = df[df['industry'] == filters['industry']]
        if 'sector' in filters:
            sector = filters['sector']
            if sector == '主板':
                df = df[df['symbol'].str.startswith(('600', '000'))]
            elif sector == '创业板':
                df = df[df['symbol'].str.startswith('300')]
            elif sector == '科创板':
                df = df[df['symbol'].str.startswith('688')]

        df = self._calculate_score(df)
        top_n = filters.get('top_n', 10)
        return df.head(top_n).to_dict('records')

    def _calculate_score(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算综合得分"""
        df = df.copy()
        df['score'] = 0

        # 估值因子
        if 'pe' in df.columns:
            df['score'] += (df['pe'] < 15).astype(int) * 2
            df['score'] += (df['pe'] < 10).astype(int) * 1
        if 'pb' in df.columns:
            df['score'] += (df['pb'] < 1.5).astype(int) * 2
            df['score'] += (df['pb'] < 1).astype(int) * 1

        # 盈利因子
        if 'roe' in df.columns:
            df['score'] += (df['roe'] > 15).astype(int) * 2
            df['score'] += (df['roe'] > 20).astype(int) * 1

        # 成长因子
        if 'revenue_growth' in df.columns:
            df['score'] += (df['revenue_growth'] > 20).astype(int) * 2
        if 'profit_growth' in df.columns:
            df['score'] += (df['profit_growth'] > 20).astype(int) * 2

        return df.sort_values('score', ascending=False)


# 全局实例
screener = StockScreener()
