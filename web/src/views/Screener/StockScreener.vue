<template>
  <div class="stock-screener">
    <el-card class="filter-card">
      <div slot="header" class="card-header">
        <span>选股条件</span>
      </div>

      <el-form :model="filterForm" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="8">
            <el-form-item label="选股模式">
              <el-select v-model="filterForm.mode" placeholder="请选择">
                <el-option label="全市场选股" value="all" />
                <el-option label="板块选股" value="sector" />
                <el-option label="行业选股" value="industry" />
                <el-option label="自定义选股" value="custom" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="8">
            <el-form-item label="选股策略">
              <el-select v-model="filterForm.strategy" placeholder="请选择">
                <el-option label="价值选股" value="value" />
                <el-option label="成长选股" value="growth" />
                <el-option label="质量选股" value="quality" />
                <el-option label="低估值选股" value="undervalued" />
                <el-option label="高股息选股" value="dividend" />
              </el-select>
            </el-form-item>
          </el-col>

          <el-col :span="8">
            <el-form-item label="返回数量">
              <el-input-number v-model="filterForm.top_n" :min="1" :max="50" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20" v-if="filterForm.mode === 'sector'">
          <el-col :span="8">
            <el-form-item label="选择板块">
              <el-select v-model="filterForm.sector" placeholder="请选择板块">
                <el-option label="主板" value="主板" />
                <el-option label="创业板" value="创业板" />
                <el-option label="科创板" value="科创板" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20" v-if="filterForm.mode === 'industry'">
          <el-col :span="8">
            <el-form-item label="选择行业">
              <el-select v-model="filterForm.industry" placeholder="请选择行业" filterable>
                <el-option v-for="item in industries" :key="item" :label="item" :value="item" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-row :gutter="20" v-if="filterForm.mode === 'custom'">
          <el-col :span="8">
            <el-form-item label="最大PE">
              <el-input-number v-model="filterForm.filters.pe_max" :min="0" :max="100" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="最低ROE">
              <el-input-number v-model="filterForm.filters.roe_min" :min="0" :max="50" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item>
          <el-button type="primary" @click="runScreen" :loading="loading">
            开始选股
          </el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="result-card" v-if="screenResults.length > 0">
      <div slot="header" class="card-header">
        <span>选股结果 (共 {{ screenResults.length }} 只)</span>
        <el-button type="success" size="small" @click="batchBacktest">
          批量回测
        </el-button>
      </div>

      <el-table :data="screenResults" style="width: 100%" @selection-change="handleSelectionChange">
        <el-table-column type="selection" width="55" />
        <el-table-column prop="symbol" label="代码" width="120" />
        <el-table-column prop="name" label="名称" width="120" />
        <el-table-column prop="industry" label="行业" width="100" />
        <el-table-column prop="pe" label="市盈率" width="100" />
        <el-table-column prop="pb" label="市净率" width="100" />
        <el-table-column prop="roe" label="ROE" width="100" />
        <el-table-column prop="score" label="得分" width="80" />
        <el-table-column label="操作" width="150">
          <template #default="scope">
            <el-button size="mini" @click="addToWatchlist(scope.row)">加自选</el-button>
            <el-button size="mini" type="primary" @click="backtestStock(scope.row)">回测</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script>
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'

export default {
  name: 'StockScreener',
  setup() {
    const loading = ref(false)
    const screenResults = ref([])
    const selectedStocks = ref([])
    const industries = ref([
      '银行', '保险', '证券', '白酒', '家电', '电子', '医药', '汽车', '房地产'
    ])

    const filterForm = reactive({
      mode: 'all',
      strategy: 'value',
      sector: '',
      industry: '',
      top_n: 10,
      filters: {
        pe_max: 20,
        roe_min: 15
      }
    })

    const runScreen = async () => {
      loading.value = true
      try {
        const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8002'
        const response = await fetch(`${API_BASE}/api/screener/screen`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(filterForm)
        })
        const data = await response.json()
        if (data.status === 'success') {
          screenResults.value = data.stocks || []
          ElMessage.success(`选出 ${data.count} 只股票`)
        } else {
          ElMessage.error(data.message)
        }
      } catch (error) {
        ElMessage.error('选股失败')
      } finally {
        loading.value = false
      }
    }

    const resetFilter = () => {
      filterForm.mode = 'all'
      filterForm.strategy = 'value'
      filterForm.sector = ''
      filterForm.industry = ''
      filterForm.top_n = 10
    }

    const handleSelectionChange = (val) => {
      selectedStocks.value = val
    }

    const addToWatchlist = async (stock) => {
      try {
        const API_BASE = import.meta.env.VITE_APP_API_BASE_URL || 'http://localhost:8002'
        await fetch(`${API_BASE}/api/screener/watchlist?symbol=${stock.symbol}&name=${stock.name}`, {
          method: 'POST'
        })
        ElMessage.success('已添加到自选股')
      } catch (error) {
        ElMessage.error('添加失败')
      }
    }

    const backtestStock = (stock) => {
      // 跳转到回测页面
      window.location.href = `/Backtest/RunBacktest?symbol=${stock.symbol}`
    }

    const batchBacktest = () => {
      if (selectedStocks.value.length === 0) {
        ElMessage.warning('请先选择股票')
        return
      }
      const symbols = selectedStocks.value.map(s => s.symbol).join(',')
      window.location.href = `/Backtest/RunBacktest?symbols=${symbols}`
    }

    return {
      loading,
      screenResults,
      selectedStocks,
      industries,
      filterForm,
      runScreen,
      resetFilter,
      handleSelectionChange,
      addToWatchlist,
      backtestStock,
      batchBacktest
    }
  }
}
</script>

<style scoped>
.stock-screener {
  padding: 20px;
}
.filter-card, .result-card {
  margin-bottom: 20px;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
