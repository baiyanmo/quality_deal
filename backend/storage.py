"""
本地存储模块
使用 JSON 文件存储回测结果和策略配置
"""

import json
import os
from datetime import datetime
from typing import Optional, List, Dict

# 存储目录
STORAGE_DIR = os.path.join(os.path.dirname(__file__), 'data')
os.makedirs(STORAGE_DIR, exist_ok=True)


class LocalStorage:
    """本地 JSON 存储"""

    def __init__(self):
        self.backtest_file = os.path.join(STORAGE_DIR, 'backtest_results.json')
        self.strategy_file = os.path.join(STORAGE_DIR, 'strategies.json')
        self._ensure_files()

    def _ensure_files(self):
        """确保文件存在"""
        if not os.path.exists(self.backtest_file):
            self._save_json(self.backtest_file, [])
        if not os.path.exists(self.strategy_file):
            self._save_json(self.strategy_file, [])

    def _load_json(self, filepath: str) -> List:
        """加载 JSON 文件"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    def _save_json(self, filepath: str, data):
        """保存 JSON 文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    # ==================== 回测结果 ====================

    def save_backtest(self, result: Dict) -> Dict:
        """保存回测结果"""
        results = self._load_json(self.backtest_file)
        result['id'] = len(results) + 1
        result['created_at'] = datetime.now().isoformat()
        results.append(result)
        self._save_json(self.backtest_file, results)
        return result

    def get_backtest_list(self) -> List[Dict]:
        """获取所有回测结果"""
        return self._load_json(self.backtest_file)

    def get_backtest_by_id(self, backtest_id: int) -> Optional[Dict]:
        """根据 ID 获取回测结果"""
        results = self._load_json(self.backtest_file)
        for r in results:
            if r.get('id') == backtest_id:
                return r
        return None

    def delete_backtest(self, backtest_id: int) -> bool:
        """删除回测结果"""
        results = self._load_json(self.backtest_file)
        results = [r for r in results if r.get('id') != backtest_id]
        self._save_json(self.backtest_file, results)
        return True


# 全局实例
storage = LocalStorage()
