<template>
  <div class="calendar-page">
    <div class="page-header">
      <h2 class="page-title">发小红书安排</h2>
      <div class="header-actions">
        <NuxtLink to="/xiaohongshu-inbox" class="header-link">待分类 / 收藏</NuxtLink>
        <NuxtLink to="/xhs-schedule" class="header-link">添加发布安排</NuxtLink>
      </div>
    </div>

    <el-tabs
      v-model="student"
      class="student-tabs"
    >
      <el-tab-pane
        v-for="group in studentGroups"
        :key="group.student"
        :label="studentLabel(group.student)"
        :name="group.student"
      >
        <div class="week-wrapper">
          <XhsWeekdayPicker
            :selected-weekday="weekday"
            :marked-weekdays="markedWeekdays"
            @select="handleWeekdaySelect"
          />
        </div>

        <div class="schedule-panel">
          <h3 class="schedule-title">{{ studentLabel(group.student) }} · {{ weekdayTitle }} 发布安排</h3>

          <div v-if="loading" class="panel-loading">加载中...</div>

          <div v-else class="period-tabs-wrap">
            <div class="timeline">
              <template v-if="timelineGroups[group.student]?.length">
                <div
                  v-for="bucket in timelineGroups[group.student]"
                  :key="bucket.date"
                  class="timeline-bucket"
                >
                  <div class="timeline-date">{{ formatTimelineDate(bucket.date) }}</div>
                  <button
                    v-for="post in bucket.items"
                    :key="'tl-' + post.id"
                    type="button"
                    class="timeline-item"
                    :class="{ 'is-active': activePostId === post.id }"
                    @click="selectPost(post)"
                  >
                    <span class="timeline-dot" />
                    <span class="timeline-time">{{ timelineTime(post) }}</span>
                    <span class="timeline-title">{{ post.title || post.posterText || '未命名笔记' }}</span>
                    <span class="timeline-metrics">
                      <span class="metric">👁 {{ formatMetric(post.views) }}</span>
                      <span class="metric">❤️ {{ formatMetric(post.likes) }}</span>
                      <span class="metric">💬 {{ formatMetric(post.comments) }}</span>
                    </span>
                    <span
                      class="status-badge"
                      :class="post.isPublished ? 'is-published' : 'is-pending'"
                    >
                      {{ post.isPublished ? '已发布' : '未发布' }}
                    </span>
                  </button>
                </div>
              </template>
              <p v-else class="timeline-empty">本周该分类暂无已保存笔记</p>
            </div>

            <div
              v-for="{ period, post } in panelPosts"
              :key="'panel-' + period"
              v-show="periodForStudent(group.student) === period"
              class="period-panel"
            >
              <div class="post-view">
                <div class="post-view-top">
                  <el-switch
                    v-if="editing"
                    v-model="editForm.isPublished"
                    active-text="已发布"
                    inactive-text="未发布"
                    inline-prompt
                    style="--el-switch-on-color: #22c55e"
                  />
                  <span
                    v-else
                    class="status-badge"
                    :class="post.isPublished ? 'is-published' : 'is-pending'"
                  >
                    {{ post.isPublished ? '已发布' : '未发布' }}
                  </span>
                </div>

                <div class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">大字报文字</span>
                    <el-button
                      v-if="!editing && post.posterText"
                      class="copy-btn"
                      type="primary"
                      size="small"
                      plain
                      @click="copyText(post.posterText, '大字报文字')"
                    >
                      点击复制
                    </el-button>
                  </div>
                  <el-input
                    v-if="editing"
                    v-model="editForm.posterText"
                    type="textarea"
                    :autosize="{ minRows: 2, maxRows: 4 }"
                    maxlength="50"
                    show-word-limit
                    placeholder="配图醒目短句，可换行"
                  />
                  <template v-else>
                    <p
                      v-if="post.posterText"
                      class="view-text poster-text copyable"
                      title="点击复制大字报文字"
                      @click="copyText(post.posterText, '大字报文字')"
                    >
                      {{ post.posterText }}
                    </p>
                    <p v-else class="view-text view-empty-block">暂无大字报文字</p>
                  </template>
                </div>

                <div class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">标题</span>
                    <el-button
                      v-if="!editing && post.title"
                      class="copy-btn"
                      type="primary"
                      size="small"
                      plain
                      @click="copyText(post.title, '标题')"
                    >
                      点击复制
                    </el-button>
                  </div>
                  <el-input
                    v-if="editing"
                    v-model="editForm.title"
                    type="textarea"
                    :autosize="{ minRows: 1, maxRows: 3 }"
                    maxlength="200"
                    show-word-limit
                    placeholder="笔记标题"
                  />
                  <template v-else>
                    <p
                      v-if="post.title"
                      class="view-text title-text copyable"
                      title="点击复制标题"
                      @click="copyText(post.title, '标题')"
                    >
                      {{ post.title }}
                    </p>
                    <p v-else class="view-text view-empty-block">暂无标题</p>
                  </template>
                </div>

                <div class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">配图</span>
                    <div v-if="!editing && post.images && post.images.length" class="view-label-actions">
                      <el-button
                        class="copy-btn"
                        type="primary"
                        size="small"
                        plain
                        :loading="downloadingImages"
                        @click="downloadAllImages(post.images)"
                      >
                        一键下载全部
                      </el-button>
                    </div>
                  </div>

                  <div v-if="editing" class="image-preview">
                    <div v-for="(img, i) in editForm.images" :key="'e' + i" class="thumb-wrap">
                      <span class="thumb-index">{{ i + 1 }}</span>
                      <img
                        :src="img"
                        class="preview-thumb"
                        alt="配图"
                        @click="openImagePreview(editForm.images, i)"
                      />
                      <button type="button" class="thumb-remove" @click="removeEditImage(i)">×</button>
                    </div>
                    <label v-if="editForm.images.length < 18" class="thumb-add">
                      <input
                        type="file"
                        accept="image/*"
                        multiple
                        hidden
                        @change="handleEditImageUpload"
                      />
                      <span v-if="uploadingEditImage">上传中…</span>
                      <span v-else>+ 添加</span>
                    </label>
                  </div>

                  <template v-else>
                    <template v-if="post.images && post.images.length">
                      <p class="image-hint">📌 点击配图全屏预览；「一键下载全部」按日期时间建文件夹保存到桌面</p>
                      <div class="image-preview">
                        <div
                          v-for="(img, i) in post.images"
                          :key="i"
                          class="thumb-wrap"
                        >
                          <span class="thumb-index">{{ i + 1 }}</span>
                          <img
                            :src="img"
                            class="preview-thumb"
                            alt="配图"
                            @click="openImagePreview(post.images, i)"
                          />
                        </div>
                      </div>
                    </template>
                    <p v-else class="view-text view-empty-block">暂无配图</p>
                  </template>
                </div>

                <div class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">文案</span>
                    <div v-if="!editing && post.content" class="view-label-actions">
                      <el-button
                        class="copy-btn"
                        type="primary"
                        size="small"
                        plain
                        @click="copyText(post.content, '文案')"
                      >
                        点击复制
                      </el-button>
                      <el-button
                        class="copy-btn"
                        type="primary"
                        size="small"
                        plain
                        @click="openRewriteDialog(post)"
                      >
                        一键二创
                      </el-button>
                    </div>
                  </div>
                  <el-input
                    v-if="editing"
                    v-model="editForm.content"
                    type="textarea"
                    :autosize="{ minRows: 8, maxRows: 24 }"
                    maxlength="1000"
                    show-word-limit
                    placeholder="笔记正文"
                  />
                  <template v-else>
                    <p
                      v-if="post.content"
                      class="view-text view-content copyable"
                      title="点击复制文案"
                      @click="copyText(post.content, '文案')"
                    >
                      {{ post.content }}
                    </p>
                    <p v-else class="view-text view-empty-block">暂无文案</p>
                  </template>
                </div>

                <div class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">上线链接</span>
                    <el-button
                      v-if="!editing && post.onlineUrl"
                      class="copy-btn"
                      type="primary"
                      size="small"
                      plain
                      @click="copyText(post.onlineUrl, '上线链接')"
                    >
                      点击复制
                    </el-button>
                  </div>
                  <el-input
                    v-if="editing"
                    v-model="editForm.onlineUrl"
                    placeholder="选填，如 https://www.xiaohongshu.com/explore/xxx"
                    maxlength="500"
                    show-word-limit
                  />
                  <template v-else>
                    <a
                      v-if="post.onlineUrl"
                      class="online-link"
                      :href="post.onlineUrl"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {{ post.onlineUrl }}
                    </a>
                    <p v-else class="view-text view-empty-block">暂无上线链接</p>
                  </template>
                </div>

                <div v-if="editing" class="view-item">
                  <div class="view-label-row">
                    <span class="view-label">互动数据</span>
                    <span class="metric-hint">选填，可随时更新</span>
                  </div>
                  <div class="metric-inputs">
                    <el-input v-model.number="editForm.views" type="number" min="0" placeholder="访问量">
                      <template #prepend>👁 访问</template>
                    </el-input>
                    <el-input v-model.number="editForm.likes" type="number" min="0" placeholder="点赞数">
                      <template #prepend>❤️ 点赞</template>
                    </el-input>
                    <el-input v-model.number="editForm.comments" type="number" min="0" placeholder="评论数">
                      <template #prepend>💬 评论</template>
                    </el-input>
                  </div>
                </div>

              </div>
            </div>
          </div>

          <div class="push-draft-footer">
            <div class="push-draft-target">
              <span>当前：{{ studentLabel(selectedPost.student) }}</span>
              <el-input
                v-model="submitPassword"
                type="password"
                size="small"
                placeholder="提交密码"
                show-password
                class="edit-password-input"
                @blur="rememberPassword"
              />
            </div>
            <div class="footer-actions">
              <template v-if="editing">
                <el-button :disabled="savingEdit || deletingPost" @click="cancelEdit">取消</el-button>
                <el-button
                  type="primary"
                  :loading="savingEdit"
                  :disabled="deletingPost"
                  @click="saveEdit"
                >
                  保存
                </el-button>
              </template>
              <template v-else>
                <el-button
                  type="primary"
                  plain
                  :disabled="!selectedPost.id"
                  @click="startEdit"
                >
                  编辑
                </el-button>
                <el-button
                  type="danger"
                  plain
                  :disabled="!selectedPost.id"
                  :loading="deletingPost"
                  @click="handleDelete"
                >
                  删除
                </el-button>
              </template>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog
      v-model="pushDialogVisible"
      title="推送小红书草稿"
      width="min(520px, 92vw)"
      :show-close="!pushing"
      :close-on-click-modal="false"
      :close-on-press-escape="!pushing"
    >
      <div v-if="pushTarget" class="push-dialog-target">
        {{ weekdayTitle }} · {{ studentLabel(pushTarget.student) }}
      </div>

      <el-alert type="warning" :closable="false" show-icon class="push-prereq">
        <template #title>推送前请先准备 Chrome（只需做一次）</template>
        <div class="push-prereq-body">
          <p>1. 完全退出 Chrome（Cmd+Q），再在终端执行下面这条命令启动带调试端口的 Chrome：</p>
          <div class="push-prereq-cmd">
            <code>open -na "Google Chrome" --args --remote-debugging-port=9222</code>
            <el-button size="small" text @click="copyChromeCmd">复制</el-button>
          </div>
          <p>2. 在 Chrome 里打开小红书创作页（creator.xiaohongshu.com/publish/publish），登录好账号。</p>
          <p>3. 回这里点「开始推送」，内容会直接填到那个创作页里，不会新开浏览器。</p>
        </div>
      </el-alert>

      <p class="push-dialog-tip">
        先一次性上传全部配图，再填写标题和正文。不会点击「存草稿」或「发布」，完成后请自己核对。
      </p>

      <el-form label-position="top" @submit.prevent>
        <el-form-item v-if="needSubmitPassword" label="提交密码" required>
          <el-input
            v-model="submitPassword"
            type="password"
            placeholder="请输入提交密码"
            show-password
            :disabled="pushing"
            @blur="rememberPassword"
          />
        </el-form-item>
      </el-form>

      <div v-if="pushing" class="push-progress">
        正在逐张上传配图并填写内容，请勿重复操作或关闭浏览器...
      </div>
      <el-alert
        v-if="pushResultMessage"
        :title="pushResultMessage"
        :type="pushAlertType"
        :closable="false"
        show-icon
        class="push-result"
      />

      <template #footer>
        <el-button :disabled="pushing" @click="pushDialogVisible = false">关闭</el-button>
        <el-button
          type="primary"
          :loading="pushing"
          :disabled="!canStartPush"
          @click="handlePushDraft"
        >
          {{ pushStatus === 'filled' ? '填写完成' : '开始推送' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="rewriteVisible"
      title="一键二创"
      width="min(560px, 92vw)"
      :show-close="!rewriting && !savingRewrite"
      :close-on-click-modal="!rewriting && !savingRewrite"
      :close-on-press-escape="!rewriting && !savingRewrite"
    >
      <div v-if="rewriteTarget" class="rewrite-target">
        {{ studentLabel(rewriteTarget.student) }}
      </div>
      <p class="rewrite-tip">
        基于当前文案生成新版本，生成结果可自行编辑，确认后保存到本条安排。
      </p>
      <el-input
        v-model="rewritePrompt"
        type="textarea"
        :autosize="{ minRows: 3, maxRows: 6 }"
        maxlength="200"
        show-word-limit
        placeholder="例如：改写成更口语、更有情绪的开头，保留结尾的话题标签"
        :disabled="rewriting || savingRewrite"
      />

      <div v-if="rewriteResult" class="rewrite-result">
        <div class="rewrite-result-head">
          <span>二创结果（可编辑）</span>
          <el-button size="small" text @click="copyText(rewriteResult, '二创结果')">复制</el-button>
        </div>
        <el-input
          v-model="rewriteResult"
          type="textarea"
          :autosize="{ minRows: 6, maxRows: 14 }"
          maxlength="1000"
          show-word-limit
          :disabled="savingRewrite"
        />
        <div class="rewrite-password">
          <span class="rewrite-password-label">提交密码</span>
          <el-input
            v-model="submitPassword"
            type="password"
            placeholder="保存需要提交密码"
            show-password
            :disabled="savingRewrite"
            @blur="rememberPassword"
          />
        </div>
      </div>

      <template #footer>
        <el-button :disabled="rewriting || savingRewrite" @click="rewriteVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="rewriting"
          :disabled="!rewritePrompt.trim() || savingRewrite"
          @click="doRewrite"
        >
          生成
        </el-button>
        <el-button
          v-if="rewriteResult"
          type="success"
          :loading="savingRewrite"
          :disabled="rewriting"
          @click="saveRewrite"
        >
          保存到本条安排
        </el-button>
      </template>
    </el-dialog>

    <!-- 全屏配图预览 -->
    <ClientOnly>
      <Teleport to="body">
        <div
          v-if="previewVisible"
          class="image-viewer"
          @click.self="closeImagePreview"
        >
          <div class="viewer-toolbar">
            <span v-if="previewImages.length > 1" class="viewer-counter">
              {{ previewIndex + 1 }} / {{ previewImages.length }}
            </span>
            <span v-if="isMobile" class="viewer-tip">左右滑动切换 · 长按保存</span>
            <div class="viewer-actions">
              <button
                v-if="isMobile"
                type="button"
                class="viewer-save-btn"
                @click.stop="savePreviewImage"
              >
                存相册
              </button>
              <button
                type="button"
                class="viewer-close-btn"
                aria-label="关闭"
                @click.stop="closeImagePreview"
              >
                ✕
              </button>
            </div>
          </div>

          <div
            class="viewer-stage"
            @touchstart.passive="onViewerTouchStart"
            @touchend="onViewerTouchEnd"
          >
            <button
              v-if="previewImages.length > 1"
              type="button"
              class="viewer-nav viewer-prev"
              aria-label="上一张"
              @click.stop="shiftPreview(-1)"
            >
              ‹
            </button>

            <img
              v-if="previewImages[previewIndex]"
              :key="previewIndex"
              :src="previewImages[previewIndex]"
              class="viewer-img"
              alt="配图预览"
              @click.stop
            />

            <button
              v-if="previewImages.length > 1"
              type="button"
              class="viewer-nav viewer-next"
              aria-label="下一张"
              @click.stop="shiftPreview(1)"
            >
              ›
            </button>
          </div>
        </div>
      </Teleport>
    </ClientOnly>
  </div>
</template>

<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  type Student,
  STUDENT_ORDER,
  studentLabel
} from '~/data/xhsStudents'
import { extFromImageUrl, saveImageToDevice } from '~/utils/saveImage'
import { publicApi } from '~/utils/publicApi'
import { type Weekday, weekdayLabel, weekdayFromDate } from '~/utils/xhsWeekday'
import {
  pushXhsPostDraft,
  type XhsDraftPushResult
} from '~/utils/xhsPostsApi'

definePageMeta({
  layout: 'plain'
})

type Period = 'morning' | 'noon' | 'evening' | 'night' | 'late_night'

interface PostView {
  id: number
  // 记录自身的排期星期（与按创建日期分组的筛选星期可能不同，保存时必须用这个）
  weekday: string
  student: Student
  period: Period
  posterText: string
  title: string
  isHot: boolean
  images: string[]
  content: string
  products: string[]
  onlineUrl: string
  isPublished: boolean
  views: number
  likes: number
  comments: number
  createdAt: string
  // 内容提交到本项目的时间（已转北京时间），时间轴展示与排序都用它
  submittedAt: string
}

const periodOrder: Period[] = ['morning', 'noon', 'evening', 'night', 'late_night']

const selectPeriod = (stu: Student, p: Period, event?: Event) => {
  student.value = stu
  period.value = p
  const btn = event?.currentTarget as HTMLElement | undefined
  btn?.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' })
}

const studentOrder = STUDENT_ORDER

const isMobile = useIsMobile()
const {
  weekday,
  student,
  period,
  markedWeekdays,
  scheduleLink,
  loadMarkedWeekdays
} = useXhsScheduleFilters()

const weekdayTitle = computed(() => weekdayLabel(weekday.value))

// 各账号在当前会话内记住上次查看的时段；URL 保存当前激活账号的时段
const periodByStudent = reactive<Record<Student, Period>>(
  Object.fromEntries(
    STUDENT_ORDER.map((s) => [s, 'morning' as Period])
  ) as Record<Student, Period>
)
periodByStudent[student.value] = period.value

const periodForStudent = (stu: Student) =>
  stu === student.value ? period.value : periodByStudent[stu]

watch(period, (p) => {
  periodByStudent[student.value] = p
})

watch(student, (stu) => {
  period.value = periodByStudent[stu] || 'morning'
})

const loading = ref(false)
const previewVisible = ref(false)
const previewImages = ref<string[]>([])
const previewIndex = ref(0)

// 当天的发布内容（只读）
const dayPosts = ref<PostView[]>([])

const emptyPostView = (student: Student, period: Period): PostView => ({
  id: 0,
  weekday: '',
  student,
  period,
  posterText: '',
  title: '',
  isHot: false,
  images: [],
  content: '',
  products: [],
  onlineUrl: '',
  isPublished: false,
  views: 0,
  likes: 0,
  comments: 0,
  createdAt: '',
  submittedAt: ''
})

// 号别 × 五个时段始终展示，无数据时用空占位
// 只取「提交时间落在当前所选周几」的笔记，避免按排期字段错位
const postsInSelectedWeekday = computed(() => {
  const current = weekday.value
  return dayPosts.value.filter((post) => {
    const date = (post.submittedAt || '').slice(0, 10)
    return Boolean(date) && weekdayFromDate(date) === current
  })
})

const studentGroups = computed(() =>
  studentOrder.map((student) => ({
    student,
    posts: periodOrder.map((period) => {
      const found = postsInSelectedWeekday.value.find(
        (p) => p.student === student && p.period === period
      )
      return found || emptyPostView(student, period)
    })
  }))
)

/** 后端时间戳是 UTC（datetime.utcnow），统一转成北京时间再展示与归类 */
const toBeijing = (ts: string) => {
  const m = (ts || '').match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/)
  if (!m) return ts || ''
  const utcMs = Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6])
  const dt = new Date(utcMs + 8 * 60 * 60 * 1000)
  return `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, '0')}-${String(dt.getUTCDate()).padStart(2, '0')} ${String(dt.getUTCHours()).padStart(2, '0')}:${String(dt.getUTCMinutes()).padStart(2, '0')}:${String(dt.getUTCSeconds()).padStart(2, '0')}`
}

/** 日期分组标题：2026年12月23日（不显示星期，避免与上方筛选的周几混淆） */
const formatTimelineDate = (date: string) => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return date
  const [y, m, d] = date.split('-')
  return `${y}年${Number(m)}月${Number(d)}日`
}

/** 时间轴上的提交时刻 HH:mm（北京时间） */
const timelineTime = (post: PostView) => (post.submittedAt || '').slice(11, 16) || '--:--'

const hasPostContent = (post: PostView) =>
  Boolean(post.title.trim() || post.content.trim() || post.posterText.trim() || post.images.length)

/** 各分类下的全部笔记按提交时间倒序、再按提交日期分组（不再受时段唯一限制） */
const timelineGroups = computed(() => {
  const grouped: Record<string, { date: string; items: PostView[] }[]> = {}
  for (const name of studentOrder) {
    const buckets: { date: string; items: PostView[] }[] = []
    const filled = postsInSelectedWeekday.value
      .filter((post) => post.student === name && hasPostContent(post))
      .sort((a, b) => (b.submittedAt || '').localeCompare(a.submittedAt || ''))
    for (const post of filled) {
      const date = (post.submittedAt || '').slice(0, 10) || '未记录日期'
      const last = buckets[buckets.length - 1]
      if (last && last.date === date) last.items.push(post)
      else buckets.push({ date, items: [post] })
    }
    grouped[name] = buckets
  }
  return grouped
})

/** 从时间轴点选的具体笔记 id（同一时段可能有多条） */
const activePostId = ref<number | null>(null)

const studentWeekdayPosts = computed(() =>
  postsInSelectedWeekday.value
    .filter((post) => post.student === student.value)
    .sort((a, b) => (b.submittedAt || '').localeCompare(a.submittedAt || ''))
)

const selectedPost = computed<PostView>(() => {
  const list = studentWeekdayPosts.value
  const byId = activePostId.value
    ? list.find((item) => item.id === activePostId.value)
    : undefined
  if (byId) return byId
  return list.find((item) => item.period === period.value)
    || emptyPostView(student.value, period.value)
})

const selectPost = (post: PostView) => {
  activePostId.value = post.id || null
  // 先写记忆表，避免 student 的 watcher 用旧时段覆盖当前点击的时段
  periodByStudent[post.student] = post.period
  student.value = post.student
  period.value = post.period
  editing.value = false
}

/** 详情面板：用当前选中笔记替换对应时段，保证同段多条也能正确展示 */
const panelPosts = computed(() => {
  const base = periodOrder.map((p) => ({
    period: p,
    post: studentWeekdayPosts.value.find((item) => item.period === p)
      || emptyPostView(student.value, p)
  }))
  const sel = selectedPost.value
  if (sel.id) {
    const hit = base.find((item) => item.period === sel.period)
    if (hit) hit.post = sel
  }
  return base
})

const canPushDraft = computed(() => {
  const post = selectedPost.value
  return Boolean(post.id > 0 && post.title.trim() && post.content.trim())
})

const pushDisabledReason = computed(() => {
  const post = selectedPost.value
  if (!post.id) return '当前时段暂无发布安排'
  const missing = [
    ['标题', post.title],
    ['文案', post.content]
  ].filter(([, value]) => !value.trim()).map(([label]) => label)
  return missing.length ? `请先补充：${missing.join('、')}` : ''
})

type PushStatus = '' | XhsDraftPushResult['status'] | 'error'

const pushDialogVisible = ref(false)
const pushTarget = ref<PostView | null>(null)
const pushing = ref(false)
const pushStatus = ref<PushStatus>('')
const pushResultMessage = ref('')
const needSubmitPassword = ref(false)
const { submitPassword, rememberPassword } = useXhsSubmitPassword()

const CHROME_CDP_CMD = 'open -na "Google Chrome" --args --remote-debugging-port=9222'
const copyChromeCmd = async () => {
  try {
    await navigator.clipboard.writeText(CHROME_CDP_CMD)
    ElMessage.success('已复制到剪贴板，粘贴到终端执行即可')
  } catch {
    ElMessage.warning('复制失败，请手动选中命令行复制')
  }
}

const canStartPush = computed(() => Boolean(
  pushTarget.value
  && !pushing.value
  && pushStatus.value !== 'filled'
  && (!needSubmitPassword.value || submitPassword.value.trim())
))

const pushAlertType = computed<'success' | 'warning' | 'error' | 'info'>(() => {
  if (pushStatus.value === 'filled') return 'success'
  if (pushStatus.value === 'need_login' || pushStatus.value === 'partial') return 'warning'
  if (pushStatus.value === 'error') return 'error'
  return 'info'
})

const openPushDraftDialog = async () => {
  if (!canPushDraft.value) {
    ElMessage.warning(pushDisabledReason.value)
    return
  }
  const current = selectedPost.value
  pushTarget.value = { ...current, images: [...current.images] }
  pushDialogVisible.value = true
  pushStatus.value = ''
  pushResultMessage.value = ''
  needSubmitPassword.value = !submitPassword.value.trim()
}

const handlePushDraft = async () => {
  if (!pushTarget.value || pushing.value) return
  if (needSubmitPassword.value && !submitPassword.value.trim()) {
    ElMessage.warning('请输入提交密码')
    return
  }

  pushing.value = true
  pushStatus.value = ''
  pushResultMessage.value = ''
  rememberPassword()
  try {
    const res = await pushXhsPostDraft(
      pushTarget.value.id,
      submitPassword.value.trim()
    )
    const result = res.data
    pushStatus.value = result.status
    pushResultMessage.value = result.message
    if (result.status === 'filled') {
      ElMessage.success('草稿内容已填好，请在浏览器中手动保存')
    } else {
      ElMessage.warning(result.message)
    }
  } catch (error: any) {
    const message = error?.data?.msg || error?.message || '推送失败，请稍后重试'
    if (error?.status === 403) {
      needSubmitPassword.value = true
      pushResultMessage.value = '提交密码错误或缺失，请重新输入后重试'
    } else {
      pushResultMessage.value = message
    }
    pushStatus.value = 'error'
    ElMessage.error(message)
  } finally {
    pushing.value = false
  }
}

// ───────── 查看页一键二创 ─────────
const rewriteVisible = ref(false)
const rewriteTarget = ref<PostView | null>(null)
const rewritePrompt = ref('')
const rewriteResult = ref('')
const rewriting = ref(false)
const savingRewrite = ref(false)

const openRewriteDialog = (post: PostView) => {
  if (!post.content.trim()) {
    ElMessage.warning('当前时段暂无文案')
    return
  }
  rewriteTarget.value = post
  rewritePrompt.value = ''
  rewriteResult.value = ''
  rewriteVisible.value = true
}

const doRewrite = async () => {
  if (!rewriteTarget.value || !rewritePrompt.value.trim() || rewriting.value) return
  rewriting.value = true
  try {
    const res = await publicApi.post<any>('/xhs-posts/rewrite-content', {
      content: rewriteTarget.value.content,
      prompt: rewritePrompt.value.trim()
    })
    if (res.code === 200 && res.data?.content) {
      rewriteResult.value = res.data.content
      ElMessage.success('已生成二创文案，可编辑后保存')
    } else {
      ElMessage.error(res.msg || '二创失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '二创失败，请稍后重试')
  } finally {
    rewriting.value = false
  }
}

const saveRewrite = async () => {
  const post = rewriteTarget.value
  const text = rewriteResult.value.trim()
  if (!post || !text) return
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码再保存')
    return
  }
  savingRewrite.value = true
  try {
    const res = await publicApi.post<any>('/xhs-posts', {
      // 按 id 精确更新，避免同槽位有多条笔记时改错
      id: post.id,
      // 用记录自身的排期星期，避免按创建日期筛选的星期把它写到别的记录上
      weekday: post.weekday || weekday.value,
      student: post.student,
      period: post.period,
      poster_text: post.posterText,
      title: post.title,
      is_hot: post.isHot,
      images: post.images,
      content: text,
      online_url: post.onlineUrl,
      products: post.products,
      submit_password: submitPassword.value.trim()
    })
    if (res.code === 200) {
      rememberPassword()
      rewriteVisible.value = false
      ElMessage.success('已保存到本条安排')
      await loadWeekday(weekday.value, true)
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '保存失败，请检查提交密码')
  } finally {
    savingRewrite.value = false
  }
}

// 点击复制文本（标题 / 文案）
const copyText = async (text: string, label: string) => {  if (!text) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      // 降级方案：在不支持 Clipboard API 的环境下使用 textarea
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    ElMessage.success('复制成功')
  } catch (error) {
    console.error('复制失败', error)
    ElMessage.error('复制失败，请手动选择文本复制')
  }
}

const openImagePreview = (images: string[], index: number) => {
  previewImages.value = images
  previewIndex.value = index
  previewVisible.value = true
}

const closeImagePreview = () => {
  previewVisible.value = false
}

const shiftPreview = (delta: number) => {
  const total = previewImages.value.length
  if (total <= 1) return
  previewIndex.value = (previewIndex.value + delta + total) % total
}

const SWIPE_THRESHOLD = 48
const SWIPE_MAX_VERTICAL = 72

const swipeStart = { x: 0, y: 0, active: false }

const onViewerTouchStart = (e: TouchEvent) => {
  if (previewImages.value.length <= 1) return
  const touch = e.touches[0]
  if (!touch) return
  swipeStart.x = touch.clientX
  swipeStart.y = touch.clientY
  swipeStart.active = true
}

const onViewerTouchEnd = (e: TouchEvent) => {
  if (!swipeStart.active || previewImages.value.length <= 1) return
  swipeStart.active = false
  const touch = e.changedTouches[0]
  if (!touch) return
  const dx = touch.clientX - swipeStart.x
  const dy = touch.clientY - swipeStart.y
  // 纵向滑动为主时不切换（避免与页面滚动冲突）
  if (Math.abs(dy) > SWIPE_MAX_VERTICAL && Math.abs(dy) > Math.abs(dx)) return
  if (Math.abs(dx) < SWIPE_THRESHOLD) return
  // 左滑下一张，右滑上一张
  shiftPreview(dx < 0 ? 1 : -1)
}

const onPreviewKeydown = (e: KeyboardEvent) => {
  if (!previewVisible.value) return
  if (e.key === 'ArrowLeft') shiftPreview(-1)
  else if (e.key === 'ArrowRight') shiftPreview(1)
  else if (e.key === 'Escape') closeImagePreview()
}

// ───────── 编辑 / 删除 ─────────
const editing = ref(false)
const savingEdit = ref(false)
const deletingPost = ref(false)
const editForm = reactive({
  posterText: '',
  title: '',
  content: '',
  onlineUrl: '',
  isPublished: false,
  images: [] as string[],
  views: 0,
  likes: 0,
  comments: 0
})

const uploadingEditImage = ref(false)

const formatMetric = (n: number) => {
  const v = Number(n || 0)
  if (v >= 10000) return `${(v / 10000).toFixed(1)}w`
  return String(v)
}

const removeEditImage = (index: number) => {
  editForm.images.splice(index, 1)
}

const handleEditImageUpload = async (event: Event) => {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  if (!files.length) return
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码')
    return
  }
  uploadingEditImage.value = true
  try {
    for (const file of files) {
      if (!file.type.startsWith('image/')) continue
      const res = await publicApi.upload<any>('/xhs-posts/upload', file, {
        submit_password: submitPassword.value.trim()
      })
      if (res.code === 200 && res.data?.url) {
        editForm.images.push(res.data.url)
      } else {
        ElMessage.error(res.msg || '上传失败')
      }
    }
    rememberPassword()
    ElMessage.success('配图已添加')
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '上传失败，请检查提交密码')
  } finally {
    uploadingEditImage.value = false
  }
}

const startEdit = () => {
  const post = selectedPost.value
  if (!post.id) {
    ElMessage.warning('当前没有可编辑的笔记')
    return
  }
  editForm.posterText = post.posterText
  editForm.title = post.title
  editForm.content = post.content
  editForm.onlineUrl = post.onlineUrl
  editForm.isPublished = post.isPublished
  editForm.images = [...post.images]
  editForm.views = post.views
  editForm.likes = post.likes
  editForm.comments = post.comments
  editing.value = true
}

const cancelEdit = () => {
  editing.value = false
}

// 切换到别的笔记时自动退出编辑，避免把内容存到错误的笔记上
watch(() => selectedPost.value.id, () => {
  editing.value = false
})

const saveEdit = async () => {
  const post = selectedPost.value
  if (!post.id || savingEdit.value) return
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码')
    return
  }
  savingEdit.value = true
  try {
    const res = await publicApi.post<any>('/xhs-posts', {
      // 按 id 精确更新，避免同槽位有多条笔记时改错
      id: post.id,
      // 用记录自身的排期星期，避免按创建日期筛选的星期把它写到别的记录上
      weekday: post.weekday || weekday.value,
      student: post.student,
      period: post.period,
      poster_text: editForm.posterText,
      title: editForm.title,
      is_hot: post.isHot,
      images: editForm.images,
      content: editForm.content,
      online_url: editForm.onlineUrl.trim(),
      is_published: editForm.isPublished,
      views: Number(editForm.views) || 0,
      likes: Number(editForm.likes) || 0,
      comments: Number(editForm.comments) || 0,
      products: post.products,
      submit_password: submitPassword.value.trim()
    })
    if (res.code === 200) {
      rememberPassword()
      editing.value = false
      ElMessage.success('已保存修改')
      await loadWeekday(weekday.value, true)
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '保存失败，请检查提交密码')
  } finally {
    savingEdit.value = false
  }
}

const handleDelete = async () => {
  const post = selectedPost.value
  if (!post.id || deletingPost.value) return
  try {
    await ElMessageBox.confirm('删除后不可恢复，确认删除这条笔记吗？', '删除笔记', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消'
    })
  } catch {
    return
  }
  if (!submitPassword.value.trim()) {
    ElMessage.warning('请先填写提交密码')
    return
  }
  deletingPost.value = true
  try {
    const res = await publicApi.post<any>(`/xhs-posts/${post.id}/delete`, {
      submit_password: submitPassword.value.trim()
    })
    if (res.code === 200) {
      rememberPassword()
      editing.value = false
      ElMessage.success('已删除')
      await loadWeekday(weekday.value, true)
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch (error: any) {
    ElMessage.error(error?.data?.msg || '删除失败，请检查提交密码')
  } finally {
    deletingPost.value = false
  }
}

// ───────── 一键下载全部配图 ─────────
const downloadingImages = ref(false)

const pad2 = (n: number) => String(n).padStart(2, '0')

/** 以当前日期时间生成文件夹名，如 小红书配图_20261223_153045 */
const buildImageFolderName = () => {
  const d = new Date()
  const date = `${d.getFullYear()}${pad2(d.getMonth() + 1)}${pad2(d.getDate())}`
  const time = `${pad2(d.getHours())}${pad2(d.getMinutes())}${pad2(d.getSeconds())}`
  return `小红书配图_${date}_${time}`
}

const downloadAllImages = async (images: string[]) => {
  if (!images?.length || downloadingImages.value) return
  downloadingImages.value = true
  const folder = buildImageFolderName()
  try {
    const picker = (window as any).showDirectoryPicker
    if (typeof picker === 'function') {
      // Chrome/Edge 且在安全上下文（localhost 或 https）：选目录后自动建日期时间子文件夹
      let root: any
      try {
        root = await picker.call(window, { mode: 'readwrite' })
      } catch (error: any) {
        if (error?.name === 'AbortError') return
        throw error
      }
      const dir = await root.getDirectoryHandle(folder, { create: true })
      for (let i = 0; i < images.length; i++) {
        const res = await fetch(images[i], { mode: 'cors' })
        if (!res.ok) throw new Error(`第 ${i + 1} 张下载失败：HTTP ${res.status}`)
        const blob = await res.blob()
        const filename = `${pad2(i + 1)}.${extFromImageUrl(images[i])}`
        const fileHandle = await dir.getFileHandle(filename, { create: true })
        const writable = await fileHandle.createWritable()
        await writable.write(blob)
        await writable.close()
      }
      ElMessage.success(`已把 ${images.length} 张配图保存到「${folder}」文件夹`)
      return
    }

    // 非安全上下文（如 http 访问线上）：逐张下载，文件名以日期时间打头
    for (let i = 0; i < images.length; i++) {
      const res = await fetch(images[i], { mode: 'cors' })
      if (!res.ok) throw new Error(`第 ${i + 1} 张下载失败：HTTP ${res.status}`)
      const blob = await res.blob()
      const objectUrl = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = objectUrl
      a.download = `${folder}_${pad2(i + 1)}.${extFromImageUrl(images[i])}`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(objectUrl)
      await new Promise((resolve) => setTimeout(resolve, 250))
    }
    ElMessage.success(`已下载 ${images.length} 张配图，文件名以「${folder}」开头`)
  } catch (error: any) {
    if (error?.name === 'AbortError') return
    ElMessage.error(error?.message || '下载失败')
  } finally {
    downloadingImages.value = false
  }
}

const savePreviewImage = async () => {
  const url = previewImages.value[previewIndex.value]
  if (!url) return
  const filename = `${weekday.value}_${previewIndex.value + 1}.${extFromImageUrl(url)}`
  try {
    const result = await saveImageToDevice(url, filename)
    if (result === 'shared') {
      ElMessage.success('请在分享面板选择「存储到相册」')
    } else if (result === 'downloaded') {
      ElMessage.success('图片已开始下载')
    }
  } catch (error: unknown) {
    if (error instanceof Error && error.name === 'AbortError') return
    ElMessage.info('请长按图片保存到相册')
  }
}

watch(previewVisible, (visible) => {
  if (typeof document === 'undefined') return
  document.body.style.overflow = visible ? 'hidden' : ''
  if (visible) {
    window.addEventListener('keydown', onPreviewKeydown)
  } else {
    window.removeEventListener('keydown', onPreviewKeydown)
    swipeStart.active = false
  }
})

const handleWeekdaySelect = (w: Weekday) => {
  weekday.value = w
}

let loadToken = 0

const postsLoaded = ref(false)

const loadWeekday = async (_weekday: Weekday, force = false) => {
  if (postsLoaded.value && !force) return
  const token = ++loadToken
  loading.value = true
  try {
    // 拉全部笔记，按「创建日期所属星期」在前端过滤，避免排期字段与创建时间不一致
    const res = await publicApi.get<any>('/xhs-posts')
    if (token !== loadToken) return
    const list = res.data || []
    dayPosts.value = list.map((item: any): PostView => ({
      id: item.id,
      weekday: item.weekday || '',
      student: (item.student || 'a') as Student,
      period: item.period,
      posterText: item.poster_text || '',
      title: item.title || '',
      isHot: Boolean(item.is_hot),
      images: item.images || [],
      content: item.content || '',
      products: Array.isArray(item.products) ? item.products : [],
      onlineUrl: item.online_url || '',
      isPublished: Boolean(item.is_published),
      views: Number(item.views || 0),
      likes: Number(item.likes || 0),
      comments: Number(item.comments || 0),
      createdAt: item.created_at || item.updated_at || '',
      submittedAt: toBeijing(item.submitted_at || item.updated_at || item.created_at || '')
    }))
    postsLoaded.value = true
  } catch (error) {
    if (token !== loadToken) return
    console.error('加载内容失败', error)
    ElMessage.error('加载内容失败')
  } finally {
    if (token === loadToken) loading.value = false
  }
}

watch(weekday, (w) => {
  activePostId.value = null
  if (w) loadWeekday(w)
}, { immediate: true })

onMounted(() => {
  loadMarkedWeekdays()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onPreviewKeydown)
  if (typeof document !== 'undefined') {
    document.body.style.overflow = ''
  }
})

useSEO({
  title: '发小红书安排',
  description: '查看小红书发布安排，按分类和周一至周日筛选，笔记按创建时间倒序展示。'
})
</script>

<style scoped>
.calendar-page {
  animation: fadeIn 0.5s ease-in;
}

.page-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 2rem;
  padding-bottom: 1rem;
  border-bottom: 3px solid #667eea;
}

.page-title {
  font-size: 2.5rem;
  color: #333;
  margin: 0;
}

.header-link {
  color: #667eea;
  text-decoration: none;
  font-size: 1rem;
  font-weight: 500;
  white-space: nowrap;
  flex-shrink: 0;
  padding-bottom: 0.35rem;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.header-link:hover {
  text-decoration: underline;
}

.calendar-wrapper,
.week-wrapper {
  background: white;
  padding: 2rem;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  margin-bottom: 1.25rem;
}

.schedule-panel {
  background: white;
  padding: 1.5rem 2rem 2rem;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
}

.push-draft-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 1rem;
  margin-top: 1.5rem;
  padding-top: 1.25rem;
  border-top: 1px solid #eef0f7;
}

.push-draft-target {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  color: #667085;
  font-size: 0.9rem;
}

.edit-password-input {
  max-width: 190px;
}

.status-badge {
  flex: 0 0 auto;
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  white-space: nowrap;
}

.timeline-metrics {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  flex: 0 0 auto;
  color: #9aa0b0;
  font-size: 0.75rem;
  font-variant-numeric: tabular-nums;
}

.metric-hint {
  color: #a3a8b8;
  font-size: 0.75rem;
}

.metric-inputs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.6rem;
}

@media (max-width: 640px) {
  .metric-inputs {
    grid-template-columns: 1fr;
  }

  .timeline-metrics {
    display: none;
  }
}

.thumb-remove {
  position: absolute;
  top: -4px;
  right: -4px;
  width: 18px;
  height: 18px;
  border: none;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.55);
  color: #fff;
  font-size: 12px;
  line-height: 18px;
  padding: 0;
  cursor: pointer;
}

.thumb-add {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 88px;
  height: 88px;
  border: 1px dashed #c8ccd8;
  border-radius: 8px;
  color: #8b90a0;
  font-size: 0.8rem;
  cursor: pointer;
}

.thumb-add:hover {
  border-color: #6a78e6;
  color: #6a78e6;
}

.status-badge.is-published {
  background: #e7f7ec;
  color: #1f9254;
}

.status-badge.is-pending {
  background: #f1f2f6;
  color: #8b90a0;
}

.online-link {
  display: inline-block;
  max-width: 100%;
  color: #3b5bdb;
  font-size: 0.9rem;
  word-break: break-all;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.footer-actions {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}

.push-draft-reason {
  color: #e6a23c;
}

.push-dialog-target {
  padding: 0.65rem 0.85rem;
  border-radius: 8px;
  background: #f5f6fa;
  color: #4d5566;
  font-weight: 600;
}

.push-prereq {
  margin: 0.75rem 0;
}

.push-prereq-body {
  padding: 0.3rem 0 0.2rem;
}

.push-prereq-body p {
  margin: 0.4rem 0;
  color: #4d5566;
  font-size: 0.85rem;
  line-height: 1.6;
}

.push-prereq-cmd {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0.5rem 0;
  padding: 0.55rem 0.75rem;
  background: #fff8e6;
  border: 1px solid #f5d07a;
  border-radius: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.8rem;
  color: #8a5a00;
  word-break: break-all;
}

.push-prereq-cmd code {
  flex: 1;
  white-space: normal;
}

.push-dialog-tip {
  margin: 0.85rem 0 1.1rem;
  color: #667085;
  font-size: 0.88rem;
  line-height: 1.7;
}

.push-progress {
  margin-top: 0.5rem;
  color: #667eea;
  font-size: 0.9rem;
}

.push-result {
  margin-top: 1rem;
}

.push-result :deep(.el-alert__title) {
  line-height: 1.6;
  white-space: normal;
}

.schedule-title {
  margin: 0 0 1.25rem;
  font-size: 1.25rem;
  font-weight: 600;
  color: #333;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid #eef0f7;
}

.panel-loading,
.panel-empty {
  text-align: center;
  padding: 2.5rem 0;
  color: #999;
  font-size: 1.05rem;
}

.post-view {
  padding: 0.5rem 0.25rem;
}

/* 最佳发布时间提示条 */
.post-view-top {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 1.25rem;
}

.hot-badge {
  flex-shrink: 0;
  padding: 0.35rem 0.75rem;
  background: linear-gradient(135deg, #ff2442 0%, #ff6b35 100%);
  color: #fff;
  font-size: 0.85rem;
  font-weight: 600;
  border-radius: 999px;
  white-space: nowrap;
  box-shadow: 0 2px 6px rgba(255, 36, 66, 0.3);
}

.view-item {
  margin-bottom: 1.25rem;
}

.view-label {
  display: block;
  margin-bottom: 0.4rem;
  font-weight: 600;
  color: #667eea;
  font-size: 0.95rem;
}

.view-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.4rem;
}

.view-label-row .view-label {
  margin-bottom: 0;
}

.view-label-actions {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-shrink: 0;
}

.rewrite-target {
  margin-bottom: 0.6rem;
  padding: 0.55rem 0.8rem;
  border-radius: 8px;
  background: #f5f6fa;
  color: #4d5566;
  font-weight: 600;
  font-size: 0.9rem;
}

.rewrite-tip {
  margin: 0 0 0.75rem;
  color: #909399;
  font-size: 0.85rem;
  line-height: 1.6;
}

.rewrite-result {
  margin-top: 1rem;
}

.rewrite-result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 0.4rem;
  color: #606266;
  font-size: 0.85rem;
  font-weight: 600;
}

.rewrite-password {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin-top: 0.75rem;
}

.rewrite-password-label {
  flex-shrink: 0;
  color: #606266;
  font-size: 0.85rem;
}

.copy-btn {
  --el-button-hover-text-color: #fff;
  --el-button-hover-bg-color: #667eea;
  --el-button-hover-border-color: #667eea;
  padding: 4px 14px;
  height: 28px;
  font-size: 0.78rem;
  font-weight: 500;
  border-radius: 999px;
  border-color: #d0d7ff;
  color: #667eea;
  background: #f7f8fc;
  flex-shrink: 0;
}

.copy-btn:active {
  transform: scale(0.97);
}

.view-text {
  margin: 0;
  color: #333;
  line-height: 1.6;
}

.view-empty-block {
  padding: 0.5rem 0.7rem;
  border-radius: 6px;
  background: #fafafa;
  border: 1px dashed #e4e7ed;
  color: #bbb;
  font-size: 0.92rem;
}

/* 可点击复制的文本块 */
.copyable {
  cursor: pointer;
  padding: 0.5rem 0.7rem;
  border-radius: 6px;
  background: #f7f8fc;
  border: 1px solid #eef0f7;
  transition: background 0.2s, border-color 0.2s;
}

.copyable:hover {
  background: #eef1ff;
  border-color: #c7cffb;
}

.poster-text {
  font-size: 1.35rem;
  font-weight: 700;
  line-height: 1.45;
  color: #ff2442;
  text-align: center;
  letter-spacing: 0.02em;
}

.title-text {
  font-size: 1.05rem;
  font-weight: 600;
  line-height: 1.55;
  color: #222;
}

.view-content {
  white-space: pre-wrap;
}

.image-hint {
  margin: 0 0 0.6rem;
  color: #ff2442;
  font-size: 0.85rem;
}

.image-preview {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.thumb-wrap {
  position: relative;
  width: 96px;
}

.thumb-index {
  position: absolute;
  top: 4px;
  left: 4px;
  z-index: 1;
  min-width: 18px;
  height: 18px;
  padding: 0 4px;
  border-radius: 9px;
  background: rgba(255, 36, 66, 0.9);
  color: #fff;
  font-size: 0.7rem;
  line-height: 18px;
  text-align: center;
}

.preview-thumb {
  display: block;
  width: 96px;
  height: 96px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #eee;
  cursor: zoom-in;
}

/* 全屏配图预览 */
.image-viewer {
  position: fixed;
  inset: 0;
  z-index: 10000;
  background: rgba(0, 0, 0, 0.92);
  display: flex;
  flex-direction: column;
  padding: 56px 0 24px;
  touch-action: none;
}

.viewer-stage {
  position: relative;
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  min-height: 0;
  padding: 0 12px;
  touch-action: pan-y pinch-zoom;
}

.viewer-toolbar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 12px 16px;
  padding-top: calc(12px + env(safe-area-inset-top, 0px));
  color: #fff;
  z-index: 2;
}

.viewer-counter {
  font-size: 0.85rem;
  opacity: 0.9;
}

.viewer-tip {
  flex: 1;
  text-align: center;
  font-size: 0.82rem;
  opacity: 0.85;
}

.viewer-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.viewer-save-btn {
  border: 1px solid rgba(255, 255, 255, 0.5);
  background: rgba(255, 255, 255, 0.12);
  color: #fff;
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 0.82rem;
  cursor: pointer;
}

.viewer-close-btn {
  border: none;
  background: transparent;
  color: #fff;
  font-size: 1.4rem;
  line-height: 1;
  padding: 4px 8px;
  cursor: pointer;
}

.viewer-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  font-size: 1.6rem;
  line-height: 1;
  cursor: pointer;
  z-index: 2;
}

.viewer-prev {
  left: 12px;
}

.viewer-next {
  right: 12px;
}

.viewer-img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 4px;
  -webkit-touch-callout: default;
  touch-callout: default;
  user-select: auto;
  -webkit-user-select: auto;
  pointer-events: auto;
  animation: viewerFadeIn 0.18s ease;
}

@keyframes viewerFadeIn {
  from {
    opacity: 0.55;
  }
  to {
    opacity: 1;
  }
}

.period-tabs-wrap {
  margin-bottom: 0.5rem;
}

/* ───── 笔记时间轴（按保存日期分组、时间倒序） ───── */
.timeline {
  position: relative;
  margin-bottom: 0.9rem;
  padding-left: 0.9rem;
}

.timeline::before {
  content: '';
  position: absolute;
  left: 0.28rem;
  top: 0.4rem;
  bottom: 0.4rem;
  width: 2px;
  background: linear-gradient(180deg, #e3e6f0, #eef0f7);
  border-radius: 2px;
}

.timeline-bucket + .timeline-bucket {
  margin-top: 0.65rem;
}

.timeline-date {
  margin-bottom: 0.4rem;
  color: #8b90a0;
  font-size: 0.78rem;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.timeline-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.55rem;
  width: 100%;
  padding: 0.55rem 0.7rem;
  margin-bottom: 0.4rem;
  border: 1px solid #ebedf5;
  border-radius: 10px;
  background: #fff;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.18s, box-shadow 0.18s, background 0.18s;
}

.timeline-item:hover {
  border-color: #c7cdf0;
  box-shadow: 0 2px 8px rgba(96, 108, 200, 0.08);
}

.timeline-item.is-active {
  border-color: #6a78e6;
  background: #f5f6ff;
  box-shadow: 0 3px 10px rgba(96, 108, 200, 0.14);
}

.timeline-dot {
  position: absolute;
  left: -0.85rem;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #c9cee0;
  border: 2px solid #fff;
  box-sizing: content-box;
}

.timeline-item.is-active .timeline-dot {
  background: #6a78e6;
}

.timeline-time {
  flex: 0 0 auto;
  color: #6a78e6;
  font-size: 0.82rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.timeline-title {
  flex: 1 1 auto;
  min-width: 0;
  color: #4d5566;
  font-size: 0.86rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.timeline-empty {
  margin: 0 0 0.6rem;
  color: #a3a8b8;
  font-size: 0.85rem;
}

/* 时段标签：横向滑动，手指左右划即可 */
.period-nav-scroll {
  display: flex;
  gap: 0.5rem;
  overflow-x: auto;
  overflow-y: hidden;
  -webkit-overflow-scrolling: touch;
  overscroll-behavior-x: contain;
  scroll-snap-type: x proximity;
  padding: 0.25rem 0 0.75rem;
  margin-bottom: 0.75rem;
  scrollbar-width: none;
  touch-action: pan-x;
}

.period-nav-scroll::-webkit-scrollbar {
  display: none;
}

.period-nav-item {
  flex: 0 0 auto;
  scroll-snap-align: start;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 0.15rem;
  padding: 0.45rem 0.85rem;
  border: 1px solid #dcdfe6;
  border-radius: 8px;
  background: #fff;
  color: #606266;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s, color 0.2s;
}

.period-nav-item.is-active {
  border-color: #667eea;
  background: #eef1ff;
  color: #667eea;
}

.period-nav-name {
  font-size: 0.95rem;
  font-weight: 500;
  white-space: nowrap;
}

.period-nav-time {
  font-size: 0.72rem;
  color: #909399;
  white-space: nowrap;
}

.period-nav-item.is-active .period-nav-time {
  color: #667eea;
}

.student-tabs > :deep(.el-tabs__header) {
  margin-bottom: 1.25rem;
  padding: 8px;
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
}

.student-tabs > :deep(.el-tabs__header .el-tabs__nav-wrap::after),
.student-tabs > :deep(.el-tabs__header .el-tabs__active-bar) {
  display: none;
}

.student-tabs > :deep(.el-tabs__header .el-tabs__nav) {
  display: flex;
  width: 100%;
  gap: 8px;
}

.student-tabs > :deep(.el-tabs__header .el-tabs__item) {
  flex: 1;
  min-width: 0;
  height: 48px;
  padding: 0 20px;
  border: 1px solid transparent;
  border-radius: 10px;
  color: #606266;
  font-size: 1.05rem;
  font-weight: 600;
  line-height: 48px;
  text-align: center;
  transition: color 0.2s, background 0.2s, box-shadow 0.2s;
}

.student-tabs > :deep(.el-tabs__header .el-tabs__item:hover) {
  color: #5367d9;
  background: #f5f6ff;
}

.student-tabs > :deep(.el-tabs__header .el-tabs__item.is-active),
.student-tabs > :deep(.el-tabs__header .el-tabs__item.is-active:hover) {
  color: #fff;
  background: linear-gradient(135deg, #667eea, #7c8cf8);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.25);
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 移动端适配 */
@media (max-width: 768px) {
  .page-header {
    margin-bottom: 1rem;
  }

  .page-title {
    font-size: 1.6rem;
  }

  .header-link {
    font-size: 0.9rem;
    padding-bottom: 0.15rem;
  }

  .week-wrapper,
  .schedule-panel {
    padding: 0.75rem;
    border-radius: 8px;
  }

  .schedule-title {
    font-size: 1.05rem;
    margin-bottom: 1rem;
  }

  .post-view {
    padding: 0.25rem 0;
  }

  .view-item {
    margin-bottom: 1rem;
  }

  /* 配图：移动端三列自适应，缩略图随屏幕宽度放大 */
  .image-preview {
    gap: 0.6rem;
  }

  .thumb-wrap {
    width: calc((100% - 1.2rem) / 3);
    max-width: 110px;
  }

  .preview-thumb {
    width: 100%;
    height: auto;
    aspect-ratio: 1 / 1;
  }

  /* 号别标签：隐藏箭头，整条横向滚动，避免后面的分类被裁掉 */
  .student-tabs > :deep(.el-tabs__header) {
    padding: 6px;
    border-radius: 12px;
  }

  .student-tabs > :deep(.el-tabs__header .el-tabs__nav-prev),
  .student-tabs > :deep(.el-tabs__header .el-tabs__nav-next) {
    display: none !important;
  }

  /* nav-scroll 作为横向滚动容器 */
  .student-tabs > :deep(.el-tabs__header .el-tabs__nav-scroll) {
    overflow-x: auto !important;
    overflow-y: hidden;
    -webkit-overflow-scrolling: touch;
    overscroll-behavior-x: contain;
    scrollbar-width: none;
  }

  .student-tabs > :deep(.el-tabs__header .el-tabs__nav-scroll::-webkit-scrollbar) {
    display: none;
  }

  /* 必须同时干掉 width:100% 和 float，否则内容会被压回容器宽度、无法滚动 */
  .student-tabs > :deep(.el-tabs__header .el-tabs__nav) {
    float: none !important;
    display: flex;
    width: max-content !important;
    gap: 4px;
    white-space: nowrap;
    transform: none !important;
  }

  .student-tabs > :deep(.el-tabs__header .el-tabs__item) {
    flex: 0 0 auto !important;
    height: 44px;
    padding: 0 14px;
    font-size: 0.9rem;
    line-height: 44px;
    white-space: nowrap;
  }

  .period-nav-item {
    padding: 0.4rem 0.75rem;
  }

  .period-nav-name {
    font-size: 0.88rem;
  }

  .period-nav-time {
    font-size: 0.68rem;
  }
}

@media (max-width: 380px) {
  .period-nav-item {
    padding: 0.35rem 0.6rem;
  }
}
</style>
