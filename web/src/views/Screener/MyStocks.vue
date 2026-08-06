<template>
  <div class="content">
    <!-- 搜索 -->
    <el-card shadow="hover">
      <template #header>
        <div class="flex justify-between items-center">
          <span class="font-bold text-lg">搜索股票</span>
          <span class="text-sm text-gray-500">共 {{ total }} 只 A 股</span>
        </div>
      </template>

      <el-form :inline="true" @submit.prevent>
        <el-form-item label="代码/名称">
          <el-input
            v-model="keyword"
            placeholder="如 000021、深科技、银行"
            clearable
            style="width: 260px"
            @keyup.enter="search"
            @clear="results = []"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
        </el-form-item>
        <el-form-item v-if="results.length">
          <el-button
            type="success"
            :disabled="!selected.length"
            @click="addSelected"
          >
            批量加自选 ({{ selected.length }})
          </el-button>
        </el-form-item>
      </el-form>

      <!-- 搜索结果 -->
      <el-table
        v-if="results.length"
        :data="results"
        style="width: 100%"
        @selection-change="rows => (selected = rows)"
      >
        <el-table-column type="selection" width="50" />
        <el-table-column prop="symbol" label="代码" width="120" />
        <el-table-column label="名称" width="160">
          <template #default="{ row }">
            {{ row.name }}
            <el-tag v-if="row.is_st" type="danger" size="small">ST</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="board_name" label="板块" width="100" />
        <el-table-column prop="listing_date" label="上市日期" width="120" />
        <el-table-column label="总股本(亿)" width="120">
          <template #default="{ row }">
            {{ row.total_shares ? (row.total_shares / 1e8).toFixed(2) : '-' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110">
          <template #default="{ row }">
            <el-button type="primary" link @click="addOne(row)">加自选</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty
        v-else-if="searched"
        :description="`没有匹配「${lastKeyword}」的股票`"
        :image-size="80"
      />
    </el-card>

    <!-- 自选股 -->
    <el-card shadow="hover" style="margin-top: 16px">
      <template #header>
        <div class="flex justify-between items-center">
          <span class="font-bold text-lg">我的自选股 ({{ watchlist.length }})</span>
          <el-button @click="loadWatchlist">刷新</el-button>
        </div>
      </template>

      <el-table :data="watchlist" style="width: 100%" v-loading="loading">
        <el-table-column prop="symbol" label="代码" width="120" />
        <el-table-column label="名称" width="160">
          <template #default="{ row }">
            {{ row.name }}
            <el-tag v-if="row.is_st" type="danger" size="small">ST</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="board_name" label="板块" width="100" />
        <el-table-column prop="added_at" label="添加时间" min-width="160" />
        <el-table-column label="操作" width="100">
          <template #default="{ row }">
            <el-button type="danger" link @click="removeOne(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-empty v-if="!watchlist.length && !loading" description="还没有自选股，上面搜索后添加" :image-size="80" />
    </el-card>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '/@/utils/request'

export default defineComponent({
  name: 'MyStocks',
  setup() {
    const keyword = ref('')
    const lastKeyword = ref('')
    const searched = ref(false)
    const results = ref<any[]>([])
    const selected = ref<any[]>([])
    const watchlist = ref<any[]>([])
    const loading = ref(false)
    const total = ref(0)

    const loadStats = async () => {
      try {
        const res = await request.get('/api/screener/stats')
        total.value = res.data.total || 0
      } catch (e) {
        // 统计失败不影响主流程
      }
    }

    const loadWatchlist = async () => {
      loading.value = true
      try {
        const res = await request.get('/api/screener/watchlist')
        watchlist.value = res.data.list || []
      } catch (e) {
        ElMessage.error('加载自选股失败')
      } finally {
        loading.value = false
      }
    }

    const search = async () => {
      const kw = keyword.value.trim()
      if (!kw) {
        ElMessage.warning('请输入股票代码或名称')
        return
      }
      try {
        const res = await request.get('/api/screener/search', {
          params: { q: kw, limit: 50 }
        })
        results.value = res.data.stocks || []
        lastKeyword.value = kw
        searched.value = true
        selected.value = []
      } catch (e) {
        ElMessage.error('查询失败')
      }
    }

    const addOne = async (row: any) => {
      try {
        const res = await request.post('/api/screener/watchlist', {
          symbol: row.symbol,
          name: row.name
        })
        if (res.data.status === 'exists') {
          ElMessage.info(res.data.message)
        } else {
          ElMessage.success(res.data.message)
        }
        loadWatchlist()
      } catch (e) {
        ElMessage.error('添加失败')
      }
    }

    const addSelected = async () => {
      if (!selected.value.length) return
      try {
        const res = await request.post('/api/screener/watchlist/batch', {
          stocks: selected.value.map(s => ({ symbol: s.symbol, name: s.name }))
        })
        ElMessage.success(res.data.message)
        loadWatchlist()
      } catch (e) {
        ElMessage.error('批量添加失败')
      }
    }

    const removeOne = async (row: any) => {
      try {
        await request.delete(`/api/screener/watchlist/${row.symbol}`)
        ElMessage.success('已删除')
        loadWatchlist()
      } catch (e) {
        ElMessage.error('删除失败')
      }
    }

    onMounted(() => {
      loadStats()
      loadWatchlist()
    })

    return {
      keyword,
      lastKeyword,
      searched,
      results,
      selected,
      watchlist,
      loading,
      total,
      search,
      addOne,
      addSelected,
      removeOne,
      loadWatchlist
    }
  }
})
</script>
