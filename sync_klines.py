"""
把 A 股日K线拉到本地 SQLite,供全市场选股/回测使用。

为什么要缓存
------------
free 版日K接口:10 次/分、每次 1 只,batch 模式被套餐限制不可用
(报 "Access mode 'batch' not available")。全市场 5206 只 = 5206 次请求,
按 10/分 算约 8.7 小时。拉一次存下来,之后全市场选股、回测都走 SQLite,
零配额、瞬间完成。

可中断续传:进度记在 kline_sync 表,再跑一次自动跳过已完成的,
所以可以分几次拉完,不必一口气跑 9 小时。

用法
----
    # 先小批量验证(20 只,约 2 分钟)
    python sync_klines.py --limit 20

    # 按板块拉(科创板 612 只,约 1 小时)
    python sync_klines.py --board star

    # 全市场(约 8.7 小时,可随时 Ctrl+C,下次接着跑)
    python sync_klines.py

    # 只重试之前失败的
    python sync_klines.py --retry-failed
"""

import argparse
import io
import sys
import time
from datetime import datetime

# Windows 控制台默认 GBK,股票名和进度符号会 UnicodeEncodeError
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from alphafeed import AlphaFeed

from backend.database import db
from backend.dataflows.alpha_feed_instruments import BOARD_NAMES
from backend.dataflows.alpha_feed_common import get_api_key

# free 版:日K 10 次/分。留一点余量,按 9 次/分发请求。
DEFAULT_RATE_PER_MIN = 9
# 每只股票拉多少根日K。800 根约 3.2 年,够 SMA200 预热 + 多年回测,
# 又不会让库涨得太大(5206 × 800 ≈ 420 万行,约 300MB)。
DEFAULT_BARS = 800


def fetch_one(client, symbol: str, bars: int):
    """拉单只股票的日K,返回 (rows, error)。"""
    try:
        data = client.klines.get(symbol, period='1d', count=bars, adjust='forward')
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"

    if not data:
        return None, "空响应"

    # 免费版返回列式结构: {'timestamp': [...], 'open': [...], ...}
    ts = data.get('timestamp') or []
    if not ts:
        return None, "无 timestamp"

    def col(name):
        return data.get(name) or [None] * len(ts)

    opens, highs, lows, closes = col('open'), col('high'), col('low'), col('close')
    vols, amts = col('volume'), col('amount')

    rows = []
    for i, t in enumerate(ts):
        rows.append({
            'trade_date': datetime.fromtimestamp(t / 1000).strftime('%Y-%m-%d'),
            'open': opens[i],
            'high': highs[i],
            'low': lows[i],
            'close': closes[i],
            'volume': vols[i],
            'amount': amts[i],
        })
    return rows, None


def main():
    ap = argparse.ArgumentParser(description='同步 A 股日K线到本地库')
    ap.add_argument('--board', choices=list(BOARD_NAMES), help='只拉某个板块')
    ap.add_argument('--limit', type=int, help='只拉前 N 只(用于快速验证)')
    ap.add_argument('--bars', type=int, default=DEFAULT_BARS, help=f'每只拉多少根日K(默认 {DEFAULT_BARS})')
    ap.add_argument('--rate', type=int, default=DEFAULT_RATE_PER_MIN, help=f'每分钟请求数(默认 {DEFAULT_RATE_PER_MIN},free 版上限 10)')
    ap.add_argument('--exclude-st', action='store_true', help='跳过 ST 股')
    ap.add_argument('--retry-failed', action='store_true', help='只重试之前失败的')
    ap.add_argument('--refresh', action='store_true', help='忽略已同步记录,全部重拉')
    args = ap.parse_args()

    # 1. 确定要拉哪些
    if args.retry_failed:
        targets = db.get_failed_symbols()
        print(f"重试之前失败的 {len(targets)} 只")
    else:
        if args.board:
            stocks = db.get_stocks_by_board(args.board, include_st=not args.exclude_st)
        else:
            stocks = db.get_all_stocks(include_st=not args.exclude_st)
        targets = [s['symbol'] for s in stocks]

        if not args.refresh:
            done = db.get_synced_symbols()
            before = len(targets)
            targets = [s for s in targets if s not in done]
            if before != len(targets):
                print(f"跳过已同步 {before - len(targets)} 只")

    if args.limit:
        targets = targets[:args.limit]

    if not targets:
        print("没有需要同步的股票。")
        cov = db.kline_coverage()
        print(f"当前缓存:{cov['symbols']} 只 / {cov['bars']} 根 / {cov['first_date']} ~ {cov['last_date']}")
        return

    interval = 60.0 / max(1, args.rate)
    eta_min = len(targets) * interval / 60
    scope = BOARD_NAMES.get(args.board, '全市场') if not args.retry_failed else '重试'
    print(f"范围:{scope}  待拉 {len(targets)} 只  每只 {args.bars} 根")
    print(f"限速 {args.rate}/分  预计 {eta_min:.0f} 分钟 ({eta_min/60:.1f} 小时)")
    print("可随时 Ctrl+C 中断,进度已存库,下次自动续传\n")

    client = AlphaFeed(api_key=get_api_key())

    ok = failed = total_bars = 0
    started = time.time()

    try:
        for i, symbol in enumerate(targets, 1):
            t0 = time.time()
            rows, err = fetch_one(client, symbol, args.bars)

            if err:
                failed += 1
                db.mark_kline_sync(symbol, 0, None, None, status='failed', message=err)
                print(f"[{i}/{len(targets)}] {symbol} 失败: {err}")
            else:
                n = db.save_klines(symbol, rows)
                total_bars += n
                ok += 1
                db.mark_kline_sync(symbol, n, rows[0]['trade_date'], rows[-1]['trade_date'])
                if i % 10 == 0 or i == len(targets):
                    elapsed = (time.time() - started) / 60
                    remain = (len(targets) - i) * interval / 60
                    print(f"[{i}/{len(targets)}] {symbol} {n} 根 | "
                          f"成功 {ok} 失败 {failed} | 已用 {elapsed:.1f}分 剩余约 {remain:.0f}分")

            # 限速:补齐到 interval
            if i < len(targets):
                sleep = interval - (time.time() - t0)
                if sleep > 0:
                    time.sleep(sleep)

    except KeyboardInterrupt:
        print("\n已中断。进度已保存,重新运行本脚本会自动续传。")

    cov = db.kline_coverage()
    print(f"\n本次:成功 {ok} 失败 {failed} 新增/更新 {total_bars} 根")
    print(f"缓存总计:{cov['symbols']} 只 / {cov['bars']} 根 / {cov['first_date']} ~ {cov['last_date']}")
    if cov['failed']:
        print(f"失败 {cov['failed']} 只,可用 --retry-failed 重试")


if __name__ == '__main__':
    main()
