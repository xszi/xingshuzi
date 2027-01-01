<template>
  <div class="inbox-page">
    <div class="page-header">
      <h2 class="page-title">待分类 · 链接收藏</h2>
      <div class="header-links">
        <NuxtLink to="/xhs-schedule" class="back-link">添加发布安排</NuxtLink>
        <NuxtLink :to="scheduleLink('/xiaohongshu-calendar')" class="back-link">
          查看发布安排
        </NuxtLink>
      </div>
    </div>

    <el-card shadow="never" class="pwd-card">
      <div class="pwd-row">
        <span class="pwd-label">提交密码</span>
        <el-input
          v-model="submitPassword"
          type="password"
          placeholder="归类、编辑、删除都需要"
          show-password
          class="pwd-input"
          @blur="rememberPassword"
        />
      </div>
    </el-card>

    <el-tabs v-model="tab" class="inbox-tabs">
      <el-tab-pane :label="`待分类笔记（${posts.length}）`" name="posts">
        <div v-if="loadingPosts" class="hint">加载中…</div>
        <template v-else>
          <p v-if="!posts.length" class="hint">
            暂无待分类笔记。去「添加发布安排」录入内容后，就会出现在这里等归类。
          </p>

          <div v-for="item in posts" :key="item.id" class="post-card">
            <div class="post-card-top">
              <span class="post-time">提交于 {{ formatTime(item.submittedAt) }}</span>
              <div class="post-actions">
                <el-button size="small" type="primary" @click="openClassify(item)">归类</el-button>
                <el-button size="small" @click="openEdit(item)">编辑</el-button>
                <el-button size="small" type="danger" plain @click="removePost(item)">删除</el-button>
              </div>
            </div>

            <p v-if="item.posterText" class="post-poster">{{ item.posterText }}</p>
            <p class="post-title">{{ item.title || '（无标题）' }}</p>
            <div v-if="item.images.length" class="post-images">
              <img
                v-for="(img, i) in item.images"
                :key="i"
                :src="img"
                class="post-thumb"
                alt="配图"
                @click="openPreview(item.images, i)"
              />
            </div>
            <p v-if="item.content" class="post-content">{{ item.content }}</p>
          </div>
        </template>
      </el-tab-pane>

      <el-tab-pane :label="`链接收藏（${links.length}）`" name="links">
        <el-card shadow="never" class="link-form">
          <el-input
            v-model="linkUrl"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="粘贴小红书笔记链接；也可以直接粘贴整段分享文案，会自动提取链接"
            class="link-input"
          />
          <div class="link-form-row">
            <el-input v-model="linkNote" placeholder="备注（选填）：为什么收藏" maxlength="200" />
            <el-button
              type="primary"
              :loading="savingLink"
              :disabled="!linkUrl.trim()"
              @click="createLink"
            >
              收藏
            </el-button>
          </div>
        </el-card>

        <div v-if="loadingLinks" class="hint">加载中…</div>
        <template v-else>
          <p v-if="!links.length" class="hint">还没有收藏的链接，刷到好笔记时把链接存进来。</p>
          <div v-for="item in links" :key="item.id" class="link-item">
            <div class="link-main">
              <a :href="item.url" target="_blank" rel="noopener" class="link-url">{{ item.url }}</a>
              <p v-if="item.note" class="link-note">{{ item.note }}</p>
            </div>
            <div class="link-actions">
              <span class="link-time">{{ formatTime(item.createdAt) }}</span>
              <el-button size="small" @click="copyText(item.url)">复制</el-button>
              <el-button size="small" type="danger" plain @click="removeLink(item)">删除</el-button>
            </div>
          </div>
        </template>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="classifyVisible" title="归类这条笔记" width="min(420px, 92vw)">
      <el-form label-position="top">
        <el-form-item label="号别" required>
          <el-select v-model="classifyForm.student" placeholder="选择号别" class="field-full">
            <el-option
              v-for="opt in STUDENT_TABS"
              :key="opt.name"
              :label="opt.label"
              :value="opt.name"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="周几" required>
          <el-select v-model="classifyForm.weekday" placeholder="选择周几" class="field-full">
            <el-option
              v-for="opt in WEEKDAY_OPTIONS"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>
        <p class="dialog-tip">时段会按这条笔记的提交时间自动推断</p>
      </el-form>
      <template #footer>
        <el-button @click="classifyVisible = false">取消</el-button>
        <el-button type="primary" :loading="classifying" @click="doClassify">确定归类</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="editVisible" title="编辑笔记" width="min(640px, 94vw)">
      <el-form label-position="top">
        <el-form-item label="大字报文字">
          <el-input v-model="editForm.posterText" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" maxlength="50" show-word-limit />
        </el-form-item>
        <el-form-item label="标题">
          <el-input v-model="editForm.title" type="textarea" :autosize="{ minRows: 1, maxRows: 3 }" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item label="文案">
          <el-input v-model="editForm.content" type="textarea" :autosize="{ minRows: 6, maxRows: 16 }" maxlength="1000" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingEdit" @click="saveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-image-viewer
      v-if="previewVisible"
      :url-list="previewImages"
      :initial-index="previewIndex"
      @close="previewVisible = false"
    />
  </div>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { STUDENT_TABS, type Student } from '~/data/xhsStudents'
import { WEEKDAY_OPTIONS, type Weekday } from '~/utils/xhsWeekday'
import { publicApi } from '~/utils/publicApi'

definePageMeta({
  layout: 'plain'
})

useHead({
  title: '待分类 · 链接收藏',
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

const tab = ref<'posts' | 'links'>('posts')

interface InboxPost {
  id: number
  posterText: string
  title: string
  content: string
  images: string[]
  submittedAt: string
}

interface InboxLink {
  id: number
  url: string
  note: string
  createdAt: string
}

const posts = ref<InboxPost[]>([])
const links = ref<InboxLink[]>([])
const loadingPosts = ref(false)
const loadingLinks = ref(false)

/** 后端存的是 UTC 时间字符串，统一转成北京时间展示 */
const formatTime = (raw: string) => {
  if (!raw) return '时间未知'
  const dt = new Date(`${raw.replace(' ', 'T')}Z`)
  if (Number.isNaN(dt.getTime())) return raw
  const bj = new Date(dt.getTime() + 8 * 3600 * 1000)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${bj.getUTCFullYear()}-${pad(bj.getUTCMonth() + 1)}-${pad(bj.getUTCDate())} ${pad(bj.getUTCHours())}:${pad(bj.getUTCMinutes())}`
}

const requirePassword = () => {
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码')
    return false
  }
  return true
}

const loadPosts = async () => {
  loadingPosts.value = true
  try {
    const res = await publicApi.get<any>('/xhs-posts?unclassified=1')
    posts.value = (res.data || []).map((item: any) => ({
      id: item.id,
      posterText: item.poster_text || '',
      title: item.title || '',
      content: item.content || '',
      images: Array.isArray(item.images) ? item.images : [],
      submittedAt: item.submitted_at || item.created_at || ''
    }))
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '加载待分类笔记失败')
  } finally {
    loadingPosts.value = false
  }
}

const loadLinks = async () => {
  loadingLinks.value = true
  try {
    const res = await publicApi.get<any>('/xhs-links')
    links.value = (res.data || []).map((item: any) => ({
      id: item.id,
      url: item.url || '',
      note: item.note || '',
      createdAt: item.created_at || ''
    }))
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '加载收藏链接失败')
  } finally {
    loadingLinks.value = false
  }
}

// ───────── 归类 ─────────
const classifyVisible = ref(false)
const classifying = ref(false)
const classifyTarget = ref<InboxPost | null>(null)
const classifyForm = reactive<{ student: Student | ''; weekday: Weekday | '' }>({
  student: '',
  weekday: ''
})

const openClassify = (item: InboxPost) => {
  classifyTarget.value = item
  classifyForm.student = ''
  classifyForm.weekday = ''
  classifyVisible.value = true
}

const doClassify = async () => {
  const target = classifyTarget.value
  if (!target) return
  if (!requirePassword()) return
  if (!classifyForm.student || !classifyForm.weekday) {
    ElMessage.warning('请选择号别和周几')
    return
  }
  classifying.value = true
  rememberPassword()
  try {
    const res = await publicApi.post<any>(`/xhs-posts/${target.id}/classify`, {
      student: classifyForm.student,
      weekday: classifyForm.weekday,
      submit_password: submitPassword.value
    })
    if (res.code === 200) {
      ElMessage.success('已归类')
      classifyVisible.value = false
      await loadPosts()
    } else {
      ElMessage.error(res.msg || '归类失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '归类失败')
  } finally {
    classifying.value = false
  }
}

// ───────── 编辑 / 删除 ─────────
const editVisible = ref(false)
const savingEdit = ref(false)
const editTargetId = ref(0)
const editForm = reactive({ posterText: '', title: '', content: '' })

const openEdit = (item: InboxPost) => {
  editTargetId.value = item.id
  editForm.posterText = item.posterText
  editForm.title = item.title
  editForm.content = item.content
  editVisible.value = true
}

const saveEdit = async () => {
  if (!requirePassword()) return
  const target = posts.value.find((p) => p.id === editTargetId.value)
  if (!target) return
  savingEdit.value = true
  rememberPassword()
  try {
    const res = await publicApi.post<any>('/xhs-posts', {
      id: editTargetId.value,
      poster_text: editForm.posterText,
      title: editForm.title,
      content: editForm.content,
      images: target.images,
      submit_password: submitPassword.value
    })
    if (res.code === 200) {
      ElMessage.success('已保存')
      editVisible.value = false
      await loadPosts()
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '保存失败')
  } finally {
    savingEdit.value = false
  }
}

const removePost = async (item: InboxPost) => {
  if (!requirePassword()) return
  try {
    await ElMessageBox.confirm('删除后无法恢复，确认删除这条待分类笔记？', '删除确认', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    const res = await publicApi.post<any>(`/xhs-posts/${item.id}/delete`, {
      submit_password: submitPassword.value
    })
    if (res.code === 200) {
      ElMessage.success('已删除')
      await loadPosts()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '删除失败')
  }
}

// ───────── 链接收藏 ─────────
const linkUrl = ref('')
const linkNote = ref('')
const savingLink = ref(false)

const createLink = async () => {
  if (!requirePassword()) return
  savingLink.value = true
  rememberPassword()
  try {
    const res = await publicApi.post<any>('/xhs-links', {
      url: linkUrl.value,
      note: linkNote.value,
      submit_password: submitPassword.value
    })
    if (res.code === 200) {
      ElMessage.success('已收藏')
      linkUrl.value = ''
      linkNote.value = ''
      await loadLinks()
    } else {
      ElMessage.error(res.msg || '收藏失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '收藏失败')
  } finally {
    savingLink.value = false
  }
}

const removeLink = async (item: InboxLink) => {
  if (!requirePassword()) return
  try {
    await ElMessageBox.confirm('确认删除这条收藏链接？', '删除确认', {
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch {
    return
  }
  try {
    const res = await publicApi.post<any>(`/xhs-links/${item.id}/delete`, {
      submit_password: submitPassword.value
    })
    if (res.code === 200) {
      ElMessage.success('已删除')
      await loadLinks()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '删除失败')
  }
}

const copyText = async (text: string) => {
  if (!text) return
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('已复制')
  } catch {
    ElMessage.warning('复制失败，请手动复制')
  }
}

// ───────── 配图预览 ─────────
const previewVisible = ref(false)
const previewImages = ref<string[]>([])
const previewIndex = ref(0)

const openPreview = (images: string[], index: number) => {
  previewImages.value = images
  previewIndex.value = index
  previewVisible.value = true
}

onMounted(async () => {
  await Promise.all([loadPosts(), loadLinks()])
})
</script>

<style scoped>
.inbox-page {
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

.header-links {
  display: flex;
  align-items: center;
  gap: 0.85rem;
}

.back-link {
  color: #667eea;
  text-decoration: none;
  font-size: 0.9rem;
  white-space: nowrap;
  flex-shrink: 0;
}

.back-link:hover {
  text-decoration: underline;
}

.pwd-card {
  border-radius: 12px;
}

.pwd-card :deep(.el-card__body) {
  padding: 0.75rem 1rem;
}

.pwd-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.pwd-label {
  font-size: 0.9rem;
  color: #606266;
  white-space: nowrap;
}

.pwd-input {
  max-width: 320px;
}

.inbox-tabs :deep(.el-tabs__header) {
  margin-bottom: 0.75rem;
}

.hint {
  margin: 0.5rem 0;
  color: #909399;
  font-size: 0.9rem;
  line-height: 1.6;
}

.post-card {
  border: 1px solid #eef0f7;
  border-radius: 12px;
  padding: 0.85rem 1rem;
  margin-bottom: 0.85rem;
  background: #fff;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.post-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.post-time {
  font-size: 0.8rem;
  color: #a0a4b0;
}

.post-actions {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.post-poster {
  margin: 0;
  padding: 0.35rem 0.6rem;
  background: #fff7f8;
  border-left: 3px solid #ff2442;
  border-radius: 6px;
  font-size: 0.85rem;
  color: #ff2442;
  white-space: pre-wrap;
}

.post-title {
  margin: 0;
  font-size: 1rem;
  font-weight: 600;
  color: #303133;
  white-space: pre-wrap;
  line-height: 1.5;
}

.post-images {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.post-thumb {
  width: 74px;
  height: 74px;
  object-fit: cover;
  border-radius: 8px;
  cursor: zoom-in;
  border: 1px solid #eef0f7;
}

.post-content {
  margin: 0;
  font-size: 0.88rem;
  color: #606266;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 6;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.link-form {
  border-radius: 12px;
  margin-bottom: 0.85rem;
}

.link-form :deep(.el-card__body) {
  padding: 0.85rem 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.link-form-row {
  display: flex;
  gap: 0.6rem;
  align-items: center;
}

.link-item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.7rem 0.9rem;
  border: 1px solid #eef0f7;
  border-radius: 10px;
  margin-bottom: 0.6rem;
  background: #fff;
}

.link-main {
  min-width: 0;
  flex: 1;
}

.link-url {
  color: #667eea;
  font-size: 0.85rem;
  word-break: break-all;
  text-decoration: none;
}

.link-url:hover {
  text-decoration: underline;
}

.link-note {
  margin: 0.3rem 0 0;
  font-size: 0.85rem;
  color: #606266;
  line-height: 1.5;
}

.link-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
}

.link-time {
  font-size: 0.75rem;
  color: #a0a4b0;
  white-space: nowrap;
}

.dialog-tip {
  margin: 0;
  color: #909399;
  font-size: 0.8rem;
}

.field-full {
  width: 100%;
}

@media (max-width: 768px) {
  .inbox-page {
    padding: 0.4rem 0 1.5rem;
    gap: 0.75rem;
  }

  .page-title {
    font-size: 1.15rem;
  }

  .pwd-row {
    flex-direction: column;
    align-items: stretch;
    gap: 0.4rem;
  }

  .pwd-input {
    max-width: 100%;
  }

  .post-card {
    padding: 0.7rem 0.75rem;
  }

  .post-card-top {
    flex-direction: column;
    align-items: flex-start;
  }

  .post-actions {
    width: 100%;
  }

  .link-item {
    flex-direction: column;
    align-items: stretch;
  }

  .link-actions {
    justify-content: flex-end;
    flex-wrap: wrap;
  }

  .link-form-row {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
