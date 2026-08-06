<template>
  <div class="run-backtest">
    <el-card>
      <div slot="header"><span>策略回测</span></div>

      <el-form :model="backtestForm" label-width="120px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="选择策略">
              <el-select v-model="backtestForm.strategy" placeholder="请选择策略">
                <el-option v-for="s in strategies" :key="s.id" :label="s.name" :value="s.name" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="股票来源">
              <el-select v-model="backtestForm.stock_source">
                <el-option label="自选股" value="watchlist" />
                <el-option label="全A股" value="all" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="开始日期">
              <el-date-picker v-model="backtestForm.start_date" type="date" placeholder="选择日期" value-format="YYYY-MM-DD" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="结束日期">
              <el-date-picker v-model="backtestForm.end_date" type="date" placeholder="选择日期" value-format="YYYY-MM-DD" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item label="初始资金">
          <el-input-number v-model="backtestForm.initial_capital" :min="10000" :step="10000" />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="runBacktest" :loading="loading">开始回测</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card v-if="backtestResults.length > 0" style="margin-top: 20px;">
      <div slot="header"><span>回测结果</span></div>
      <el-table :data="backtestResults" style="width: 100%">
        <el-table-column prop="symbol" label="代码" width="120" />
        <el-table-column prop="strategy" label="策略" width="120" />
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
        <el-table-column prop="sharpe_ratio" label="夏普比率" width="100" />
        <el-table-column prop="num_trades" label="交易次数" width="80" />
      </el-table>
    </el-card>
  </div>
</template>

<script>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'

export default {
  name: 'RunBacktest',
  setup() {
    const loading = ref(false)
    const strategies = ref([])
    const backtestResults = ref([])
    const backtestForm = ref({
      strategy: '',
      stock_source: 'watchlist',
      start_date: '2026-03-01',
      end_date: '2026-08-05',
      initial_capital: 100000
    })

    const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8003'

    const loadStrategies = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/strategy/list`)
        const data = await res.json()
        strategies.value = data.strategies || []
      } catch (error) {
        console.error('加载策略失败:', error)
      }
    }

    const runBacktest = async () => {
      if (!backtestForm.value.strategy) {
        ElMessage.warning('请选择策略')
        return
      }
      loading.value = true
      try {
        const res = await fetch(`${API_BASE}/api/backtest/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(backtestForm.value)
        })
        const data = await res.json()
        if (data.status === 'success') {
          backtestResults.value = data.results || []
          ElMessage.success(`回测完成，共 ${data.count} 只股票`)
        } else {
          ElMessage.error(data.message)
        }
      } catch (error) {
        ElMessage.error('回测失败')
      } finally {
        loading.value = false
      }
    }

    onMounted(() => {
      loadStrategies()
      // 从URL参数获取策略和股票
      const params = new URLSearchParams(window.location.search)
      if (params.get('strategy')) {
        backtestForm.value.strategy = params.get('strategy')
      }
      if (params.get('symbol')) {
        backtestForm.value.stock_source = 'custom'
      }
    })

    return {
      loading,
      strategies,
      backtestResults,
      backtestForm,
      runBacktest
    }
  }
}
</script>

<style scoped>
.run-backtest {
  padding: 20px;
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
