<template>
  <div class="backtest-history">
    <el-card>
      <div slot="header" class="card-header">
        <span>回测记录</span>
        <el-button type="primary" size="small" @click="loadHistory">刷新</el-button>
      </div>

      <el-table :data="history" style="width: 100%" v-loading="loading">
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="symbol" label="代码" width="100" />
        <el-table-column prop="strategy" label="策略" width="120" />
        <el-table-column prop="start_date" label="开始日期" width="100" />
        <el-table-column prop="end_date" label="结束日期" width="100" />
        <el-table-column label="收益率" width="100">
          <template #default="scope">
            <span :class="scope.row.total_return >= 0 ? 'profit' : 'loss'">
              {{ (scope.row.total_return * 100).toFixed(2) }}%
            </span>
          </template>
        </el-table-column>
        <el-table-column label="最大回撤" width="100">
          <template #default="scope">
            {{ (scope.row.max_drawdown * 100).toFixed(2) }}%
          </template>
        </el-table-column>
        <el-table-column prop="sharpe_ratio" label="夏普比率" width="80" />
        <el-table-column prop="num_trades" label="交易次数" width="80" />
        <el-table-column label="操作" width="100">
          <template #default="scope">
            <el-button size="mini" type="danger" @click="deleteRecord(scope.row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

export default {
  name: 'BacktestHistory',
  setup() {
    const loading = ref(false)
    const history = ref([])

    const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8003'

    const loadHistory = async () => {
      loading.value = true
      try {
        const res = await fetch(`${API_BASE}/api/backtest/history`)
        const data = await res.json()
        history.value = data.list || []
      } catch (error) {
        ElMessage.error('加载失败')
      } finally {
        loading.value = false
      }
    }

    const deleteRecord = async (row) => {
      try {
        await ElMessageBox.confirm('确定要删除这条记录吗？', '确认删除', { type: 'warning' })
        await fetch(`${API_BASE}/api/backtest/${row.id}`, { method: 'DELETE' })
        ElMessage.success('删除成功')
        loadHistory()
      } catch (error) {
        if (error !== 'cancel') {
          ElMessage.error('删除失败')
        }
      }
    }

    onMounted(() => {
      loadHistory()
    })

    return {
      loading,
      history,
      loadHistory,
      deleteRecord
    }
  }
}
</script>

<style scoped>
.backtest-history {
  padding: 20px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.profit {
  color: #67c23a;
  font-weight: bold;
}
.loss {
  color: #f56c6c;
  font-weight: bold;
}
</style>
