<template>
  <div class="schedule-page">
    <div class="page-header">
      <h2 class="page-title">添加发布安排</h2>
      <div class="header-links">
        <NuxtLink to="/xiaohongshu-inbox" class="back-link">待分类</NuxtLink>
        <NuxtLink :to="scheduleLink('/xiaohongshu-calendar')" class="back-link">
          查看发布安排
        </NuxtLink>
      </div>
    </div>

    <el-card shadow="never" class="tip-card">
      <el-alert
        title="提交后进入「待分类」"
        type="info"
        description="填写提交密码后即可保存笔记内容。新提交的笔记不会自动归类，稍后到「待分类」页手动指定号别与周几即可。"
        :closable="false"
        show-icon
      />
    </el-card>

    <el-card shadow="never" class="form-card">
      <el-form label-position="top" @submit.prevent="handleSubmit">
        <el-form-item label="提交密码" required>
          <el-input
            v-model="submitPassword"
            type="password"
            placeholder="请输入提交密码"
            show-password
            class="field-full"
            @blur="rememberPassword"
          />
        </el-form-item>

        <div class="form-row">
          <el-form-item label="大字报文字">
            <el-input
              v-model="form.posterText"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 4 }"
              placeholder="配图醒目短句，可换行"
              maxlength="50"
              show-word-limit
            />
          </el-form-item>

          <el-form-item>
            <template #label>
              <div class="title-label-row">
                <span>标题</span>
                <span class="hot-inline">
                  <span class="hot-inline-text">是否爆文</span>
                  <el-switch
                    v-model="form.isHot"
                    active-text="爆文"
                    inactive-text="普通"
                    inline-prompt
                    style="--el-switch-on-color: #ff2442"
                  />
                </span>
              </div>
            </template>
            <el-input
              v-model="form.title"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 4 }"
              placeholder="请输入标题，可换行"
              maxlength="50"
              show-word-limit
            />
          </el-form-item>
        </div>

        <el-form-item label="配图（可多选，按选择顺序上传）">
          <XhsImageUploader
            v-model="form.images"
            :uploading="uploading"
            :before-upload="beforeUpload"
            :http-request="doUpload"
          />
        </el-form-item>

        <el-form-item>
          <template #label>
            <div class="content-label">
              <span>文案</span>
              <el-button
                size="small"
                type="primary"
                plain
                :loading="rewriting"
                :disabled="!form.content.trim()"
                @click="openRewriteDialog"
              >
                一键二创
              </el-button>
            </div>
          </template>
          <el-input
            v-model="form.content"
            type="textarea"
            :autosize="{ minRows: 6, maxRows: 14 }"
            placeholder="请输入文案内容（支持换行）"
            maxlength="1000"
            show-word-limit
          />
        </el-form-item>

        <div class="form-actions">
          <el-button class="action-btn" @click="resetContent" :disabled="saving">
            清空内容
          </el-button>
          <el-button
            class="action-btn action-btn--primary"
            type="primary"
            :loading="saving"
            @click="handleSubmit"
          >
            提交到待分类
          </el-button>
        </div>
      </el-form>
    </el-card>

    <el-dialog
      v-model="rewriteVisible"
      title="一键二创"
      width="min(560px, 92vw)"
      :show-close="!rewriting"
      :close-on-click-modal="!rewriting"
      :close-on-press-escape="!rewriting"
    >
      <p class="rewrite-tip">基于当前文案生成新版本，生成后会直接替换文案框，核对无误后再提交。</p>
      <el-input
        v-model="rewritePrompt"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 6 }"
        maxlength="200"
        show-word-limit
        placeholder="例如：改写成更口语、更有情绪的开头，保留结尾的话题标签"
        :disabled="rewriting"
      />
      <template #footer>
        <el-button :disabled="rewriting" @click="rewriteVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="rewriting"
          :disabled="!rewritePrompt.trim()"
          @click="doRewrite"
        >
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { publicApi } from '~/utils/publicApi'

definePageMeta({
  layout: 'plain'
})

// 提交页禁止聚焦放大，避免 iOS 自动缩放后出现横向滚动
useHead({
  title: '小红书收集',
  meta: [
    {
      key: 'viewport',
      name: 'viewport',
      content: 'width=device-width, initial-scale=1, maximum-scale=1, viewport-fit=cover'
    }
  ]
})

const { submitPassword, rememberPassword } = useXhsSubmitPassword()

const { scheduleLink } = useXhsScheduleFilters()

const saving = ref(false)
const uploading = ref(false)
const rewriting = ref(false)
const rewriteVisible = ref(false)
const rewritePrompt = ref('')

interface FormState {
  id: number | null
  posterText: string
  title: string
  isHot: boolean
  images: string[]
  content: string
  products: string[]
}

const emptyForm = (): FormState => ({
  id: null,
  posterText: '',
  title: '',
  isHot: false,
  images: [],
  content: '',
  products: []
})

const form = reactive<FormState>(emptyForm())

const requireSubmitPassword = () => {
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码')
    return false
  }
  return true
}

const resetContent = () => {
  Object.assign(form, emptyForm())
}

const beforeUpload = (file: File) => {
  if (!requireSubmitPassword()) return false
  if (!file.type.startsWith('image/')) {
    ElMessage.error('只能上传图片文件')
    return false
  }
  if (file.size / 1024 / 1024 >= 10) {
    ElMessage.error('图片大小不能超过 10MB')
    return false
  }
  return true
}

const doUpload = async (option: any) => {
  if (!requireSubmitPassword()) {
    option.onError?.(new Error('缺少提交密码'))
    return
  }
  uploading.value = true
  rememberPassword()
  try {
    const res = await publicApi.upload<any>(
      '/xhs-posts/upload',
      option.file,
      { submit_password: submitPassword.value }
    )
    if (res.code === 200 && res.data?.url) {
      form.images.push(res.data.url)
      option.onSuccess?.(res)
    } else {
      ElMessage.error(res.msg || '上传失败')
      option.onError?.(new Error(res.msg || '上传失败'))
    }
  } catch (error: any) {
    console.error('上传失败', error)
    ElMessage.error(error.data?.msg || '上传失败，请检查提交密码')
    option.onError?.(error)
  } finally {
    uploading.value = false
  }
}

const openRewriteDialog = () => {
  if (!form.content.trim()) {
    ElMessage.warning('请先填写文案')
    return
  }
  rewriteVisible.value = true
}

const doRewrite = async () => {
  if (!rewritePrompt.value.trim() || rewriting.value) return
  rewriting.value = true
  try {
    const res = await publicApi.post<any>('/xhs-posts/rewrite-content', {
      content: form.content,
      prompt: rewritePrompt.value.trim()
    })
    if (res.code === 200 && res.data?.content) {
      form.content = res.data.content
      rewriteVisible.value = false
      ElMessage.success('已生成二创文案，请核对后提交')
    } else {
      ElMessage.error(res.msg || '二创失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '二创失败，请稍后重试')
  } finally {
    rewriting.value = false
  }
}

const handleSubmit = async () => {
  if (!requireSubmitPassword()) return
  saving.value = true
  rememberPassword()
  try {
    const body = {
      // 新入库的笔记不自动归类，统一进入「待分类」
      unclassified: true,
      poster_text: form.posterText,
      title: form.title,
      is_hot: form.isHot,
      images: form.images,
      content: form.content,
      products: form.products,
      submit_password: submitPassword.value,
      // 来自「添加发布安排」页 = 一次新提交，后端据此刷新提交时间
      from_schedule: true
    }
    const res = await publicApi.post<any>('/xhs-posts', body)
    if (res.code === 200) {
      form.id = res.data?.id ?? form.id
      ElMessage.success('已提交，去「待分类」里指定号别和周几')
      resetContent()
    } else {
      ElMessage.error(res.msg || '提交失败')
    }
  } catch (error: any) {
    console.error('提交失败', error)
    ElMessage.error(error.data?.msg || '提交失败，请检查提交密码')
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.content-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
}

.rewrite-tip {
  margin: 0 0 0.75rem;
  color: #909399;
  font-size: 0.85rem;
  line-height: 1.6;
}

.schedule-page {
  max-width: 960px;
  width: 100%;
  margin: 0 auto;
  padding: 0.75rem 0 2rem;
  display: flex;
  flex-direction: column;
  gap: 1rem;
  box-sizing: border-box;
  overflow-x: hidden;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.25rem 0;
}

.page-title {
  margin: 0;
  font-size: 1.35rem;
  font-weight: 600;
  color: #333;
  line-height: 1.3;
}

.back-link {
  color: #667eea;
  text-decoration: none;
  font-size: 0.9rem;
  white-space: nowrap;
  flex-shrink: 0;
}

.header-links {
  display: flex;
  align-items: center;
  gap: 0.85rem;
}

.back-link:hover {
  text-decoration: underline;
}

.tip-card,
.form-card {
  border-radius: 12px;
  overflow: hidden;
}

.schedule-page :deep(.el-form-item__content) {
  min-width: 0;
}

.tip-card :deep(.el-card__body),
.form-card :deep(.el-card__body) {
  padding: 1rem;
}

.selector-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0 1rem;
  margin-bottom: 0.5rem;
}

.selector-row :deep(.el-form-item) {
  margin-bottom: 0.75rem;
}

.field-full {
  width: 100%;
}

.slot-loading {
  padding: 0.75rem 0 1rem;
  color: #909399;
  font-size: 0.9rem;
}

.exists-tag {
  display: inline-block;
  margin-left: 0.5rem;
  padding: 0.1rem 0.45rem;
  background: #fff;
  border-radius: 4px;
  font-size: 0.75rem;
  color: #e6a23c;
  vertical-align: middle;
}

.form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 1rem;
}

/* 标题标签与「是否爆文」开关同一行 */
.title-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  width: 100%;
}

.hot-inline {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.hot-inline-text {
  font-size: 0.85rem;
  color: #909399;
  font-weight: normal;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
  padding-top: 0.75rem;
  border-top: 1px solid #eef0f7;
}

.action-btn {
  min-height: 40px;
}

@media (max-width: 768px) {
  .schedule-page {
    padding: 0.5rem 0 1.5rem;
    gap: 0.75rem;
  }

  .page-title {
    font-size: 1.2rem;
  }

  .tip-card :deep(.el-card__body),
  .form-card :deep(.el-card__body) {
    padding: 0.75rem;
  }

  .tip-card :deep(.el-alert__description) {
    font-size: 0.85rem;
    line-height: 1.5;
  }

  .selector-row {
    grid-template-columns: 1fr 1fr;
    gap: 0 0.5rem;
  }

  .selector-row :deep(.el-form-item:last-child) {
    grid-column: 1 / -1;
  }

  .form-row {
    grid-template-columns: 1fr;
    gap: 0;
  }

  .form-row :deep(.el-form-item + .el-form-item) {
    margin-top: 0.5rem;
  }

  .exists-tag {
    display: block;
    margin-left: 0;
    margin-top: 0.35rem;
  }

  .form-actions {
    flex-direction: column-reverse;
    gap: 0.5rem;
    position: static;
    margin: 0;
    padding: 0.75rem 0 0;
    padding-bottom: calc(0.75rem + env(safe-area-inset-bottom, 0px));
    background: #fff;
    border-top: 1px solid #eef0f7;
    box-shadow: none;
    z-index: 1;
  }

  .action-btn {
    width: 100%;
    margin: 0;
  }
}
</style>
