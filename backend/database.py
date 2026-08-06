"""
SQLite 数据库模块
存储回测结果、策略配置等数据
"""

import sqlite3
import json
import os
from datetime import datetime
from typing import Optional, List, Dict
from contextlib import contextmanager

# 数据库路径
DB_DIR = os.path.join(os.path.dirname(__file__), 'data')
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, 'stock_quant.db')


def normalize_text(s: Optional[str]) -> str:
    """归一化文本，供搜索匹配用。

    Alpha Feed 的股票名称用空格和全角字符对齐，例如 ``万 科Ａ``、``五 粮 液``、
    ``TCL科技``。直接 ``LIKE '%万科%'`` 匹配不到 ``万 科Ａ``，所以入库时额外
    存一列归一化值：去掉所有空白（含全角空格 U+3000）、全角字母数字转半角、
    统一大写。

    >>> normalize_text("万 科Ａ")
    '万科A'
    >>> normalize_text("五 粮 液")
    '五粮液'
    """
    if not s:
        return ''
    out = []
    for ch in s:
        o = ord(ch)
        # 全角空格
        if o == 0x3000:
            continue
        if ch.isspace():
            continue
        # 全角 ！(U+FF01) ~ ～(U+FF5E) 映射到半角 !(0x21) ~ ~(0x7E)
        if 0xFF01 <= o <= 0xFF5E:
            out.append(chr(o - 0xFEE0))
        else:
            out.append(ch)
    return ''.join(out).upper()


class Database:
    """SQLite 数据库管理"""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """初始化数据库表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 回测结果表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS backtest_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    initial_capital REAL NOT NULL,
                    final_value REAL,
                    total_return REAL,
                    benchmark_return REAL,
                    alpha REAL,
                    max_drawdown REAL,
                    sharpe_ratio REAL,
                    num_trades INTEGER,
                    win_rate REAL,
                    params TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 策略配置表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS strategies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    indicators TEXT,
                    params TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 股票自选表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS watchlist (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT UNIQUE NOT NULL,
                    name TEXT,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # 持仓表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT UNIQUE NOT NULL,
                    name TEXT,
                    quantity INTEGER NOT NULL,
                    cost_price REAL NOT NULL,
                    current_price REAL DEFAULT 0,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # A 股标的表
            # 旧版本存的是美股（来自 alphavantage），字段也不同；检测到旧结构就重建
            cursor.execute("PRAGMA table_info(stocks)")
            existing_cols = {row[1] for row in cursor.fetchall()}
            if existing_cols and not {'board', 'name_norm'} <= existing_cols:
                cursor.execute('DROP TABLE stocks')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS stocks (
                    symbol TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    name TEXT NOT NULL,
                    name_norm TEXT NOT NULL,
                    exchange TEXT,
                    board TEXT,
                    listing_date TEXT,
                    total_shares REAL,
                    float_shares REAL,
                    tick_size REAL,
                    limit_up REAL,
                    limit_down REAL,
                    is_st INTEGER DEFAULT 0,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_stocks_name ON stocks(name_norm)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_stocks_code ON stocks(code)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_stocks_board ON stocks(board)')

            # 日K线缓存表
            # free 版日K限 10 次/分、每次 1 只、batch 不可用，全市场拉一遍约 8.7 小时。
            # 所以拉到本地存一次，之后全市场选股/回测都走 SQLite，零配额、瞬间完成。
            # trade_date 用 'YYYY-MM-DD'，主键 (symbol, trade_date) 保证重复拉取幂等。
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS klines (
                    symbol TEXT NOT NULL,
                    trade_date TEXT NOT NULL,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume REAL,
                    amount REAL,
                    PRIMARY KEY (symbol, trade_date)
                )
            ''')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_klines_date ON klines(trade_date)')

            # 同步进度表：全市场拉取要跑几小时，必须可中断续传
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS kline_sync (
                    symbol TEXT PRIMARY KEY,
                    bars INTEGER DEFAULT 0,
                    first_date TEXT,
                    last_date TEXT,
                    status TEXT DEFAULT 'ok',
                    message TEXT,
                    synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            conn.commit()

    @contextmanager
    def get_connection(self):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # ==================== 回测结果 ====================

    def save_backtest(self, result: Dict) -> int:
        """保存回测结果，返回 ID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO backtest_results
                (symbol, strategy, start_date, end_date, initial_capital,
                 final_value, total_return, benchmark_return, alpha,
                 max_drawdown, sharpe_ratio, num_trades, win_rate, params)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                result.get('symbol'),
                result.get('strategy', 'MULTI_FACTOR'),
                result.get('start_date'),
                result.get('end_date'),
                result.get('initial_capital', 100000),
                result.get('final_value'),
                result.get('total_return'),
                result.get('benchmark_return'),
                result.get('alpha'),
                result.get('max_drawdown'),
                result.get('sharpe_ratio'),
                result.get('num_trades'),
                result.get('win_rate'),
                json.dumps(result.get('params', {}))
            ))
            conn.commit()
            return cursor.lastrowid

    def get_backtest_list(self, limit: int = 50) -> List[Dict]:
        """获取回测结果列表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM backtest_results
                ORDER BY created_at DESC
                LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def get_backtest_by_id(self, backtest_id: int) -> Optional[Dict]:
        """根据 ID 获取回测结果"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM backtest_results WHERE id = ?', (backtest_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_backtest(self, backtest_id: int) -> bool:
        """删除回测结果"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM backtest_results WHERE id = ?', (backtest_id,))
            conn.commit()
            return cursor.rowcount > 0

    # ==================== 策略配置 ====================

    def save_strategy(self, strategy: Dict) -> int:
        """保存策略配置"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO strategies (name, description, indicators, params)
                VALUES (?, ?, ?, ?)
            ''', (
                strategy.get('name'),
                strategy.get('description'),
                json.dumps(strategy.get('indicators', [])),
                json.dumps(strategy.get('params', {}))
            ))
            conn.commit()
            return cursor.lastrowid

    def get_strategy_list(self) -> List[Dict]:
        """获取所有策略"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM strategies')
            return [dict(row) for row in cursor.fetchall()]

    def get_strategies(self) -> List[Dict]:
        """获取自定义策略"""
        return self.get_strategy_list()

    def get_strategy_by_id(self, strategy_id: int) -> Optional[Dict]:
        """根据 ID 获取策略"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM strategies WHERE id = ?', (strategy_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_strategy(self, strategy_id: int) -> bool:
        """删除策略"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM strategies WHERE id = ?', (strategy_id,))
            conn.commit()
            return cursor.rowcount > 0

    # ==================== 自选股 ====================

    def add_watchlist(self, symbol: str, name: str = '') -> bool:
        """添加自选股"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR IGNORE INTO watchlist (symbol, name) VALUES (?, ?)
                ''', (symbol, name))
                conn.commit()
                return cursor.rowcount > 0
        except Exception:
            return False

    def get_watchlist(self) -> List[Dict]:
        """获取自选股列表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM watchlist ORDER BY added_at DESC')
            return [dict(row) for row in cursor.fetchall()]

    def remove_watchlist(self, symbol: str) -> bool:
        """删除自选股"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM watchlist WHERE symbol = ?', (symbol,))
            conn.commit()
            return cursor.rowcount > 0

    # ==================== 持仓 ====================

    def add_holding(self, symbol: str, name: str, quantity: int, cost_price: float) -> bool:
        """添加持仓"""
        try:
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT OR REPLACE INTO holdings (symbol, name, quantity, cost_price)
                    VALUES (?, ?, ?, ?)
                ''', (symbol, name, quantity, cost_price))
                conn.commit()
                return True
        except Exception:
            return False

    def get_holdings(self) -> List[Dict]:
        """获取持仓列表"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM holdings ORDER BY added_at DESC')
            return [dict(row) for row in cursor.fetchall()]

    def update_holding_price(self, symbol: str, current_price: float) -> bool:
        """更新持仓现价"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE holdings SET current_price = ? WHERE symbol = ?', (current_price, symbol))
            conn.commit()
            return cursor.rowcount > 0

    def remove_holding(self, symbol: str) -> bool:
        """删除持仓"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM holdings WHERE symbol = ?', (symbol,))
            conn.commit()
            return cursor.rowcount > 0

    # ==================== A 股标的 ====================

    def replace_stocks(self, stocks: List[Dict]) -> int:
        """用给定列表整体替换标的表。

        整体替换而不是增量更新：全量枚举的结果就是完整快照，退市股应当消失。
        清空和写入在同一事务里，拉取失败时调用方不应调用本方法（见
        sync_a_shares.py 的空结果保护）。
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM stocks')
            rows = [
                (
                    s.get('symbol'),
                    s.get('code'),
                    s.get('name'),
                    normalize_text(s.get('name')),
                    s.get('exchange'),
                    s.get('board'),
                    s.get('listing_date'),
                    s.get('total_shares'),
                    s.get('float_shares'),
                    s.get('tick_size'),
                    s.get('limit_up'),
                    s.get('limit_down'),
                    1 if s.get('is_st') else 0,
                )
                for s in stocks
            ]
            cursor.executemany('''
                INSERT INTO stocks
                (symbol, code, name, name_norm, exchange, board, listing_date,
                 total_shares, float_shares, tick_size, limit_up, limit_down,
                 is_st, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', rows)
            conn.commit()
            return len(rows)

    def count_stocks(self) -> int:
        """标的总数"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM stocks')
            return cursor.fetchone()[0]

    def get_board_counts(self) -> Dict[str, int]:
        """各板块标的数，形如 ``{'sh_main': 1712, ...}``"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT board, COUNT(*) FROM stocks GROUP BY board')
            return {row[0]: row[1] for row in cursor.fetchall()}

    def get_stocks_by_board(
        self,
        board: str,
        include_st: bool = True,
        limit: Optional[int] = None,
    ) -> List[Dict]:
        """取某板块的标的，按代码排序。"""
        sql = 'SELECT * FROM stocks WHERE board = ?'
        params: list = [board]
        if not include_st:
            sql += ' AND is_st = 0'
        sql += ' ORDER BY symbol'
        if limit:
            sql += ' LIMIT ?'
            params.append(limit)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_all_stocks(
        self,
        include_st: bool = True,
        limit: Optional[int] = None,
    ) -> List[Dict]:
        """取全部 A 股标的，按代码排序。"""
        sql = 'SELECT * FROM stocks'
        params: list = []
        if not include_st:
            sql += ' WHERE is_st = 0'
        sql += ' ORDER BY symbol'
        if limit:
            sql += ' LIMIT ?'
            params.append(limit)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_stock_by_symbol(self, symbol: str) -> Optional[Dict]:
        """按完整代码（``000021.SZ``）取标的。"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM stocks WHERE symbol = ?', (symbol.upper(),))
            row = cursor.fetchone()
            return dict(row) if row else None

    def search_stocks(self, keyword: str, limit: int = 50) -> List[Dict]:
        """按代码或名称搜索标的，精确匹配优先。

        代码支持带不带后缀（``000021`` / ``000021.SZ``）和前缀片段（``0000``）；
        名称匹配走归一化列，所以 ``万科A`` 能命中 Alpha Feed 里的 ``万 科Ａ``。
        """
        kw = (keyword or '').strip()
        if not kw:
            return []

        kw_upper = kw.upper()
        kw_norm = normalize_text(kw)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT *,
                    CASE
                        WHEN symbol = :upper                 THEN 0
                        WHEN code = :norm                    THEN 1
                        WHEN name_norm = :norm               THEN 2
                        WHEN code LIKE :norm || '%'          THEN 3
                        WHEN name_norm LIKE :norm || '%'     THEN 4
                        ELSE 5
                    END AS match_rank
                FROM stocks
                WHERE symbol = :upper
                   OR code LIKE '%' || :norm || '%'
                   OR name_norm LIKE '%' || :norm || '%'
                ORDER BY match_rank, symbol
                LIMIT :limit
            ''', {'upper': kw_upper, 'norm': kw_norm, 'limit': limit})
            return [dict(row) for row in cursor.fetchall()]

    # ==================== 日K线缓存 ====================

    def save_klines(self, symbol: str, rows: List[Dict]) -> int:
        """写入某只股票的日K线，按 (symbol, trade_date) 覆盖式写入。

        rows 每项需含 trade_date/open/high/low/close/volume/amount。
        用 INSERT OR REPLACE，所以重复拉取同一只股票是幂等的，
        中断续传或增量更新都不会产生重复行。
        """
        if not rows:
            return 0
        payload = [
            (
                symbol.upper(),
                r['trade_date'],
                r.get('open'),
                r.get('high'),
                r.get('low'),
                r.get('close'),
                r.get('volume'),
                r.get('amount'),
            )
            for r in rows
        ]
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany('''
                INSERT OR REPLACE INTO klines
                    (symbol, trade_date, open, high, low, close, volume, amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', payload)
            conn.commit()
            return len(payload)

    def get_klines(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[Dict]:
        """取某只股票的日K线，按日期升序。日期为 'YYYY-MM-DD' 字符串比较。"""
        sql = 'SELECT * FROM klines WHERE symbol = ?'
        params: list = [symbol.upper()]
        if start_date:
            sql += ' AND trade_date >= ?'
            params.append(start_date)
        if end_date:
            sql += ' AND trade_date <= ?'
            params.append(end_date)
        sql += ' ORDER BY trade_date'

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]

    def mark_kline_sync(
        self,
        symbol: str,
        bars: int = 0,
        first_date: Optional[str] = None,
        last_date: Optional[str] = None,
        status: str = 'ok',
        message: str = '',
    ) -> None:
        """记录某只股票的拉取结果，供断点续传和失败排查。"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO kline_sync
                    (symbol, bars, first_date, last_date, status, message, synced_at)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (symbol.upper(), bars, first_date, last_date, status, message))
            conn.commit()

    def get_synced_symbols(self, only_ok: bool = True) -> set:
        """已拉取过的股票代码集合，用于跳过已完成的部分。"""
        sql = 'SELECT symbol FROM kline_sync'
        if only_ok:
            sql += " WHERE status = 'ok'"
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql)
            return {row[0] for row in cursor.fetchall()}

    def get_failed_symbols(self) -> List[str]:
        """拉取失败的股票代码，供 --retry-failed 重试。"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT symbol FROM kline_sync WHERE status != 'ok' ORDER BY symbol")
            return [row[0] for row in cursor.fetchall()]

    def kline_coverage(self) -> Dict:
        """缓存概况：多少只股票、多少根K线、日期范围、失败多少只。"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(DISTINCT symbol), COUNT(*), MIN(trade_date), MAX(trade_date) FROM klines')
            symbols, bars, first_date, last_date = cursor.fetchone()
            cursor.execute("SELECT COUNT(*) FROM kline_sync WHERE status != 'ok'")
            failed = cursor.fetchone()[0]
            return {
                'symbols': symbols or 0,
                'bars': bars or 0,
                'first_date': first_date,
                'last_date': last_date,
                'failed': failed,
            }

    def symbols_with_klines(self, min_bars: int = 1) -> List[str]:
        """有足够K线数据的股票代码，供全市场选股遍历。"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT symbol FROM klines
                GROUP BY symbol HAVING COUNT(*) >= ?
                ORDER BY symbol
            ''', (min_bars,))
            return [row[0] for row in cursor.fetchall()]


# 全局实例
db = Database()
