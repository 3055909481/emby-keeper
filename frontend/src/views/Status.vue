<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowPathIcon,
  ChevronDownIcon,
  ExclamationTriangleIcon,
  PlayCircleIcon,
  StopCircleIcon,
} from '@heroicons/vue/24/outline'
import EkEmpty from '@/components/ek/EkEmpty.vue'
import EkPageHeader from '@/components/ek/EkPageHeader.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { useSSE } from '@/composables/useSSE'
import { useAuthStore } from '@/stores/auth'
import type { BackendStatus } from '@/types'
import { logger } from '@/utils/logger'

type Tone = 'green' | 'red' | 'amber' | 'blue' | 'muted'
type PillVariant = 'success' | 'warning' | 'error' | 'info' | 'default'

interface Pill {
  label: string
  variant: PillVariant
}

interface ModuleCounts {
  total: number
  success: number
  attention: number
  pending: number
  unknown: number
}

interface ModuleItem {
  id: string
  label: string
  subtitle?: string
  status: string
  time?: string | null
  detail?: string | null
}

interface ModuleCard {
  key: string
  title: string
  enabled: boolean
  state: string
  summary: string
  counts: ModuleCounts
  items: ModuleItem[]
}

interface OverviewResponse {
  day: string
  is_today: boolean
  generated_at: string
  headline: string
  tone: string
  modules: Record<'checkin' | 'emby' | 'subsonic' | 'monitor' | 'messager', ModuleCard>
  running: { id: string; description: string; status: string | null; start_time: string | null }[]
  attention_events: { kind: string; message?: string; description?: string }[]
}

interface RegisterTask {
  id: string
  bot: string
  username: string
  account: string
  source: string
  reason: string
  status: string
  duration: number | null
  created_at?: string | null
  scheduled_at?: string | null
  started_at?: string | null
}

interface RegisterTasksResponse {
  active: RegisterTask[]
  history: RegisterTask[]
  monitor: {
    enabled: boolean
    accounts: { phone: string; phone_masked: string; enabled: boolean; monitor: boolean }[]
  }
  llm_configured: boolean
}

interface CapabilitySettings {
  llm_enabled: boolean
  llm_base_url: string
  llm_model: string
  llm_vision_model: string
}

interface AttentionRow {
  key: string
  title: string
  subtitle: string
  reason: string
  time: string
  actionLabel: string
  actionTo: string
  tone: Tone
}

interface ModuleRow {
  key: string
  title: string
  sub: string
  status: string
  tone: Tone
}

const auth = useAuthStore()
const router = useRouter()

// ---- 后端进程与实时日志 ----
const backend = ref<BackendStatus>({ running: false, pid: null, target: '' })
const loading = ref(true)
const actionLoading = ref<'start' | 'restart' | 'stop' | null>(null)
const error = ref('')
const lastUpdated = ref('')
const terminalRef = ref<HTMLElement | null>(null)
const isPinnedToBottom = ref(true)
const showScrollButton = ref(false)
const hasUnreadLogs = ref(false)
const statusEndpoint = ref<string | null>('/sse/status')

// ---- 概览数据 ----
const overview = ref<OverviewResponse | null>(null)
const registerData = ref<RegisterTasksResponse | null>(null)
const capability = ref<CapabilitySettings | null>(null)
const overviewLoading = ref(false)
const overviewError = ref('')
const overviewUpdatedAt = ref('')
const nowMs = ref(Date.now())
let nowTimer: number | undefined
let overviewRetried = false

const overviewPending = computed(() => overviewLoading.value && !overview.value)

const refreshing = computed(() => loading.value || overviewLoading.value)

const backendOutput = computed<string[]>(() =>
  (backend.value?.recent_output || []).filter((line: string) => !line.startsWith('$ ')),
)
const activeTerminalLines = computed<string[]>(() => backendOutput.value)
const coloredTerminalHtml = computed(() => {
  const escapeHtml = (value: string) =>
    value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

  return activeTerminalLines.value
    .map((line) => {
      const safe = escapeHtml(line)
      if (safe.includes(' ERROR ') || safe.startsWith('ERROR') || safe.includes('] ERROR')) {
        return `<span class="text-[var(--red)]">${safe}</span>`
      }
      if (safe.includes(' WARNING ') || safe.startsWith('WARNING') || safe.includes('] WARNING')) {
        return `<span class="text-[var(--amber)]">${safe}</span>`
      }
      if (safe.includes(' INFO ') || safe.startsWith('INFO') || safe.includes('] INFO')) {
        return safe
          .replace(/INFO/g, '<span class="text-[var(--blue)]">INFO</span>')
          .replace(/Embykeeper/g, '<span class="text-[var(--green)]">Embykeeper</span>')
      }
      return safe.replace(/Embykeeper/g, '<span class="text-[var(--green)]">Embykeeper</span>')
    })
    .join('\n')
})

const updateScrollState = () => {
  const element = terminalRef.value
  if (!element) return
  const threshold = 24
  const pinned = element.scrollTop + element.clientHeight >= element.scrollHeight - threshold
  isPinnedToBottom.value = pinned
  showScrollButton.value = !pinned
  if (pinned) {
    hasUnreadLogs.value = false
  }
}

const scrollToBottom = async (behavior: ScrollBehavior = 'smooth') => {
  await nextTick()
  const element = terminalRef.value
  if (!element) return
  element.scrollTo({ top: element.scrollHeight, behavior })
  isPinnedToBottom.value = true
  showScrollButton.value = false
  hasUnreadLogs.value = false
}

const {
  isConnected: statusStreamConnected,
  retryCount: statusRetryCount,
  connect: connectStatusStream,
  disconnect: disconnectStatusStream,
} = useSSE<Partial<BackendStatus>>(statusEndpoint, {
  onConnect: () => {
    void fetchStatus()
  },
  onEvent: (event) => {
    if (event.type !== 'status') return
    const payload = (event.data || {}) as Partial<BackendStatus>
    const previousLogCount = backendOutput.value.length
    backend.value = { ...backend.value, ...payload }
    lastUpdated.value = new Date().toLocaleTimeString('zh-CN')
    const currentLogCount = (payload.recent_output || []).filter(
      (line: string) => !line.startsWith('$ '),
    ).length
    if (currentLogCount > previousLogCount) {
      if (isPinnedToBottom.value) {
        scrollToBottom('auto')
      } else {
        hasUnreadLogs.value = true
        showScrollButton.value = true
      }
    }
  },
})

const streamStatusText = computed(() => {
  if (statusStreamConnected.value) return '实时推送已连接'
  if (statusRetryCount.value > 0) {
    return `实时推送已断开，正在重连（第 ${statusRetryCount.value} 次）`
  }
  return '正在建立实时连接…'
})

const fetchStatus = async () => {
  loading.value = true
  error.value = ''
  try {
    backend.value = await auth.request<BackendStatus>('/pm/status')
    lastUpdated.value = new Date().toLocaleTimeString('zh-CN')
    if (!backend.value.running) {
      error.value = backend.value.last_error || ''
    }
  } catch (err) {
    logger.error('Failed to fetch status', err)
    error.value = logger.message(err, '状态信息加载失败')
  } finally {
    loading.value = false
  }
}

const handleAction = async (action: 'start' | 'restart' | 'stop') => {
  actionLoading.value = action
  try {
    await auth.request(`/pm/${action}`, { method: 'POST' })
    await fetchStatus()
  } catch (err) {
    logger.error('Action failed', err)
    await fetchStatus()
    if (!error.value) {
      error.value = logger.message(err, '操作未完成，请稍后重试')
    }
  } finally {
    actionLoading.value = null
  }
}

const fetchOverview = async () => {
  overviewLoading.value = true
  try {
    const [overviewRes, registerRes, capabilityRes] = await Promise.allSettled([
      auth.request<OverviewResponse>('/ops/overview'),
      auth.request<RegisterTasksResponse>('/ops/register-tasks'),
      auth.request<CapabilitySettings>('/settings/capability'),
    ])
    if (overviewRes.status === 'fulfilled') overview.value = overviewRes.value
    if (registerRes.status === 'fulfilled') registerData.value = registerRes.value
    if (capabilityRes.status === 'fulfilled') capability.value = capabilityRes.value
    overviewUpdatedAt.value = new Date().toLocaleTimeString('zh-CN')
    overviewError.value =
      overviewRes.status === 'rejected'
        ? logger.message(overviewRes.reason, '概览数据加载失败，请稍后重试')
        : ''
    // 后端刚启动时可能尚未就绪: 首次失败自动重试一次, 避免页面停在空数据
    if (overviewRes.status === 'rejected' && !overviewRetried) {
      overviewRetried = true
      window.setTimeout(() => {
        void fetchOverview()
      }, 1500)
    }
  } finally {
    overviewLoading.value = false
  }
}

const refreshAll = async () => {
  await Promise.all([fetchOverview(), fetchStatus()])
}

const go = (path: string) => {
  void router.push(path)
}

// ---- 颜色与格式化 ----
const toneTextClass: Record<Tone, string> = {
  green: 'text-[var(--green)]',
  red: 'text-[var(--red)]',
  amber: 'text-[var(--amber)]',
  blue: 'text-[var(--blue)]',
  muted: 'text-[var(--text-3)]',
}
const variantTone: Record<PillVariant, Tone> = {
  success: 'green',
  warning: 'amber',
  error: 'red',
  info: 'blue',
  default: 'muted',
}
const toneText = (tone: Tone) => toneTextClass[tone]
const pillTone = (variant: PillVariant) => variantTone[variant]

function parseDate(value?: string | null): Date | null {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

function dayKey(date: Date): string {
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`
}

function formatTimeLabel(value?: string | null): string {
  const date = parseDate(value)
  if (!date) return '—'
  const now = new Date()
  const hours = date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  if (dayKey(date) === dayKey(now)) return `今天 ${hours}`
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  if (dayKey(date) === dayKey(yesterday)) return `昨天 ${hours}`
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatElapsed(seconds: number): string {
  if (seconds < 60) return `${seconds} 秒`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) {
    const rest = seconds % 60
    return rest ? `${minutes} 分 ${rest} 秒` : `${minutes} 分`
  }
  const hours = Math.floor(minutes / 60)
  const restMinutes = minutes % 60
  return restMinutes ? `${hours} 小时 ${restMinutes} 分` : `${hours} 小时`
}

// ---- KPI 派生 ----
const checkinCard = computed(() => overview.value?.modules.checkin)
const embyCard = computed(() => overview.value?.modules.emby)

function modulePill(card: ModuleCard | undefined, attentionLabel = '需关注'): Pill {
  if (!card) return { label: '未知', variant: 'default' }
  switch (card.state) {
    case 'ok':
      return { label: '正常', variant: 'success' }
    case 'attention':
      return { label: attentionLabel, variant: 'warning' }
    case 'pending':
      return { label: '进行中', variant: 'info' }
    case 'mixed':
      return { label: '部分正常', variant: 'warning' }
    case 'disabled':
      return { label: '已停用', variant: 'default' }
    case 'empty':
      return { label: '未配置', variant: 'default' }
    default:
      return { label: '暂无结果', variant: 'default' }
  }
}

const checkinPill = computed(() => modulePill(checkinCard.value, '部分完成'))
const checkinValue = computed(() => {
  const counts = checkinCard.value?.counts
  if (!counts || counts.total === 0) return '—'
  return `${counts.success} / ${counts.total}`
})
const checkinAttentionCount = computed(() => checkinCard.value?.counts.attention ?? 0)

const embyPill = computed(() => modulePill(embyCard.value))
const embyValue = computed(() => {
  const counts = embyCard.value?.counts
  if (!counts || counts.total === 0) return '—'
  return `${counts.success} / ${counts.total}`
})
const embyAttentionCount = computed(() => embyCard.value?.counts.attention ?? 0)

const activeRegisterTasks = computed(() => registerData.value?.active || [])
const primaryRegisterTask = computed<RegisterTask | null>(() => {
  const tasks = activeRegisterTasks.value
  if (!tasks.length) return null
  return tasks.find((task) => task.status === 'running') || tasks[0]
})
const registerValue = computed(() => {
  const count = activeRegisterTasks.value.length
  return count ? `${count} 个任务` : '0 个任务'
})
const registerPill = computed<Pill>(() => {
  const task = primaryRegisterTask.value
  if (!task) return { label: '空闲', variant: 'default' }
  return task.status === 'running'
    ? { label: '抢注中', variant: 'info' }
    : { label: '等待定时', variant: 'warning' }
})
const registerSub = computed(() => {
  const task = primaryRegisterTask.value
  if (!task) return '当前没有进行中的抢注任务'
  if (task.status === 'running') {
    const started = parseDate(task.started_at) || parseDate(task.created_at)
    const elapsed = started ? Math.max(0, Math.floor((nowMs.value - started.getTime()) / 1000)) : 0
    return `@${task.bot} · 已轮询 ${formatElapsed(elapsed)}`
  }
  const scheduled = task.scheduled_at ? formatTimeLabel(task.scheduled_at) : '等待触发'
  return `@${task.bot} · 定时 ${scheduled}`
})

const aiConfigured = computed(() => {
  const cap = capability.value
  if (cap) return Boolean(cap.llm_enabled && cap.llm_base_url)
  return Boolean(registerData.value?.llm_configured)
})
const aiModel = computed(() => {
  const cap = capability.value
  if (!cap) return aiConfigured.value ? '已配置' : '未配置'
  return (cap.llm_vision_model || cap.llm_model || '').trim() || '未配置'
})
const aiPill = computed<Pill>(() =>
  aiConfigured.value ? { label: '可用', variant: 'success' } : { label: '未配置', variant: 'warning' },
)
const aiSub = computed(() => {
  if (!aiConfigured.value) return '前往配置模型服务'
  const cap = capability.value
  if (!cap) return '模型服务已配置'
  return cap.llm_vision_model ? '视觉与文本模型已配置' : '仅配置文本模型（未单独指定视觉模型）'
})

// ---- 需要处理 ----
const attentionRows = computed<AttentionRow[]>(() => {
  const data = overview.value
  if (!data) return []
  const rows: AttentionRow[] = []
  const badStatuses = new Set(['failed', 'partial_failed', 'last_failed', 'last_partial_failed'])
  const collect = (card: ModuleCard | undefined, subtitle: string, actionTo: string) => {
    if (!card) return
    for (const item of card.items || []) {
      if (!badStatuses.has(item.status)) continue
      rows.push({
        key: `${card.key}-${item.id}`,
        title: item.label,
        subtitle,
        reason: (item.detail || '').trim() || '执行未成功',
        time: formatTimeLabel(item.time),
        actionLabel: '查看',
        actionTo,
        tone: 'red',
      })
    }
  }
  collect(data.modules.checkin, '每日签到', '/checkin')
  collect(data.modules.emby, 'Emby 保活', '/emby')
  collect(data.modules.subsonic, 'Subsonic 保活', '/subsonic')
  if (data.modules.monitor?.state === 'attention') {
    rows.push({
      key: 'monitor',
      title: 'Telegram 监控',
      subtitle: '消息监控',
      reason: data.modules.monitor.summary,
      time: formatTimeLabel(data.generated_at),
      actionLabel: '配置',
      actionTo: '/register',
      tone: 'amber',
    })
  }
  if (data.modules.messager?.state === 'attention') {
    rows.push({
      key: 'messager',
      title: '自动水群',
      subtitle: 'Messager',
      reason: data.modules.messager.summary,
      time: formatTimeLabel(data.generated_at),
      actionLabel: '配置',
      actionTo: '/telegram',
      tone: 'amber',
    })
  }
  return rows
})

// ---- 模块运行状态 ----
const moduleRows = computed<ModuleRow[]>(() => {
  const modules = overview.value?.modules
  const rows: ModuleRow[] = []
  const add = (title: string, card: ModuleCard | undefined) => {
    const state = card?.state ?? 'unknown'
    let status = '待执行'
    let tone: Tone = 'muted'
    switch (state) {
      case 'ok':
        status = '已调度'
        tone = 'green'
        break
      case 'mixed':
        status = '部分正常'
        tone = 'amber'
        break
      case 'pending':
        status = '进行中'
        tone = 'blue'
        break
      case 'attention':
        status = '有异常'
        tone = 'red'
        break
      case 'disabled':
        status = '已停用'
        tone = 'muted'
        break
      case 'empty':
        status = '未配置'
        tone = 'muted'
        break
      default:
        status = '待执行'
        tone = 'muted'
    }
    rows.push({ key: title, title, sub: card?.summary || '—', status, tone })
  }
  add('签到模块', modules?.checkin)
  add('Emby 保活', modules?.emby)
  add('Subsonic 保活', modules?.subsonic)
  if (modules?.monitor) {
    const monitorOn = modules.monitor.enabled
    const accounts = (registerData.value?.monitor.accounts || []).filter(
      (account) => account.enabled && account.monitor,
    ).length
    const hasAttention = modules.monitor.state === 'attention'
    rows.push({
      key: 'monitor',
      title: 'Telegram 监控',
      sub: monitorOn ? `${accounts} 个账号监听 · ${modules.monitor.summary}` : '未启用监控',
      status: monitorOn ? (hasAttention ? '有异常' : accounts > 0 ? '监听中' : '未配置') : '已停用',
      tone: monitorOn ? (hasAttention ? 'red' : accounts > 0 ? 'green' : 'muted') : 'muted',
    })
  }
  rows.push({
    key: 'backend',
    title: '后端进程',
    sub: backend.value.running
      ? `PID ${backend.value.pid ?? '—'} · ${backend.value.target || 'embykeeper'}`
      : 'Embykeeper 后端未运行',
    status: backend.value.running ? '运行中' : '已停止',
    tone: backend.value.running ? 'green' : 'muted',
  })
  return rows
})

onMounted(async () => {
  await Promise.all([fetchOverview(), fetchStatus()])
  connectStatusStream()
  nextTick(() => scrollToBottom('auto'))
  nowTimer = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 3000)
})

onBeforeUnmount(() => {
  disconnectStatusStream()
  if (nowTimer) window.clearInterval(nowTimer)
})
</script>

<template>
  <div class="space-y-5">
    <EkPageHeader
      eyebrow="Overview"
      title="概览"
      subtitle="所有业务模块的运行健康度与今日结果，异常项可直接跳转处理。"
    >
      <template #actions>
        <span v-if="overviewUpdatedAt" class="text-xs text-[var(--text-3)]">
          更新于 {{ overviewUpdatedAt }}
        </span>
        <UiButton size="sm" variant="secondary" :loading="refreshing" @click="refreshAll">
          <ArrowPathIcon class="h-4 w-4" aria-hidden="true" />
          刷新
        </UiButton>
        <UiButton size="sm" @click="go('/runinfo')">查看任务记录</UiButton>
      </template>
    </EkPageHeader>

    <div
      v-if="overviewError"
      class="flex items-start gap-2 rounded-[10px] border border-[var(--border)] bg-[var(--amber-soft)] px-4 py-3 text-sm text-[var(--amber)]"
    >
      <ExclamationTriangleIcon class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{{ overviewError }}</span>
    </div>

    <!-- KPI 卡片 -->
    <div class="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div class="flex flex-col rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-3 py-3 sm:px-4 sm:py-4">
        <div class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span class="text-xs font-medium text-[var(--text-2)]">今日签到</span>
          <span
            :class="[
              'inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium',
              toneText(pillTone(overviewPending ? 'default' : checkinPill.variant)),
            ]"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>{{ overviewPending ? '加载中' : checkinPill.label }}
          </span>
        </div>
        <p class="mt-2 text-[21px] font-semibold leading-7 tracking-tight tabular-nums sm:text-[26px] sm:leading-8 text-[var(--text)]">
          {{ overviewPending ? '…' : checkinValue }}
        </p>
        <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-[var(--text-3)]">
          <template v-if="checkinCard">
            <span v-if="checkinAttentionCount > 0">失败 {{ checkinAttentionCount }} 个</span>
            <span v-else>{{ checkinCard.summary }}</span>
            <button
              type="button"
              class="font-medium text-[var(--accent)] hover:underline"
              @click="go('/checkin')"
            >
              去查看
            </button>
          </template>
          <span v-else>{{ overviewPending ? '正在加载…' : '暂无数据' }}</span>
        </p>
      </div>

      <div class="flex flex-col rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-3 py-3 sm:px-4 sm:py-4">
        <div class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span class="text-xs font-medium text-[var(--text-2)]">Emby 保活</span>
          <span
            :class="[
              'inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium',
              toneText(pillTone(overviewPending ? 'default' : embyPill.variant)),
            ]"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>{{ overviewPending ? '加载中' : embyPill.label }}
          </span>
        </div>
        <p class="mt-2 text-[21px] font-semibold leading-7 tracking-tight tabular-nums sm:text-[26px] sm:leading-8 text-[var(--text)]">
          {{ overviewPending ? '…' : embyValue }}
        </p>
        <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-[var(--text-3)]">
          <template v-if="embyCard">
            <span v-if="embyAttentionCount > 0">失败 {{ embyAttentionCount }} 个</span>
            <span v-else>{{ embyCard.summary }}</span>
            <button
              type="button"
              class="font-medium text-[var(--accent)] hover:underline"
              @click="go('/emby')"
            >
              去查看
            </button>
          </template>
          <span v-else>{{ overviewPending ? '正在加载…' : '暂无数据' }}</span>
        </p>
      </div>

      <div class="flex flex-col rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-3 py-3 sm:px-4 sm:py-4">
        <div class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span class="text-xs font-medium text-[var(--text-2)]">进行中的抢注</span>
          <span
            :class="[
              'inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium',
              toneText(pillTone(overviewPending ? 'default' : registerPill.variant)),
            ]"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>{{ overviewPending ? '加载中' : registerPill.label }}
          </span>
        </div>
        <p class="mt-2 text-[21px] font-semibold leading-7 tracking-tight tabular-nums sm:text-[26px] sm:leading-8 text-[var(--text)]">
          {{ overviewPending ? '…' : registerValue }}
        </p>
        <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-[var(--text-3)]">
          <span class="min-w-0 truncate">{{ overviewPending ? '正在加载…' : registerSub }}</span>
          <button
            type="button"
            class="font-medium text-[var(--accent)] hover:underline"
            @click="go('/register')"
          >
            查看
          </button>
        </p>
      </div>

      <div class="flex flex-col rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-3 py-3 sm:px-4 sm:py-4">
        <div class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <span class="text-xs font-medium text-[var(--text-2)]">AI 视觉服务</span>
          <span
            :class="[
              'inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium',
              toneText(pillTone(overviewPending ? 'default' : aiPill.variant)),
            ]"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>{{ overviewPending ? '加载中' : aiPill.label }}
          </span>
        </div>
        <p
          class="mt-2 truncate text-[16px] font-semibold leading-7 tracking-tight text-[var(--text)] sm:text-[20px] sm:leading-8"
          :title="aiModel"
        >
          {{ overviewPending ? '…' : aiModel }}
        </p>
        <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-xs text-[var(--text-3)]">
          <span>{{ overviewPending ? '正在加载…' : aiSub }}</span>
          <button
            type="button"
            class="font-medium text-[var(--accent)] hover:underline"
            @click="go('/capability')"
          >
            配置
          </button>
        </p>
      </div>
    </div>

    <div class="grid gap-4 xl:grid-cols-5">
      <!-- 需要处理 -->
      <section class="rounded-[10px] border border-[var(--border)] bg-[var(--panel)] xl:col-span-3">
        <div class="flex items-center justify-between gap-3 px-4 pb-3 pt-4 sm:px-5">
          <div>
            <h2 class="text-sm font-semibold text-[var(--text)]">需要处理</h2>
            <p class="mt-0.5 text-xs text-[var(--text-3)]">只列出执行失败与本日需要关注的项</p>
          </div>
          <span
            :class="[
              'rounded-[5px] px-2 py-0.5 text-[11px] font-medium',
              attentionRows.length
                ? 'bg-[var(--red-soft)] text-[var(--red)]'
                : 'bg-[var(--panel-hover)] text-[var(--text-3)]',
            ]"
          >
            {{ attentionRows.length }} 项
          </span>
        </div>
        <div v-if="attentionRows.length" class="overflow-x-auto px-4 pb-3 sm:px-5">
          <table class="w-full min-w-[520px] border-collapse text-left text-sm">
            <thead>
              <tr class="border-b border-[var(--border)] text-xs text-[var(--text-3)]">
                <th class="py-2 pr-3 font-medium">事项</th>
                <th class="py-2 pr-3 font-medium">原因</th>
                <th class="py-2 pr-3 font-medium">时间</th>
                <th class="py-2 text-right font-medium">操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in attentionRows"
                :key="row.key"
                class="border-b border-[var(--border)] last:border-0"
              >
                <td class="py-3 pr-3 align-top">
                  <div class="font-medium text-[var(--text)]">{{ row.title }}</div>
                  <div class="mt-0.5 text-xs text-[var(--text-3)]">{{ row.subtitle }}</div>
                </td>
                <td class="py-3 pr-3 align-top">
                  <span :class="['inline-flex items-start gap-1.5 text-[13px]', toneText(row.tone)]">
                    <span class="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-current"></span>
                    <span>{{ row.reason }}</span>
                  </span>
                </td>
                <td class="whitespace-nowrap py-3 pr-3 align-top font-mono text-xs text-[var(--text-3)]">
                  {{ row.time }}
                </td>
                <td class="whitespace-nowrap py-3 text-right align-top">
                  <button
                    type="button"
                    class="text-xs font-medium text-[var(--accent)] hover:underline"
                    @click="go(row.actionTo)"
                  >
                    {{ row.actionLabel }}
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="px-4 pb-4 sm:px-5">
          <EkEmpty text="当前没有需要处理的事项" />
        </div>
      </section>

      <!-- 模块运行状态 -->
      <section class="rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-4 py-4 sm:px-5 xl:col-span-2">
        <div class="mb-1">
          <h2 class="text-sm font-semibold text-[var(--text)]">模块运行状态</h2>
          <p class="mt-0.5 text-xs text-[var(--text-3)]">业务模块与后台进程一览</p>
        </div>
        <ul class="divide-y divide-[var(--border)]">
          <li v-for="row in moduleRows" :key="row.key" class="flex items-center justify-between gap-3 py-3">
            <div class="min-w-0">
              <div class="truncate text-[13px] font-medium text-[var(--text)]">{{ row.title }}</div>
              <div class="mt-0.5 truncate text-xs text-[var(--text-3)]" :title="row.sub">{{ row.sub }}</div>
            </div>
            <span :class="['inline-flex shrink-0 items-center gap-1.5 text-xs font-medium', toneText(row.tone)]">
              <span class="h-1.5 w-1.5 rounded-full bg-current"></span>{{ row.status }}
            </span>
          </li>
        </ul>
      </section>
    </div>

    <!-- 后端进程与日志 -->
    <section class="overflow-hidden rounded-[10px] border border-[var(--border)] bg-[var(--panel)]">
      <div class="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] px-4 py-4 sm:px-5">
        <div>
          <h2 class="text-sm font-semibold text-[var(--text)]">后端进程与日志</h2>
          <p class="mt-0.5 text-xs text-[var(--text-3)]">Embykeeper 后台服务运行状态与实时输出</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span
            :class="[
              'inline-flex items-center gap-1.5 text-xs font-medium',
              backend.running ? 'text-[var(--green)]' : 'text-[var(--text-3)]',
            ]"
          >
            <span class="h-1.5 w-1.5 rounded-full bg-current"></span>
            {{ backend.running ? '后端运行中' : '后端已停止' }}
          </span>
          <span v-if="lastUpdated" class="text-xs text-[var(--text-3)]">更新于 {{ lastUpdated }}</span>
          <UiButton
            v-if="!backend.running"
            size="sm"
            :loading="actionLoading === 'start'"
            @click="handleAction('start')"
          >
            <PlayCircleIcon class="h-4 w-4" aria-hidden="true" />
            启动
          </UiButton>
          <template v-else>
            <UiButton
              size="sm"
              variant="secondary"
              :loading="actionLoading === 'restart'"
              @click="handleAction('restart')"
            >
              <ArrowPathIcon class="h-4 w-4" aria-hidden="true" />
              重启
            </UiButton>
            <UiButton
              size="sm"
              variant="danger"
              :loading="actionLoading === 'stop'"
              @click="handleAction('stop')"
            >
              <StopCircleIcon class="h-4 w-4" aria-hidden="true" />
              停止
            </UiButton>
          </template>
        </div>
      </div>

      <div
        v-if="error"
        class="mx-4 mt-4 flex items-start gap-2 rounded-[8px] border border-[var(--border)] bg-[var(--amber-soft)] px-4 py-3 text-sm text-[var(--amber)] sm:mx-5"
      >
        <ExclamationTriangleIcon class="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{{ error }}</span>
      </div>

      <div class="relative mt-4 border-t border-[var(--border)]">
        <div class="flex items-center justify-between px-4 py-2.5 sm:px-5">
          <span class="text-xs font-medium text-[var(--text-2)]">实时日志</span>
          <span class="inline-flex items-center gap-1.5 text-[11px] text-[var(--text-3)]">
            <span class="relative flex h-2 w-2">
              <span
                v-if="statusStreamConnected"
                class="absolute inline-flex h-full w-full animate-ping rounded-full bg-[var(--green)] opacity-60"
              ></span>
              <span
                :class="[
                  'relative inline-flex h-2 w-2 rounded-full',
                  statusStreamConnected ? 'bg-[var(--green)]' : 'bg-[var(--amber)]',
                ]"
              ></span>
            </span>
            {{ streamStatusText }}
          </span>
        </div>
        <div
          ref="terminalRef"
          class="ek-terminal relative h-[min(380px,55dvh)] min-h-48 overflow-auto px-4 pb-4 sm:px-5"
          @scroll="updateScrollState"
        >
          <pre
            v-if="activeTerminalLines.length"
            class="min-h-full whitespace-pre-wrap break-words font-mono text-xs leading-6 text-[var(--text-2)]"
            v-html="coloredTerminalHtml"
          ></pre>
          <div v-else class="flex h-full min-h-40 items-center justify-center text-sm text-[var(--text-3)]">
            暂无可显示的日志。
          </div>
        </div>
        <button
          v-if="showScrollButton"
          type="button"
          class="absolute bottom-5 right-5 inline-flex h-10 w-10 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--panel-hover)] text-[var(--text-2)] transition hover:border-[var(--border-strong)]"
          @click="scrollToBottom()"
        >
          <span
            v-if="hasUnreadLogs"
            class="ek-log-ripple pointer-events-none absolute inset-0 rounded-full border border-sky-300/60"
          ></span>
          <ChevronDownIcon class="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    </section>
  </div>
</template>
