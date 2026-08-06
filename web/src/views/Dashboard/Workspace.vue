<template>
  <div class="workspace">
    <el-row :gutter="20">
      <!-- 大盘指数 -->
      <el-col :span="24">
        <el-card class="index-card">
          <div slot="header"><span>大盘指数</span></div>
          <el-row :gutter="20">
            <el-col :span="8" v-for="index in indices" :key="index.symbol">
              <div class="index-item">
                <div class="index-name">{{ index.name }}</div>
                <div class="index-price">{{ index.price }}</div>
                <div :class="['index-change', index.change >= 0 ? 'up' : 'down']">
                  {{ index.change >= 0 ? '+' : '' }}{{ index.change }}%
                </div>
              </div>
            </el-col>
          </el-row>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px;">
      <!-- 持仓股票 -->
      <el-col :span="12">
        <el-card>
          <div slot="header"><span>持仓股票</span></div>
          <el-table :data="holdings" style="width: 100%" max-height="300">
            <el-table-column prop="symbol" label="代码" width="100" />
            <el-table-column prop="name" label="名称" width="100" />
            <el-table-column prop="quantity" label="数量" width="80" />
            <el-table-column prop="cost_price" label="成本价" width="80" />
            <el-table-column prop="current_price" label="现价" width="80" />
            <el-table-column label="盈亏" width="100">
              <template #default="scope">
                <span :class="scope.row.current_price >= scope.row.cost_price ? 'profit' : 'loss'">
                  {{ ((scope.row.current_price - scope.row.cost_price) * scope.row.quantity).toFixed(2) }}
                </span>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- 自选股 -->
      <el-col :span="12">
        <el-card>
          <div slot="header">
            <span>自选股</span>
          </div>
          <el-table :data="watchlist" style="width: 100%" max-height="300">
            <el-table-column prop="symbol" label="代码" width="120" />
            <el-table-column prop="name" label="名称" width="120" />
            <el-table-column prop="price" label="价格" width="100" />
            <el-table-column label="操作" width="100">
              <template #default="scope">
                <el-button size="mini" type="danger" @click="removeStock(scope.row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'

export default {
  name: 'Workspace',
  setup() {
    const indices = ref([
      { symbol: '000001.SH', name: '上证指数', price: '--', change: 0 },
      { symbol: '399001.SZ', name: '深证成指', price: '--', change: 0 },
      { symbol: '399006.SZ', name: '创业板指', price: '--', change: 0 },
    ])
    const holdings = ref([])
    const watchlist = ref([])

    const loadData = async () => {
      try {
        const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8002'

        // 获取持仓
        const holdingsRes = await fetch(`${API_BASE}/api/workspace/holdings`)
        const holdingsData = await holdingsRes.json()
        holdings.value = holdingsData.list || []

        // 获取自选股
        const watchlistRes = await fetch(`${API_BASE}/api/screener/watchlist`)
        const watchlistData = await watchlistRes.json()
        watchlist.value = watchlistData.list || []
      } catch (error) {
        console.error('加载数据失败:', error)
      }
    }

    const backtestStock = (stock) => {
      window.location.href = `/Strategy/RunBacktest?symbol=${stock.symbol}`
    }

    const removeStock = async (stock) => {
      try {
        const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8002'
        await fetch(`${API_BASE}/api/screener/watchlist/${stock.symbol}`, { method: 'DELETE' })
        ElMessage.success('已删除')
        loadData()
      } catch (error) {
        ElMessage.error('删除失败')
      }
    }

    onMounted(() => {
      loadData()
    })

    return {
      indices,
      holdings,
      watchlist,
      backtestStock,
      removeStock
    }
  }
}
</script>

<style scoped>
.workspace {
  padding: 20px;
}
.index-card {
  margin-bottom: 20px;
}
.index-item {
  text-align: center;
  padding: 15px;
  background: #f5f7fa;
  border-radius: 8px;
}
.index-name {
  font-size: 14px;
  color: #606266;
  margin-bottom: 8px;
}
.index-price {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 5px;
}
.index-change {
  font-size: 14px;
}
.index-change.up {
  color: #67c23a;
}
.index-change.down {
  color: #f56c6c;
}
.profit {
  color: #67c23a;
}
.loss {
  color: #f56c6c;
}
</style>
