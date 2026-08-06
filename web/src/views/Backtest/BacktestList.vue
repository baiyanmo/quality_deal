<template>
  <div class="content">
    <el-card shadow="hover">
      <template #header>
        <div class="flex justify-between items-center">
          <span class="font-bold text-lg">回测记录</span>
          <el-button type="primary" @click="loadBacktests">刷新</el-button>
        </div>
      </template>
      <el-table :data="backtests" style="width: 100%" v-loading="loading">
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="strategy" label="策略" width="120" />
        <el-table-column prop="symbol" label="标的" width="120" />
        <el-table-column prop="start_date" label="开始日期" width="120" />
        <el-table-column prop="end_date" label="结束日期" width="120" />
        <el-table-column prop="return_rate" label="收益率" width="100">
          <template #default="{ row }">
            <span :class="row.return_rate >= 0 ? 'text-red-500' : 'text-green-500'">
              {{ row.return_rate >= 0 ? '+' : '' }}{{ (row.return_rate * 100).toFixed(2) }}%
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'completed' ? 'success' : 'warning'">{{ row.status }}</el-tag>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && backtests.length === 0" description="暂无回测记录" />
    </el-card>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '/@/utils/request'

export default defineComponent({
  name: 'BacktestList',
  setup() {
    const backtests = ref<any[]>([])
    const loading = ref(false)

    const loadBacktests = async () => {
      loading.value = true
      try {
        const res = await request.get('/api/backtest/list')
        backtests.value = res.data || []
      } catch (e) {
        // 使用示例数据
        backtests.value = [
          { id: 1, strategy: 'MACD', symbol: '000001', start_date: '2024-01-01', end_date: '2024-06-30', return_rate: 0.156, status: 'completed' },
          { id: 2, strategy: 'RSI', symbol: '600519', start_date: '2024-01-01', end_date: '2024-06-30', return_rate: -0.023, status: 'completed' },
          { id: 3, strategy: 'BOLL', symbol: '000858', start_date: '2024-03-01', end_date: '2024-06-30', return_rate: 0.089, status: 'running' },
        ]
      } finally {
        loading.value = false
      }
    }

    onMounted(() => {
      loadBacktests()
    })

    return { backtests, loading, loadBacktests }
  }
})
</script>
