"""
FastAPI 后端主应用
股票量化交易平台

功能模块：
1. 工作台 - 持仓、自选股、大盘指数
2. 选股系统 - 自选股、板块选股
3. 策略设计 - 策略管理、回测、记录
4. 实时行情 - 后续添加
"""

import sys
import os

# 添加项目根目录到路径
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List

from backend.api.routes import market, screener, backtest, strategy, workspace

app = FastAPI(
    title="股票量化交易平台",
    description="基于 Alpha Feed 数据的量化选股+回测系统",
    version="2.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(workspace.router, prefix="/api/workspace", tags=["工作台"])
app.include_router(screener.router, prefix="/api/screener", tags=["选股系统"])
app.include_router(strategy.router, prefix="/api/strategy", tags=["策略设计"])
app.include_router(backtest.router, prefix="/api/backtest", tags=["回测"])
app.include_router(market.router, prefix="/api/market", tags=["行情"])


# ==================== 基础接口 ====================

@app.get("/")
async def root():
    return {"message": "股票量化交易平台 API v2.0"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


# ==================== 前端路由配置 ====================

@app.get("/api/route")
async def get_routes():
    """获取前端菜单路由"""
    return [
        # 选股系统
        {"id": 2, "path": "/Screener", "name": "Screener", "component": "Layout",
         "redirect": "/Screener/MyStocks", "meta": {"title": "选股系统", "icon": "el-icon-search"}, "sort": 1, "parentId": 0},
        {"id": 21, "path": "/Screener/MyStocks", "name": "MyStocks", "component": "MyStocks",
         "meta": {"title": "自选股", "icon": "el-icon-star-on"}, "sort": 1, "parentId": 2},
        {"id": 22, "path": "/Screener/SectorStocks", "name": "SectorStocks", "component": "SectorStocks",
         "meta": {"title": "板块选股", "icon": "el-icon-s-grid"}, "sort": 2, "parentId": 2},

        # 策略设计
        {"id": 3, "path": "/Strategy", "name": "Strategy", "component": "Layout",
         "redirect": "/Strategy/StrategyList", "meta": {"title": "策略设计", "icon": "el-icon-s-opportunity"}, "sort": 2, "parentId": 0},
        {"id": 31, "path": "/Strategy/StrategyList", "name": "StrategyList", "component": "StrategyList",
         "meta": {"title": "策略列表", "icon": "el-icon-s-management"}, "sort": 1, "parentId": 3},
        {"id": 32, "path": "/Strategy/RunBacktest", "name": "RunBacktest", "component": "RunBacktest",
         "meta": {"title": "策略回测", "icon": "el-icon-video-play"}, "sort": 2, "parentId": 3},
        {"id": 33, "path": "/Strategy/BacktestHistory", "name": "BacktestHistory", "component": "BacktestHistory",
         "meta": {"title": "回测记录", "icon": "el-icon-s-order"}, "sort": 3, "parentId": 3},

        # 实时行情（后续添加）
        {"id": 4, "path": "/Market", "name": "Market", "component": "Layout",
         "redirect": "/Market/Realtime", "meta": {"title": "实时行情", "icon": "el-icon-s-marketing"}, "sort": 3, "parentId": 0},
        {"id": 41, "path": "/Market/Realtime", "name": "Realtime", "component": "Realtime",
         "meta": {"title": "实时行情", "icon": "el-icon-s-platform"}, "sort": 1, "parentId": 4},
    ]


# ==================== 登录接口 ====================

class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/api/login")
async def login(param: LoginRequest):
    return {"access_token": "mock_token_123456", "token_type": "bearer"}


@app.get("/api/me")
async def get_user():
    return {"username": "Admin", "roles": ["admin"]}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
