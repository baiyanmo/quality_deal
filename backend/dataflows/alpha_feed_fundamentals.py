"""
Alpha Feed 基本面数据
获取公司财务数据，用于选股
"""

import json
from typing import Dict, List, Optional
import pandas as pd

from .alpha_feed_common import get_api_key


def get_fundamentals(symbol: str) -> Dict:
    """
    获取公司基本面数据

    Args:
        symbol: 股票代码，如 000001.SZ

    Returns:
        包含 PE, PB, ROE 等指标的字典
    """
    try:
        from alphafeed import AlphaFeed

        client = AlphaFeed(api_key=get_api_key())

        # 获取股票基本信息
        instrument = client.instruments.get(symbol)

        if not instrument:
            return _get_default_fundamentals(symbol)

        # 获取K线数据计算一些指标
        try:
            klines = client.klines.get(symbol, to_dataframe=True)
            if not klines.empty:
                latest = klines.iloc[-1]
                price = float(latest.get('close', 0))
            else:
                price = 0
        except:
            price = 0

        # 构造基本面数据
        # 注意：Alpha Feed SDK 可能不直接提供 PE/PB/ROE，需要从其他接口获取
        fundamentals = {
            "symbol": symbol,
            "name": instrument.get("name", ""),
            "industry": instrument.get("ext", {}).get("type", ""),
            "pe": 0,  # 需要从财务数据获取
            "pb": 0,  # 需要从财务数据获取
            "roe": 0,  # 需要从财务数据获取
            "revenue_growth": 0,
            "profit_growth": 0,
            "dividend_yield": 0,
            "market_cap": 0,
            "price": price,
            "listing_date": instrument.get("ext", {}).get("listing_date", ""),
            "total_shares": instrument.get("ext", {}).get("total_shares", 0),
        }

        return fundamentals

    except Exception as e:
        print(f"获取 {symbol} 基本面数据失败: {e}")
        return _get_default_fundamentals(symbol)


def _get_default_fundamentals(symbol: str) -> Dict:
    """返回默认基本面数据"""
    return {
        "symbol": symbol,
        "name": "",
        "industry": "",
        "pe": 0,
        "pb": 0,
        "roe": 0,
        "revenue_growth": 0,
        "profit_growth": 0,
        "dividend_yield": 0,
        "market_cap": 0,
        "price": 0,
    }


def get_stock_list() -> List[str]:
    """
    获取 A 股股票列表

    Returns:
        股票代码列表
    """
    # 常见 A 股股票列表
    common_stocks = [
        "000001.SZ",  # 平安银行
        "000002.SZ",  # 万科A
        "000333.SZ",  # 美的集团
        "000651.SZ",  # 格力电器
        "000858.SZ",  # 五粮液
        "002415.SZ",  # 海康威视
        "600000.SH",  # 浦发银行
        "600036.SH",  # 招商银行
        "600519.SH",  # 贵州茅台
        "601318.SH",  # 中国平安
        "601398.SH",  # 工商银行
        "601857.SH",  # 中国石油
    ]
    return common_stocks


def get_sector_stocks(sector: str) -> List[str]:
    """
    获取板块股票列表

    Args:
        sector: 板块名称，如 '主板', '创业板', '科创板'

    Returns:
        股票代码列表
    """
    all_stocks = get_stock_list()

    if sector == "主板":
        return [s for s in all_stocks if s.startswith(("000", "600"))]
    elif sector == "创业板":
        return [s for s in all_stocks if s.startswith("300")]
    elif sector == "科创板":
        return [s for s in all_stocks if s.startswith("688")]
    else:
        return all_stocks
