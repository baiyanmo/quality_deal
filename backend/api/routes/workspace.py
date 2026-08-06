"""
工作台 API
- 持仓股票
- 自选股
- 上证/深证大盘指数
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from backend.database import db

router = APIRouter()


class HoldingStock(BaseModel):
    """持仓股票"""
    symbol: str
    name: str
    quantity: int
    cost_price: float
    current_price: float = 0


@router.get("/holdings")
async def get_holdings():
    """获取持仓股票"""
    # 从数据库获取持仓
    holdings = db.get_holdings()
    return {"list": holdings}


@router.get("/watchlist")
async def get_watchlist():
    """获取自选股"""
    watchlist = db.get_watchlist()
    return {"list": watchlist}


@router.get("/indices")
async def get_indices():
    """获取大盘指数"""
    indices = [
        {"symbol": "000001.SH", "name": "上证指数", "price": 0, "change": 0, "change_percent": 0},
        {"symbol": "399001.SZ", "name": "深证成指", "price": 0, "change": 0, "change_percent": 0},
        {"symbol": "399006.SZ", "name": "创业板指", "price": 0, "change": 0, "change_percent": 0},
    ]
    # TODO: 从 Alpha Feed 获取实时数据
    return {"list": indices}
