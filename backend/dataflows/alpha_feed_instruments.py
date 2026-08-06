"""通过 Alpha Feed 枚举并获取全部 A 股标的元数据。

Alpha Feed 没有"列出全部标的"的接口：/v1/quotes?universes=CN_Stock 返回
403「Access mode 'universe' not available」，需要付费套餐。

但 A 股代码是固定 6 位数字、代码段公开且有限，所以"穷举代码段 + 批量查询
/v1/instruments"等价于全量拉取——存在的标的返回数据，不存在的被服务端
静默丢弃（已验证：000004.SZ、612345.SH 被丢弃，000021.SZ 正常返回）。

一次请求可带 1000 个代码，2 万个候选 = 20 次请求，因此这个方式不依赖
实时行情/K线额度，free 版也能跑完。
"""

from __future__ import annotations

import time
from typing import Callable, Dict, Iterator, List, Optional

from .alpha_feed_common import get_api_key

# 每次请求携带的代码数。已实测 1000 可用（batch=1000 返回 412 条，耗时 7.7s）。
DEFAULT_BATCH_SIZE = 1000

# 请求间隔（秒）。instruments 端点的限额未在文档中说明，保守留一点间隔；
# SDK 自身对 429 会做指数退避重试。
DEFAULT_DELAY = 1.0

# 板块定义：(板块代码, 板块名, 交易所, 起始数字, 结束数字)
# 起止均为闭区间，按 6 位数字比较。
BOARDS: List[tuple] = [
    # 深交所主板（2021 年中小板已并入主板，002/003/004 段一并归主板）
    ("sz_main", "深主板", "SZ", 0, 4999),
    # 创业板
    ("chinext", "创业板", "SZ", 300000, 302999),
    # 上交所主板（600/601/603/605 段，606-609 目前基本未启用但一并扫）
    ("sh_main", "沪主板", "SH", 600000, 609999),
    # 科创板（含 CDR 689 段）
    ("star", "科创板", "SH", 688000, 689999),
]

# 板块代码 -> 中文名，供 API 层复用
BOARD_NAMES: Dict[str, str] = {code: name for code, name, *_ in BOARDS}


def board_of(code: str, exchange: str) -> Optional[str]:
    """按代码段判断所属板块，返回板块代码（如 ``sh_main``）。

    Parameters
    ----------
    code : str
        6 位数字代码，如 ``000021``。
    exchange : str
        ``SZ`` 或 ``SH``。

    Returns
    -------
    str or None
        板块代码；不在任何已知代码段内时返回 None。
    """
    try:
        n = int(code)
    except (TypeError, ValueError):
        return None

    for board_code, _name, ex, lo, hi in BOARDS:
        if exchange == ex and lo <= n <= hi:
            return board_code
    return None


def iter_candidates() -> Iterator[str]:
    """按板块代码段生成全部候选标的代码（如 ``000021.SZ``）。

    科创板 688-689 段落在沪主板扫描区间 600000-609999 之外，两段互不重叠，
    因此直接顺序产出即可，无需去重。
    """
    for _board_code, _name, exchange, lo, hi in BOARDS:
        for n in range(lo, hi + 1):
            yield f"{n:06d}.{exchange}"


def count_candidates() -> int:
    """候选代码总数，用于进度显示。"""
    return sum(hi - lo + 1 for _c, _n, _e, lo, hi in BOARDS)


def _normalize(inst: Dict) -> Optional[Dict]:
    """把 Alpha Feed 的 instrument 响应压成入库用的扁平字典。

    返回 None 表示该条不是 A 股股票（例如代码段命中但 region 不是 CN），
    调用方应跳过。
    """
    symbol = inst.get("symbol")
    name = inst.get("name")
    if not symbol or not name:
        return None

    # 只收 A 股股票，挡掉可能混进来的其它 region / 非股票品种
    if inst.get("region") != "CN":
        return None

    exchange = inst.get("exchange") or ""
    code = inst.get("code") or symbol.split(".")[0]
    board = board_of(code, exchange)
    if board is None:
        return None

    ext = inst.get("ext") or {}

    # ST / *ST / 退市整理股在名称里有标记，抽成布尔位方便前端过滤
    compact = name.replace(" ", "").upper()
    is_st = compact.startswith("ST") or compact.startswith("*ST") or "退" in name

    return {
        "symbol": symbol,
        "code": code,
        # Alpha Feed 的部分名称带全角空格用于对齐（如 "万 科Ａ"），原样保留，
        # 搜索时另做归一化处理
        "name": name,
        "exchange": exchange,
        "board": board,
        "listing_date": ext.get("listing_date"),
        "total_shares": ext.get("total_shares"),
        "float_shares": ext.get("float_shares"),
        "tick_size": ext.get("tick_size"),
        "limit_up": ext.get("limit_up"),
        "limit_down": ext.get("limit_down"),
        "is_st": 1 if is_st else 0,
    }


def fetch_a_share_instruments(
    batch_size: int = DEFAULT_BATCH_SIZE,
    delay: float = DEFAULT_DELAY,
    progress: Optional[Callable[[int, int, int], None]] = None,
) -> List[Dict]:
    """枚举代码空间，拉取全部 A 股标的元数据。

    Parameters
    ----------
    batch_size : int
        每次请求携带的代码数。
    delay : float
        请求间隔秒数。
    progress : callable, optional
        回调 ``(已扫候选数, 候选总数, 已找到标的数)``，用于打印进度。

    Returns
    -------
    list of dict
        标的记录列表，字段见 :func:`_normalize`。
    """
    from alphafeed import AlphaFeed

    total = count_candidates()
    found: List[Dict] = []
    seen: set = set()
    scanned = 0

    with AlphaFeed(api_key=get_api_key()) as client:
        batch: List[str] = []
        for symbol in iter_candidates():
            batch.append(symbol)
            if len(batch) < batch_size:
                continue

            scanned += len(batch)
            for rec in _fetch_batch(client, batch):
                if rec["symbol"] not in seen:
                    seen.add(rec["symbol"])
                    found.append(rec)
            batch = []

            if progress:
                progress(scanned, total, len(found))
            if delay:
                time.sleep(delay)

        # 收尾：最后一批不足 batch_size
        if batch:
            scanned += len(batch)
            for rec in _fetch_batch(client, batch):
                if rec["symbol"] not in seen:
                    seen.add(rec["symbol"])
                    found.append(rec)
            if progress:
                progress(scanned, total, len(found))

    found.sort(key=lambda r: r["symbol"])
    return found


def _fetch_batch(client, symbols: List[str]) -> List[Dict]:
    """请求一批代码，返回归一化后的有效记录。

    单批失败不中断整体扫描——记录一条告警后跳过，避免一次网络抖动
    让 20 分钟的扫描白跑。
    """
    try:
        data = client.instruments.get(symbols)
    except Exception as e:
        print(f"  [警告] 批次 {symbols[0]}~{symbols[-1]} 请求失败，已跳过: {e}")
        return []

    if isinstance(data, dict):
        data = [data] if data else []

    out = []
    for inst in data:
        rec = _normalize(inst)
        if rec:
            out.append(rec)
    return out
