"""
回测 API
- 策略回测：选择策略、时间段、股票来源
- 回测记录：查看历史回测
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from backend.database import db

router = APIRouter()


class BacktestRequest(BaseModel):
    """回测请求"""
    strategy: str  # 策略名称
    start_date: str  # 开始日期
    end_date: str  # 结束日期
    stock_source: str = "watchlist"  # watchlist=自选股, sector=板块股票, all=全A股, custom=指定
    sector: Optional[str] = None  # 板块代码（当stock_source=sector时）
    symbols: Optional[List[str]] = None  # 指定股票列表
    initial_capital: float = 100000  # 初始资金
    max_stocks: int = 5  # 最多回测多少只（免费版日K限 10 次/分，每次 1 只）
    exclude_st: bool = True  # 板块/全A股来源时是否排除 ST


class BacktestResponse(BaseModel):
    """回测响应"""
    id: int
    symbol: str
    strategy: str
    start_date: str
    end_date: str
    initial_capital: float
    final_value: float
    total_return: float
    benchmark_return: float
    alpha: float
    max_drawdown: float
    sharpe_ratio: float
    num_trades: int
    win_rate: float


@router.get("/strategies")
async def get_backtest_strategies():
    """获取可用回测策略"""
    from backend.api.routes.strategy import DEFAULT_STRATEGIES
    return {"strategies": DEFAULT_STRATEGIES}


def _resolve_symbols(request: BacktestRequest) -> tuple:
    """确定要回测哪些股票，返回 (symbols, 来源说明)。

    股票清单一律来自本地 stocks 表（sync_a_shares.py 同步），不调用 Alpha Feed，
    免费版的行情额度全部留给日K。
    """
    # 指定股票优先：前端带 ?symbol= 进来时走这条
    if request.symbols:
        return [s.strip().upper() for s in request.symbols if s.strip()], "指定股票"

    source = request.stock_source

    if source == "watchlist":
        return [s["symbol"] for s in db.get_watchlist()], "自选股"

    if source == "sector":
        if not request.sector:
            return [], "板块"
        stocks = db.get_stocks_by_board(
            request.sector,
            include_st=not request.exclude_st,
        )
        return [s["symbol"] for s in stocks], f"板块 {request.sector}"

    if source == "all":
        stocks = db.get_all_stocks(include_st=not request.exclude_st)
        return [s["symbol"] for s in stocks], "全A股"

    return [], source


@router.post("/run")
async def run_backtest(request: BacktestRequest):
    """运行回测"""
    try:
        symbols, source_label = _resolve_symbols(request)

        if not symbols:
            if request.stock_source == "watchlist":
                msg = "自选股是空的，请先到「选股系统 - 自选股」添加股票"
            elif request.stock_source == "sector" and not request.sector:
                msg = "请选择板块"
            elif request.stock_source == "all":
                msg = "本地股票库是空的，请先运行 sync_a_shares.py 同步 A 股清单"
            else:
                msg = f"没有可回测的股票（来源：{source_label}）"
            return {"status": "error", "message": msg}

        # 免费版日K限 10 次/分、每次 1 只，一只股票一次请求，所以必须限量。
        max_stocks = max(1, min(request.max_stocks, 10))
        selected = symbols[:max_stocks]
        capital_each = request.initial_capital / len(selected)

        # 对每只股票运行回测
        results = []
        errors = []
        for symbol in selected:
            try:
                from backend.backtest import BacktestEngine

                engine = BacktestEngine(
                    symbol=symbol,
                    start_date=request.start_date,
                    end_date=request.end_date,
                    initial_capital=capital_each,
                    strategy=request.strategy
                )

                engine.fetch_data()
                engine.calculate_indicators()
                engine.generate_signals()
                backtest_result = engine.run_backtest()

                # 保存到数据库
                save_data = {
                    "symbol": backtest_result["symbol"],
                    "strategy": request.strategy,
                    "start_date": request.start_date,
                    "end_date": request.end_date,
                    "initial_capital": engine.initial_capital,
                    "final_value": round(backtest_result["final_value"], 2),
                    "total_return": round(backtest_result["total_return"], 4),
                    "benchmark_return": round(backtest_result["benchmark_return"], 4),
                    "alpha": round(backtest_result["alpha"], 4),
                    "max_drawdown": round(backtest_result["max_drawdown"], 4),
                    "sharpe_ratio": round(backtest_result["sharpe_ratio"], 2),
                    "num_trades": backtest_result["num_trades"],
                    "win_rate": round(backtest_result["win_rate"], 4),
                }
                backtest_id = db.save_backtest(save_data)
                save_data["id"] = backtest_id
                results.append(save_data)

            except Exception as e:
                # 不再静默 continue：否则前端只看到 count=0，完全不知道原因
                print(f"回测 {symbol} 失败: {e}")
                errors.append({"symbol": symbol, "message": str(e)})

        if not results:
            detail = "；".join(f"{e['symbol']}: {e['message']}" for e in errors[:3])
            return {
                "status": "error",
                "message": f"全部 {len(selected)} 只股票回测失败。{detail}" if detail else "没有产生回测结果",
                "count": 0,
                "results": [],
                "errors": errors,
            }

        return {
            "status": "success",
            "count": len(results),
            "total_candidates": len(symbols),
            "results": results,
            "errors": errors,
        }

    except Exception as e:
        return {"status": "error", "message": str(e)}


@router.get("/history")
async def get_backtest_history():
    """获取回测历史记录"""
    results = db.get_backtest_list()
    return {"list": results}


@router.get("/list")
async def get_backtest_list():
    """回测记录（/history 的别名，前端有页面调的是这个路径）"""
    return {"list": db.get_backtest_list()}


@router.get("/detail/{backtest_id}")
async def get_backtest_detail(backtest_id: int):
    """获取回测详情"""
    result = db.get_backtest_by_id(backtest_id)
    if result:
        return {"status": "success", "data": result}
    return {"status": "error", "message": "回测记录不存在"}


@router.delete("/{backtest_id}")
async def delete_backtest(backtest_id: int):
    """删除回测记录"""
    success = db.delete_backtest(backtest_id)
    if success:
        return {"status": "success", "message": "删除成功"}
    return {"status": "error", "message": "删除失败"}
