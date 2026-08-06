# -*- coding: utf-8 -*-
"""
全量同步 A 股标的到本地数据库。

数据源：Alpha Feed /v1/instruments
原理：A 股代码是固定 6 位数字且代码段公开，穷举候选批量查询，
      不存在的代码会被接口静默丢弃 —— 所以枚举等于全量，不是抽样。

用法：
    python sync_a_shares.py

只需跑一次，之后新股上市或改名时再跑。
"""

import io
import os
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.database import db
from backend.dataflows.alpha_feed_instruments import (
    fetch_a_share_instruments,
    BOARDS,
    BOARD_NAMES,
)


def main():
    print("=" * 60)
    print("全量同步 A 股标的")
    print("=" * 60)

    started = time.time()

    def progress(done, total, got):
        pct = done * 100 // total
        print(f"  [{pct:3d}%] 已探测 {done:6d}/{total} 个候选代码，命中 {got:5d} 只", flush=True)

    stocks = fetch_a_share_instruments(progress=progress)

    elapsed = time.time() - started
    print(f"\n拉取完成：{len(stocks)} 只，耗时 {elapsed:.0f}s")

    if not stocks:
        print("没有拉到任何数据，中止（不清库）")
        return 1

    print("\n写入数据库...")
    saved = db.replace_stocks(stocks)
    print(f"  已写入 {saved} 只（旧数据已清空）")

    # ---- 校验 ----
    print("\n" + "=" * 60)
    print("板块分布")
    print("=" * 60)
    counts = db.get_board_counts()
    for board_code, board_name, *_ in BOARDS:
        print(f"  {board_name:6s} {counts.get(board_code, 0):5d} 只")
    total = db.count_stocks()
    print(f"  {'合计':6s} {total:5d} 只")

    st_count = sum(1 for s in stocks if s.get("is_st"))
    print(f"\n  其中 ST/*ST：{st_count} 只")

    print("\n" + "=" * 60)
    print("搜索自检")
    print("=" * 60)
    for kw in ["深科技", "000021", "21", "茅台", "银行", "宁德"]:
        hits = db.search_stocks(kw, limit=3)
        head = "、".join(f"{h['symbol']} {h['name']}" for h in hits[:3])
        print(f"  {kw:8s} -> {len(hits)} 条  {head}")

    print("\n完成。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
