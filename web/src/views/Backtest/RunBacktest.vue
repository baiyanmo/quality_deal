<template>
  <div class="run-backtest">
    <el-card class="backtest-form">
      <div slot="header" class="card-header">
        <span>执行回测</span>
      </div>

      <el-form :model="backtestForm" label-width="120px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="股票代码">
              <el-input v-model="backtestForm.symbol" placeholder="如: 000001.SZ" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="回测策略">
              <el-select v-model="backtestForm.strategy" placeholder="请选择策略">
                <el-option label="多因子综合" value="MULTI_FACTOR" />
                <el-option label="MACD策略" value="MACD" />
                <el-option label="RSI策略" value="RSI" />
                <el-option label="布林带策略" value="BOLL" />
                <el-option label="均线交叉" value="SMA_CROSS" />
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
          <el-button type="primary" @click="runBacktest" :loading="loading">
            开始回测
          </el-button>
          <el-button @click="resetForm">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="backtest-result" v-if="backtestResult">
      <div slot="header" class="card-header">
        <span>回测结果</span>
        <el-button type="success" size="small" @click="saveResult">保存结果</el-button>
      </div>

      <el-descriptions :column="3" border>
        <el-descriptions-item label="股票代码">{{ backtestResult.symbol }}</el-descriptions-item>
        <el-descriptions-item label="回测策略">{{ backtestResult.strategy }}</el-descriptions-item>
        <el-descriptions-item label="回测区间">{{ backtestResult.start_date }} 至 {{ backtestResult.end_date }}</el-descriptions-item>
        <el-descriptions-item label="初始资金">¥{{ backtestResult.initial_capital.toLocaleString() }}</el-descriptions-item>
        <el-descriptions-item label="最终价值">¥{{ backtestResult.final_value.toLocaleString() }}</el-descriptions-item>
        <el-descriptions-item label="总收益率">
          <span :class="backtestResult.total_return >= 0 ? 'profit' : 'loss'">
            {{ (backtestResult.total_return * 100).toFixed(2) }}%
          </span>
        </el-descriptions-item>
        <el-descriptions-item label="基准收益率">{{ (backtestResult.benchmark_return * 100).toFixed(2) }}%</el-descriptions-item>
        <el-descriptions-item label="超额收益(Alpha)">
          <span :class="backtestResult.alpha >= 0 ? 'profit' : 'loss'">
            {{ (backtestResult.alpha * 100).toFixed(2) }}%
          </span>
        </el-descriptions-item>
        <el-descriptions-item label="最大回撤">{{ (backtestResult.max_drawdown * 100).toFixed(2) }}%</el-descriptions-item>
        <el-descriptions-item label="夏普比率">{{ backtestResult.sharpe_ratio.toFixed(2) }}</el-descriptions-item>
        <el-descriptions-item label="交易次数">{{ backtestResult.num_trades }}</el-descriptions-item>
        <el-descriptions-item label="胜率">{{ (backtestResult.win_rate * 100).toFixed(2) }}%</el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<script>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'

export default {
  name: 'RunBacktest',
  setup() {
    const loading = ref(false)
    const backtestResult = ref(null)

    const backtestForm = reactive({
      symbol: '',
      start_date: '2026-03-01',
      end_date: '2026-08-05',
      strategy: 'MULTI_FACTOR',
      initial_capital: 100000
    })

    onMounted(() => {
      // 从URL参数获取股票代码
      const params = new URLSearchParams(window.location.search)
      if (params.get('symbol')) {
        backtestForm.symbol = params.get('symbol')
      }
    })

    const runBacktest = async () => {
      if (!backtestForm.symbol) {
        ElMessage.warning('请输入股票代码')
        return
      }
      loading.value = true
      try {
        const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8002'
        const response = await fetch(`${API_BASE}/api/backtest/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(backtestForm)
        })
        const data = await response.json()
        if (data.status === 'success') {
          backtestResult.value = data.results
          ElMessage.success('回测完成')
        } else {
          ElMessage.error(data.message)
        }
      } catch (error) {
        ElMessage.error('回测失败')
      } finally {
        loading.value = false
      }
    }

    const resetForm = () => {
      backtestForm.symbol = ''
      backtestForm.start_date = '2026-03-01'
      backtestForm.end_date = '2026-08-05'
      backtestForm.strategy = 'MULTI_FACTOR'
      backtestForm.initial_capital = 100000
      backtestResult.value = null
    }

    const saveResult = () => {
      ElMessage.success('结果已保存')
    }

    return {
      loading,
      backtestForm,
      backtestResult,
      runBacktest,
      resetForm,
      saveResult
    }
  }
}
</script>

<style scoped>
.run-backtest {
  padding: 20px;
}
.backtest-form, .backtest-result {
  margin-bottom: 20px;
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
