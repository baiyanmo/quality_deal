<template>
  <div class="content">
    <el-row :gutter="16">
      <!-- 板块列表 -->
      <el-col :span="5">
        <el-card shadow="hover">
          <template #header>
            <span class="font-bold text-lg">板块</span>
          </template>
          <el-menu :default-active="currentSector" @select="selectSector">
            <el-menu-item v-for="s in sectors" :key="s.code" :index="s.code">
              <span>{{ s.name }}</span>
              <span class="text-sm text-gray-500" style="margin-left: 8px">{{ s.count }}</span>
            </el-menu-item>
          </el-menu>
        </el-card>
      </el-col>

      <!-- 板块股票 -->
      <el-col :span="19">
        <el-card shadow="hover">
          <template #header>
            <div class="flex justify-between items-center">
              <span class="font-bold text-lg">
                {{ sectorName || '请选择板块' }}
                <span v-if="allStocks.length" class="text-sm text-gray-500">
                  共 {{ filtered.length }} 只
                </span>
              </span>
              <div v-if="allStocks.length">
                <el-checkbox v-model="excludeSt" @change="reload">排除 ST</el-checkbox>
                <el-input
                  v-model="filterText"
                  placeholder="板块内筛选"
                  clearable
                  size="small"
                  style="width: 150px; margin: 0 8px"
                />
                <el-button size="small" @click="selectAllFiltered">
                  全选 ({{ filtered.length }})
                </el-button>
                <el-button size="small" @click="clearSelection">清空</el-button>
                <el-button
                  type="primary"
                  size="small"
                  :disabled="!selected.length"
                  @click="addSelected"
                >
                  加自选 ({{ selected.length }})
                </el-button>
              </div>
            </div>
          </template>

          <el-table
            ref="tableRef"
            :data="paged"
            style="width: 100%"
            row-key="symbol"
            v-loading="loading"
            @selection-change="rows => (selected = rows)"
          >
            <el-table-column type="selection" width="50" reserve-selection />
            <el-table-column prop="symbol" label="代码" width="120" />
            <el-table-column label="名称" width="160">
              <template #default="{ row }">
                {{ row.name }}
                <el-tag v-if="row.is_st" type="danger" size="small">ST</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="listing_date" label="上市日期" width="120" />
            <el-table-column label="总股本(亿)" width="120">
              <template #default="{ row }">
                {{ row.total_shares ? (row.total_shares / 1e8).toFixed(2) : '-' }}
              </template>
            </el-table-column>
            <el-table-column label="流通股(亿)" width="120">
              <template #default="{ row }">
                {{ row.float_shares ? (row.float_shares / 1e8).toFixed(2) : '-' }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="110">
              <template #default="{ row }">
                <el-button type="primary" link @click="addOne(row)">加自选</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-if="filtered.length > pageSize"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="filtered.length"
            layout="total, prev, pager, next, jumper"
            style="margin-top: 12px; justify-content: flex-end"
          />

          <el-empty
            v-if="!allStocks.length && !loading"
            description="从左侧选择一个板块"
            :image-size="80"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref, computed, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '/@/utils/request'

const PAGE_SIZE = 50

export default defineComponent({
  name: 'SectorStocks',
  setup() {
    const sectors = ref<any[]>([])
    const currentSector = ref('')
    const sectorName = ref('')
    const allStocks = ref<any[]>([])
    const selected = ref<any[]>([])
    const loading = ref(false)
    const excludeSt = ref(false)
    const filterText = ref('')
    const page = ref(1)
    const pageSize = PAGE_SIZE
    const tableRef = ref<any>(null)

    // 板块内本地筛选，不再打接口
    const filtered = computed(() => {
      const kw = filterText.value.trim().toLowerCase()
      if (!kw) return allStocks.value
      return allStocks.value.filter(
        s =>
          s.symbol.toLowerCase().includes(kw) ||
          (s.name || '').toLowerCase().includes(kw)
      )
    })

    const paged = computed(() => {
      const start = (page.value - 1) * pageSize
      return filtered.value.slice(start, start + pageSize)
    })

    // 筛选变化时回到第一页
    watch(filterText, () => {
      page.value = 1
    })

    const loadSectors = async () => {
      try {
        const res = await request.get('/api/screener/sectors')
        sectors.value = res.data.sectors || []
      } catch (e) {
        ElMessage.error('加载板块失败')
      }
    }

    const fetchStocks = async () => {
      if (!currentSector.value) return
      loading.value = true
      try {
        const res = await request.get(
          `/api/screener/sector/${currentSector.value}/stocks`,
          { params: { exclude_st: excludeSt.value, limit: 5000 } }
        )
        allStocks.value = res.data.stocks || []
        sectorName.value = res.data.sector_name || ''
      } catch (e) {
        ElMessage.error('加载板块股票失败')
        allStocks.value = []
      } finally {
        loading.value = false
      }
    }

    const clearSelection = () => {
      tableRef.value?.clearSelection()
      selected.value = []
    }

    const selectSector = async (code: string) => {
      currentSector.value = code
      filterText.value = ''
      page.value = 1
      clearSelection()
      await fetchStocks()
    }

    // 换 ST 过滤时保留当前板块，但选择要清掉（行集变了）
    const reload = async () => {
      page.value = 1
      clearSelection()
      await fetchStocks()
    }

    // reserve-selection 下 toggleRowSelection 对非当前页的行同样生效
    const selectAllFiltered = () => {
      filtered.value.forEach(row => tableRef.value?.toggleRowSelection(row, true))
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
        clearSelection()
      } catch (e) {
        ElMessage.error('批量添加失败')
      }
    }

    onMounted(() => {
      loadSectors()
    })

    return {
      sectors,
      currentSector,
      sectorName,
      allStocks,
      selected,
      loading,
      excludeSt,
      filterText,
      page,
      pageSize,
      tableRef,
      filtered,
      paged,
      selectSector,
      reload,
      selectAllFiltered,
      clearSelection,
      addOne,
      addSelected
    }
  }
})
</script>
