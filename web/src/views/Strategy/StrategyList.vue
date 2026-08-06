<template>
  <div class="content">
    <el-card shadow="hover">
      <template #header>
        <div class="flex justify-between items-center">
          <span class="font-bold text-lg">策略列表</span>
          <div>
            <el-button type="primary" @click="loadStrategies">刷新</el-button>
            <el-button type="success" @click="showAddDialog">添加策略</el-button>
          </div>
        </div>
      </template>
      <el-table :data="strategies" style="width: 100%" v-loading="loading">
        <el-table-column prop="name" label="策略名称" width="150" />
        <el-table-column prop="description" label="描述" min-width="200" />
        <el-table-column prop="type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag :type="row.type === 'technical' ? '' : 'success'">
              {{ row.type === 'technical' ? '技术策略' : '基本面策略' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="参数" min-width="200">
          <template #default="{ row }">
            <span class="text-sm text-gray-500">{{ JSON.stringify(row.params) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150">
          <template #default="{ row }">
            <el-button type="primary" link @click="runBacktest(row)">回测</el-button>
            <el-button type="danger" link @click="deleteStrategy(row)" :disabled="row.is_default">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 添加策略对话框 -->
    <el-dialog title="添加策略" v-model="addDialogVisible" width="500px">
      <el-form :model="addForm" label-width="100px">
        <el-form-item label="策略名称">
          <el-input v-model="addForm.name" placeholder="请输入策略名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="addForm.description" type="textarea" placeholder="请输入策略描述" />
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="addForm.type">
            <el-option label="技术策略" value="technical" />
            <el-option label="基本面策略" value="fundamental" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="addStrategy">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '/@/utils/request'

export default defineComponent({
  name: 'StrategyList',
  setup() {
    const strategies = ref<any[]>([])
    const loading = ref(false)
    const addDialogVisible = ref(false)
    const addForm = ref({ name: '', description: '', type: 'technical' })

    const loadStrategies = async () => {
      loading.value = true
      try {
        const res = await request.get('/api/strategy/list')
        strategies.value = res.data.strategies || []
      } catch (e) {
        ElMessage.error('加载策略失败')
      } finally {
        loading.value = false
      }
    }

    const showAddDialog = () => {
      addForm.value = { name: '', description: '', type: 'technical' }
      addDialogVisible.value = true
    }

    const addStrategy = async () => {
      if (!addForm.value.name) {
        ElMessage.warning('请输入策略名称')
        return
      }
      try {
        await request.post('/api/strategy/add', addForm.value)
        ElMessage.success('添加成功')
        addDialogVisible.value = false
        loadStrategies()
      } catch (e) {
        ElMessage.error('添加失败')
      }
    }

    const deleteStrategy = async (row: any) => {
      try {
        await ElMessageBox.confirm(`确定要删除策略 "${row.name}" 吗？`, '确认删除', { type: 'warning' })
        await request.delete(`/api/strategy/${row.id}`)
        ElMessage.success('删除成功')
        loadStrategies()
      } catch (e) {
        if (e !== 'cancel') {
          ElMessage.error('删除失败')
        }
      }
    }

    const runBacktest = (row: any) => {
      window.location.href = `/Strategy/RunBacktest?strategy=${row.name}`
    }

    onMounted(() => {
      loadStrategies()
    })

    return {
      strategies,
      loading,
      addDialogVisible,
      addForm,
      loadStrategies,
      showAddDialog,
      addStrategy,
      deleteStrategy,
      runBacktest
    }
  }
})
</script>
