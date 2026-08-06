"""
行情数据 API
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from backend.database import db

router = APIRouter()


class MarketData(BaseModel):
    """行情数据"""
    symbol: str
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class WatchlistRequest(BaseModel):
    """自选股请求"""
    symbol: str
    name: str = ""


@router.get("/quote/{symbol}")
async def get_quote(symbol: str):
    """获取实时行情"""
    # TODO: 接入 Alpha Feed API
    return {
        "symbol": symbol,
        "price": 0.0,
        "change": 0.0,
        "change_percent": 0.0
    }


@router.get("/realtime")
async def get_realtime():
    """获取实时行情列表"""
    # 获取自选股列表
    watchlist = db.get_watchlist()
    return {"list": watchlist}


@router.get("/kline/{symbol}")
async def get_kline(
    symbol: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    period: str = "daily"
):
    """获取K线数据"""
    # TODO: 接入 Alpha Feed API
    return {"symbol": symbol, "kline": []}


@router.get("/indicators/{symbol}")
async def get_indicators(
    symbol: str,
    indicator: str,
    period: int = 14
):
    """获取技术指标"""
    # TODO: 接入 Alpha Feed API
    return {
        "symbol": symbol,
        "indicator": indicator,
        "values": []
    }


@router.get("/search")
async def search_stock(keyword: str):
    """搜索股票"""
    # TODO: 接入 Alpha Feed API
    return {"results": []}


# ==================== 自选股接口 ====================

@router.get("/watchlist")
async def get_watchlist():
    """获取自选股列表"""
    watchlist = db.get_watchlist()
    return {"list": watchlist}


@router.post("/watchlist")
async def add_watchlist(request: WatchlistRequest):
    """添加自选股"""
    success = db.add_watchlist(request.symbol, request.name)
    if success:
        return {"status": "success", "message": "添加成功"}
    return {"status": "error", "message": "添加失败或已存在"}


@router.delete("/watchlist/{symbol}")
async def remove_watchlist(symbol: str):
    """删除自选股"""
    success = db.remove_watchlist(symbol)
    if success:
        return {"status": "success", "message": "删除成功"}
    return {"status": "error", "message": "删除失败"}
