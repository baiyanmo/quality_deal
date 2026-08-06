"""
选股系统 API
- 搜索股票：按代码或中文名查本地 A 股库
- 板块选股：按交易所板块（沪主板/深主板/创业板/科创板）列出股票
- 自选股管理

说明：股票清单来自本地 stocks 表（由 sync_a_shares.py 从 Alpha Feed 同步）。
搜索和板块列表都不调用 Alpha Feed，避免消耗 free 版的行情额度
（实时快照 10 次/分·5 只/次，日K 10 次/分·1 只/次）。
"""

import os
import sys

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, List

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))))

from backend.database import db

router = APIRouter()


# URL 里用 ascii slug；库里 stocks.board 存的就是 slug，中文名只用于展示
BOARD_SLUGS = [
    ("sh_main", "沪主板"),
    ("sz_main", "深主板"),
    ("chinext", "创业板"),
    ("star", "科创板"),
]
SLUG_TO_NAME = dict(BOARD_SLUGS)


class AddStockRequest(BaseModel):
    """添加自选股请求"""
    symbol: str
    name: str = ""


class BatchAddRequest(BaseModel):
    """批量添加自选股请求"""
    stocks: List[Dict]


def _decorate(stock: Dict) -> Dict:
    """补上板块中文名，供前端直接展示。"""
    stock["board_name"] = SLUG_TO_NAME.get(stock.get("board"), "")
    return stock


# ==================== 搜索 ====================

@router.get("/search")
async def search_stocks(
    q: str = Query("", description="股票代码或名称关键词，如 000021 / 深科技 / 银行"),
    limit: int = Query(30, ge=1, le=200),
):
    """搜索股票（代码或中文名，支持模糊匹配）"""
    keyword = q.strip()
    if not keyword:
        return {"status": "success", "count": 0, "stocks": []}

    stocks = [_decorate(s) for s in db.search_stocks(keyword, limit=limit)]
    return {"status": "success", "count": len(stocks), "stocks": stocks}


@router.get("/stock/{symbol}")
async def get_stock_info(symbol: str):
    """
    查询单只股票。支持带后缀（000021.SZ）、纯代码（000021）和中文名（深科技）。
    命中多只时返回列表，交给前端选择。
    """
    keyword = symbol.strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="请输入股票代码或名称")

    # 先按完整代码精确查
    stock = db.get_stock_by_symbol(keyword.upper())
    if stock:
        _decorate(stock)
        return {"status": "success", "data": stock, "matches": [stock]}

    # 退回模糊搜索
    matches = [_decorate(m) for m in db.search_stocks(keyword, limit=30)]
    if not matches:
        raise HTTPException(status_code=404, detail=f"未找到「{keyword}」，请检查代码或名称")

    return {"status": "success", "data": matches[0], "matches": matches}


# ==================== 板块选股 ====================

@router.get("/sectors")
async def get_sectors():
    """获取板块列表（交易所板块，含各板块股票数）"""
    counts = db.get_board_counts()
    sectors = [
        {"code": slug, "name": name, "count": counts.get(slug, 0)}
        for slug, name in BOARD_SLUGS
    ]
    return {"sectors": sectors, "total": db.count_stocks()}


@router.get("/sector/{sector_code}/stocks")
async def get_sector_stocks(
    sector_code: str,
    limit: int = Query(2000, ge=1, le=5000),
    exclude_st: bool = Query(False, description="是否排除 ST 股"),
):
    """获取某板块的股票列表"""
    if sector_code not in SLUG_TO_NAME:
        valid = ", ".join(SLUG_TO_NAME)
        raise HTTPException(
            status_code=404,
            detail=f"未知板块「{sector_code}」，可用值：{valid}",
        )

    stocks = db.get_stocks_by_board(
        sector_code, include_st=not exclude_st, limit=limit
    )
    for s in stocks:
        _decorate(s)

    return {
        "sector": sector_code,
        "sector_name": SLUG_TO_NAME[sector_code],
        "count": len(stocks),
        "stocks": stocks,
    }


@router.get("/stats")
async def get_stats():
    """股票库统计"""
    counts = db.get_board_counts()
    return {
        "total": db.count_stocks(),
        "by_board": [
            {"code": slug, "name": name, "count": counts.get(slug, 0)}
            for slug, name in BOARD_SLUGS
        ],
    }


# ==================== 自选股管理 ====================

@router.get("/watchlist")
async def get_watchlist():
    """获取自选股列表"""
    watchlist = db.get_watchlist()
    # 补上板块等信息，方便前端展示
    for item in watchlist:
        info = db.get_stock_by_symbol(item.get("symbol", ""))
        if info:
            item["board"] = info.get("board")
            item["board_name"] = SLUG_TO_NAME.get(info.get("board"), "")
            item["is_st"] = info.get("is_st", 0)
            if not item.get("name"):
                item["name"] = info.get("name")
    return {"list": watchlist}


@router.post("/watchlist")
async def add_to_watchlist(request: AddStockRequest):
    """添加自选股"""
    symbol = request.symbol.strip().upper()
    if not symbol:
        raise HTTPException(status_code=400, detail="股票代码不能为空")

    # 名称以库里为准，避免前端传空或传错
    info = db.get_stock_by_symbol(symbol)
    name = (info or {}).get("name") or request.name

    if db.add_watchlist(symbol, name):
        return {"status": "success", "message": f"已添加 {name or symbol}"}
    return {"status": "exists", "message": f"{name or symbol} 已在自选股中"}


@router.delete("/watchlist/{symbol}")
async def remove_from_watchlist(symbol: str):
    """删除自选股"""
    if db.remove_watchlist(symbol.strip().upper()):
        return {"status": "success", "message": "已删除"}
    raise HTTPException(status_code=404, detail="该股票不在自选股中")


@router.post("/watchlist/batch")
async def batch_add_watchlist(request: BatchAddRequest):
    """批量添加自选股"""
    added, skipped = 0, 0
    for item in request.stocks:
        symbol = str(item.get("symbol", "")).strip().upper()
        if not symbol:
            continue
        info = db.get_stock_by_symbol(symbol)
        name = (info or {}).get("name") or item.get("name", "")
        if db.add_watchlist(symbol, name):
            added += 1
        else:
            skipped += 1

    msg = f"成功添加 {added} 只"
    if skipped:
        msg += f"，{skipped} 只已存在"
    return {"status": "success", "added": added, "skipped": skipped, "message": msg}
