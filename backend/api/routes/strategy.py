"""
策略设计 API
- 策略列表：显示所有策略，支持添加/删除
- 策略详情
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List, Dict
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from backend.database import db

router = APIRouter()


class StrategyRequest(BaseModel):
    """策略请求"""
    name: str
    description: str = ""
    type: str = "technical"  # technical=技术策略, fundamental=基本面策略
    params: Dict = {}


# 默认策略（不可删除）
DEFAULT_STRATEGIES = [
    {
        "id": 1,
        "name": "MACD",
        "description": "MACD金叉买入，死叉卖出",
        "type": "technical",
        "params": {"fast": 12, "slow": 26, "signal": 9},
        "is_default": True
    },
    {
        "id": 2,
        "name": "RSI",
        "description": "RSI超卖买入，超买卖出",
        "type": "technical",
        "params": {"period": 14, "oversold": 30, "overbought": 70},
        "is_default": True
    },
    {
        "id": 3,
        "name": "BOLL",
        "description": "布林带突破策略",
        "type": "technical",
        "params": {"period": 20, "dev": 2},
        "is_default": True
    },
    {
        "id": 4,
        "name": "SMA_CROSS",
        "description": "均线交叉策略",
        "type": "technical",
        "params": {"short": 5, "long": 20},
        "is_default": True
    },
    {
        "id": 5,
        "name": "MULTI_FACTOR",
        "description": "多因子综合策略",
        "type": "technical",
        "params": {"buy_threshold": 7, "sell_threshold": 3},
        "is_default": True
    },
]


@router.get("/list")
async def get_strategies():
    """获取所有策略"""
    # 从数据库获取用户自定义策略
    custom_strategies = db.get_strategies()

    # 合并默认策略和自定义策略
    all_strategies = DEFAULT_STRATEGIES.copy()
    for s in custom_strategies:
        s["is_default"] = False
        all_strategies.append(s)

    return {"strategies": all_strategies}


@router.post("/add")
async def add_strategy(request: StrategyRequest):
    """添加自定义策略"""
    strategy_id = db.save_strategy({
        "name": request.name,
        "description": request.description,
        "type": request.type,
        "params": request.params
    })
    if strategy_id:
        return {"status": "success", "id": strategy_id, "message": "添加成功"}
    return {"status": "error", "message": "添加失败"}


@router.delete("/{strategy_id}")
async def delete_strategy(strategy_id: int):
    """删除策略（只能删除自定义策略）"""
    # 检查是否是默认策略
    for s in DEFAULT_STRATEGIES:
        if s["id"] == strategy_id:
            return {"status": "error", "message": "不能删除默认策略"}

    success = db.delete_strategy(strategy_id)
    if success:
        return {"status": "success", "message": "删除成功"}
    return {"status": "error", "message": "删除失败"}


@router.get("/{strategy_id}")
async def get_strategy(strategy_id: int):
    """获取策略详情"""
    # 先检查默认策略
    for s in DEFAULT_STRATEGIES:
        if s["id"] == strategy_id:
            return {"status": "success", "data": s}

    # 再检查自定义策略
    strategy = db.get_strategy_by_id(strategy_id)
    if strategy:
        strategy["is_default"] = False
        return {"status": "success", "data": strategy}

    return {"status": "error", "message": "策略不存在"}
