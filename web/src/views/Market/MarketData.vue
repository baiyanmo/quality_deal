<template>
  <div class="content">
    <el-card shadow="hover">
      <template #header>
        <div class="flex justify-between items-center">
          <span class="font-bold text-lg">实时行情</span>
          <el-button type="primary" @click="loadMarketData">刷新</el-button>
        </div>
      </template>
      <el-table :data="marketData" style="width: 100%" v-loading="loading">
        <el-table-column prop="code" label="代码" width="100" />
        <el-table-column prop="name" label="名称" width="120" />
        <el-table-column prop="price" label="现价" width="100">
          <template #default="{ row }">
            <span :class="row.change >= 0 ? 'text-red-500' : 'text-green-500'">{{ row.price }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="change" label="涨跌" width="100">
          <template #default="{ row }">
            <span :class="row.change >= 0 ? 'text-red-500' : 'text-green-500'">
              {{ row.change >= 0 ? '+' : '' }}{{ row.change }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="changePercent" label="涨跌幅" width="100">
          <template #default="{ row }">
            <span :class="row.change >= 0 ? 'text-red-500' : 'text-green-500'">
              {{ row.change >= 0 ? '+' : '' }}{{ row.changePercent }}%
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="volume" label="成交量" width="120" />
        <el-table-column prop="turnover" label="成交额" width="120" />
      </el-table>
    </el-card>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref, onMounted } from 'vue'
import request from '/@/utils/request'

export default defineComponent({
  name: 'MarketData',
  setup() {
    const marketData = ref<any[]>([])
    const loading = ref(false)

    const loadMarketData = async () => {
      loading.value = true
      try {
        const res = await request.get('/api/market/realtime')
        marketData.value = res.data || []
      } catch (e) {
        // 使用示例数据
        marketData.value = [
          { code: '600519', name: '贵州茅台', price: 1856.00, change: 23.50, changePercent: 1.28, volume: '12.5万', turnover: '23.2亿' },
          { code: '000858', name: '五粮液', price: 172.30, change: -1.20, changePercent: -0.69, volume: '8.3万', turnover: '14.3亿' },
          { code: '601318', name: '中国平安', price: 46.80, change: 0.35, changePercent: 0.75, volume: '25.6万', turnover: '12.0亿' },
          { code: '000001', name: '平安银行', price: 12.56, change: -0.08, changePercent: -0.63, volume: '45.2万', turnover: '5.7亿' },
          { code: '600036', name: '招商银行', price: 35.20, change: 0.85, changePercent: 2.47, volume: '32.1万', turnover: '11.3亿' },
        ]
      } finally {
        loading.value = false
      }
    }

    onMounted(() => {
      loadMarketData()
    })

    return { marketData, loading, loadMarketData }
  }
})
</script>
