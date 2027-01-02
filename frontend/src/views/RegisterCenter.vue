<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import {
  ArrowPathIcon,
  CheckCircleIcon,
  ClockIcon,
  PencilSquareIcon,
  PlusIcon,
  TrashIcon,
} from '@heroicons/vue/24/outline'
import Switch from '@/components/Switch.vue'
import EkEmpty from '@/components/ek/EkEmpty.vue'
import EkStat from '@/components/ek/EkStat.vue'
import UiButton from '@/components/ui/UiButton.vue'
import { useAuthStore } from '@/stores/auth'

type TaskStatus = 'scheduled' | 'running' | 'success' | 'failed' | 'timeout' | 'cancelled' | 'interrupted' | string

type RegisterTask = {
  id: string
  bot: string
  username: string
  account: string
  source: string
  reason: string
  status: TaskStatus
  duration: number | null
  created_at: string
  scheduled_at: string | null
  started_at: string | null
  finished_at: string | null
  message: string
}

type MonitorAccount = {
  phone: string
  phone_masked: string
  enabled: boolean
  monitor: boolean
}

type MonitorSiteItem = {
  name: string
  kind: string
  bot?: string | null
  builtin?: boolean
  display_name: string
  in_site_list: boolean
  options: Record<string, unknown>
}

type MonitorRun = {
  id: string
  description: string
  status: string
  status_info: string
  start_time: string | null
  end_time: string | null
  duration: number | null
}

type ModuleSwitches = {
  checkiner_enabled: boolean
  monitor_enabled: boolean
  messager_enabled: boolean
  registrar_enabled: boolean
}

type RegisterTasksResponse = {
  active: RegisterTask[]
  history: RegisterTask[]
  monitor: {
    enabled: boolean
    accounts: MonitorAccount[]
    sites: MonitorSiteItem[]
    recent_runs: MonitorRun[]
  }
  llm_configured: boolean
  module_switches: ModuleSwitches
}

const auth = useAuthStore()

const data = ref<RegisterTasksResponse | null>(null)
const loading = ref(false)
const savingSwitch = ref(false)
const savingAccount = ref<string | null>(null)
const savingSite = ref(false)
const deletingSite = ref<string | null>(null)
const error = ref('')
const notice = ref('')
const updatedAt = ref<string | null>(null)
const autoRefresh = ref(true)
const nowTs = ref(Date.now())

type BadgeVariant = 'success' | 'info' | 'error' | 'warning' | 'default'

const TASK_STATUS_META: Record<string, { label: string; variant: BadgeVariant }> = {
  scheduled: { label: '等待定时', variant: 'warning' },
  running: { label: '抢注中', variant: 'info' },
  success: { label: '成功', variant: 'success' },
  failed: { label: '失败', variant: 'error' },
  timeout: { label: '超时', variant: 'warning' },
  cancelled: { label: '已取消', variant: 'default' },
  interrupted: { label: '进程中断', variant: 'default' },
}

const RUN_STATUS_LABELS: Record<string, { label: string; variant: BadgeVariant }> = {
  running: { label: '运行中', variant: 'info' },
  initializing: { label: '初始化', variant: 'info' },
  pending: { label: '等待', variant: 'warning' },
  success: { label: '成功', variant: 'success' },
  fail: { label: '失败', variant: 'error' },
  error: { label: '异常', variant: 'error' },
  cancelled: { label: '已取消', variant: 'default' },
  ignore: { label: '已忽略', variant: 'default' },
  noneed: { label: '无需操作', variant: 'info' },
  skip: { label: '跳过', variant: 'default' },
  reschedule: { label: '已重排', variant: 'warning' },
}

const SOURCE_LABELS: Record<string, string> = {
  llm: '公告解析',
  static: '静态规则',
}

const inputClass =
  'block w-full rounded-[14px] border-0 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 ring-1 ring-inset ring-slate-200 focus:ring-2 focus:ring-primary-600 disabled:bg-slate-100 disabled:text-slate-400'

const asMessage = (e: unknown) => (e instanceof Error ? e.message : String(e))

const phoneDigits = (phone: string) => String(phone || '').replace(/\D/g, '')

const taskStatusMeta = (status: string) =>
  TASK_STATUS_META[status] || { label: status || '未知', variant: 'default' as BadgeVariant }

const runStatusMeta = (status: string) =>
  RUN_STATUS_LABELS[status] || { label: status || '未知', variant: 'default' as BadgeVariant }

function formatTime(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '—'
  const value = Number(seconds)
  if (!Number.isFinite(value) || value < 0) return '—'
  if (value < 60) return `${value.toFixed(0)} 秒`
  return `${(value / 60).toFixed(1)} 分钟`
}

const botInitial = (bot: string) => (bot ? bot.charAt(0).toUpperCase() : '?')

const botGradient = (bot: string) => {
  const gradients = ['g1', 'g2', 'g3']
  let hash = 0
  for (let i = 0; i < bot.length; i += 1) hash = (hash * 31 + bot.charCodeAt(i)) % 997
  return gradients[hash % gradients.length]
}

const taskElapsedSeconds = (task: RegisterTask): number => {
  if (!task.started_at) return 0
  const start = new Date(task.started_at).getTime()
  if (Number.isNaN(start)) return 0
  return Math.max(0, Math.floor((nowTs.value - start) / 1000))
}

const taskProgressPercent = (task: RegisterTask): number => {
  const total = Number(task.duration)
  if (!Number.isFinite(total) || total <= 0) return 100
  return Math.min(100, Math.round((taskElapsedSeconds(task) / total) * 100))
}

const summary = computed(() => {
  const active = data.value?.active || []
  const history = data.value?.history || []
  const accounts = data.value?.monitor.accounts || []
  return {
    active: active.length,
    running: active.filter((t) => t.status === 'running').length,
    scheduled: active.filter((t) => t.status === 'scheduled').length,
    monitorAccounts: accounts.filter((a) => a.enabled && a.monitor).length,
    totalAccounts: accounts.length,
    success: history.filter((t) => t.status === 'success').length,
    failed: history.filter((t) => t.status === 'failed' || t.status === 'timeout').length,
  }
})

const monitorSites = computed<MonitorSiteItem[]>(() => data.value?.monitor.sites || [])
const builtinSites = computed(() => monitorSites.value.filter((s) => s.builtin))
const recentRuns = computed(() => data.value?.monitor.recent_runs || [])

const optionSummary = (site: MonitorSiteItem): string => {
  const opts = site.options || {}
  const parts: string[] = []
  if (opts.chat_name) parts.push(`频道 ${String(opts.chat_name)}`)
  if (opts.llm_register) parts.push('LLM 抢注')
  const ra = opts.register_accounts
  const raCount = Array.isArray(ra) ? ra.length : typeof ra === 'string' && ra.trim() ? ra.split(',').filter(Boolean).length : 0
  parts.push(raCount ? `指定 ${raCount} 个账号抢注` : '监听账号自抢')
  if (opts.try_register_bot) parts.push(`静态抢注 @${String(opts.try_register_bot)}`)
  if (opts.register_username) parts.push(`用户名 ${String(opts.register_username)}`)
  if (opts.register_lead_seconds !== undefined && opts.register_lead_seconds !== null) {
    parts.push(`提前 ${String(opts.register_lead_seconds)}s`)
  }
  if (opts.register_duration !== undefined && opts.register_duration !== null) {
    parts.push(`持续 ${String(opts.register_duration)}s`)
  }
  return parts.join(' · ') || '使用默认选项'
}

const fetchTasks = async (silent = false) => {
  if (silent && loading.value) return
  if (!silent) loading.value = true
  error.value = ''
  try {
    const res = await auth.request<RegisterTasksResponse>('/ops/register-tasks')
    data.value = res
    updatedAt.value = new Date().toLocaleTimeString('zh-CN')
    nowTs.value = Date.now()
  } catch (e) {
    if (!silent) error.value = asMessage(e)
  } finally {
    if (!silent) loading.value = false
  }
}

const saveModuleSwitch = async (key: keyof ModuleSwitches, value: boolean) => {
  if (!data.value) return
  savingSwitch.value = true
  error.value = ''
  try {
    const next: ModuleSwitches = { ...data.value.module_switches, [key]: value }
    await auth.request('/telegram/settings', {
      method: 'POST',
      body: JSON.stringify(next),
    })
    notice.value = value ? '监控模块已开启' : '监控模块已关闭'
    await fetchTasks()
  } catch (e) {
    error.value = asMessage(e)
  } finally {
    savingSwitch.value = false
  }
}

const toggleAccountMonitor = async (account: MonitorAccount, value: boolean) => {
  savingAccount.value = account.phone
  error.value = ''
  notice.value = ''
  try {
    await auth.request(`/telegram/accounts/${encodeURIComponent(account.phone)}`, {
      method: 'PUT',
      body: JSON.stringify({ phone: account.phone, monitor: value }),
    })
    notice.value = `${account.phone_masked} 监控已${value ? '开启' : '关闭'}`
    await fetchTasks()
  } catch (e) {
    error.value = asMessage(e)
  } finally {
    savingAccount.value = null
  }
}

// --- 监控/抢注站点编辑 ---
const formOpen = ref(false)
const editingName = ref('')
const formError = ref('')
const resetSiteForm = () => {
  siteForm.template = 'templ_a'
  siteForm.bot = ''
  siteForm.chat_name = ''
  siteForm.chat_keywords = ''
  siteForm.llm_register = true
  siteForm.register_username = ''
  siteForm.register_password = ''
  siteForm.register_lead_seconds = 30
  siteForm.register_duration = 600
  siteForm.try_register_bot = ''
  siteForm.register_accounts = []
}

const siteForm = reactive({
  template: 'templ_a',
  bot: '',
  chat_name: '',
  chat_keywords: '',
  llm_register: true,
  register_username: '',
  register_password: '',
  register_lead_seconds: 30 as number | string,
  register_duration: 600 as number | string,
  try_register_bot: '',
  register_accounts: [] as string[],
})

const openCreate = () => {
  editingName.value = ''
  formError.value = ''
  resetSiteForm()
  formOpen.value = true
}

const parseKeywords = (value: string): string | string[] | null => {
  const items = value
    .split(/[,，\n]/)
    .map((item) => item.trim())
    .filter(Boolean)
  if (!items.length) return null
  return items.length === 1 ? items[0] : items
}

const openEdit = (site: MonitorSiteItem) => {
  editingName.value = site.name
  formError.value = ''
  resetSiteForm()
  const match = site.name.match(/^templ_(\w+)<(.+)>$/)
  if (match) {
    siteForm.template = `templ_${match[1]}`
    siteForm.bot = match[2]
  }
  const opts = site.options || {}
  siteForm.chat_name = typeof opts.chat_name === 'string' ? opts.chat_name : ''
  const kw = opts.chat_keyword
  siteForm.chat_keywords = Array.isArray(kw) ? kw.join(', ') : typeof kw === 'string' ? kw : ''
  siteForm.llm_register = Boolean(opts.llm_register)
  siteForm.register_username = typeof opts.register_username === 'string' ? opts.register_username : ''
  siteForm.register_password = typeof opts.register_password === 'string' ? opts.register_password : ''
  siteForm.register_lead_seconds =
    typeof opts.register_lead_seconds === 'number' ? opts.register_lead_seconds : 30
  siteForm.register_duration = typeof opts.register_duration === 'number' ? opts.register_duration : 600
  siteForm.try_register_bot = typeof opts.try_register_bot === 'string' ? opts.try_register_bot : ''
  const ra = opts.register_accounts
  const raList = Array.isArray(ra)
    ? ra
    : typeof ra === 'string' && ra.trim()
      ? ra.split(',')
      : []
  siteForm.register_accounts = raList.map((x) => phoneDigits(String(x))).filter(Boolean)
  formOpen.value = true
}

const saveSite = async () => {
  formError.value = ''
  const bot = siteForm.bot.trim().replace(/^@/, '')
  if (!bot) {
    formError.value = '请填写频道用户名'
    return
  }
  if (!/^[A-Za-z0-9_]+$/.test(bot)) {
    formError.value = '频道用户名只能包含字母、数字和下划线'
    return
  }
  const options: Record<string, unknown> = {}
  const chatName = siteForm.chat_name.trim() || `@${bot}`
  options.chat_name = chatName
  const keywords = parseKeywords(siteForm.chat_keywords)
  if (keywords) options.chat_keyword = keywords
  if (siteForm.llm_register) options.llm_register = true
  const username = siteForm.register_username.trim()
  if (username) options.register_username = username
  const password = siteForm.register_password.trim()
  if (password) options.register_password = password
  const lead = Number(siteForm.register_lead_seconds)
  if (Number.isFinite(lead) && lead >= 0) options.register_lead_seconds = Math.floor(lead)
  const duration = Number(siteForm.register_duration)
  if (Number.isFinite(duration) && duration >= 1) options.register_duration = Math.floor(duration)
  const staticBot = siteForm.try_register_bot.trim().replace(/^@/, '')
  if (staticBot) options.try_register_bot = staticBot
  if (siteForm.register_accounts.length) options.register_accounts = [...siteForm.register_accounts]

  savingSite.value = true
  try {
    await auth.request('/sites/custom', {
      method: 'POST',
      body: JSON.stringify({
        type: 'monitor',
        kind: 'template',
        template: siteForm.template,
        bot,
        in_site_list: true,
        options,
      }),
    })
    notice.value = `已保存监控站点 ${siteForm.template}<${bot}>`
    formOpen.value = false
    editingName.value = ''
    await fetchTasks()
  } catch (e) {
    formError.value = asMessage(e)
  } finally {
    savingSite.value = false
  }
}

const deleteSite = async (site: MonitorSiteItem) => {
  if (!window.confirm(`确定删除监控站点 ${site.name} 吗？`)) return
  deletingSite.value = site.name
  error.value = ''
  notice.value = ''
  try {
    await auth.request(
      `/sites/custom?type=monitor&name=${encodeURIComponent(site.name)}`,
      { method: 'DELETE' },
    )
    notice.value = `已删除监控站点 ${site.name}`
    await fetchTasks()
  } catch (e) {
    error.value = asMessage(e)
  } finally {
    deletingSite.value = null
  }
}

let timer: number | undefined
const tick = () => {
  nowTs.value = Date.now()
  // 标签页隐藏时不发请求, 切回后再由下一轮补齐
  if (autoRefresh.value && document.visibilityState === 'visible') fetchTasks(true)
}
onMounted(() => {
  fetchTasks()
  timer = window.setInterval(tick, 10000)
  document.addEventListener('visibilitychange', tick)
})

onUnmounted(() => {
  if (timer) window.clearInterval(timer)
  document.removeEventListener('visibilitychange', tick)
})
</script>

<template>
  <div class="space-y-6">
    <!-- 页头 -->
    <section class="ek-hero overflow-hidden">
      <div class="flex flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-6 sm:py-5">
        <div class="space-y-1">
          <h1 class="text-[21px] font-semibold tracking-tight text-slate-900">抢注与监控</h1>
          <p class="text-[13.5px] text-slate-500">上半部分看抢注执行与结果，下半部分配置监听频道、抢注账号与参数</p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <label class="flex cursor-pointer items-center gap-2 text-xs text-slate-500">
            <Switch v-model="autoRefresh" size="sm" aria-label="自动刷新" />
            10s 自动刷新
          </label>
          <span v-if="updatedAt" class="text-xs text-slate-400">更新于 {{ updatedAt }}</span>
          <UiButton size="sm" variant="secondary" :loading="loading" @click="fetchTasks()">
            <ArrowPathIcon class="h-4 w-4" aria-hidden="true" />
            刷新
          </UiButton>
        </div>
      </div>
      <div class="grid grid-cols-2 gap-3 px-5 pb-5 sm:grid-cols-4 sm:px-7 sm:pb-6">
        <EkStat label="进行中任务" :value="summary.active" :sub="`${summary.running} 抢注中 · ${summary.scheduled} 等待定时`" tone="blue" />
        <EkStat label="监控账号" :value="`${summary.monitorAccounts} / ${summary.totalAccounts}`" sub="账号需启用后才参与监控" tone="purple" />
        <EkStat label="抢注成功" :value="summary.success" sub="历史累计" tone="green" />
        <EkStat label="失败 / 超时" :value="summary.failed" sub="多因未开注或席位不足" tone="red" />
      </div>
    </section>

    <div v-if="error" class="rounded-[16px] bg-rose-50 px-4 py-3 text-sm text-rose-700">{{ error }}</div>
    <div v-if="notice" class="rounded-[16px] bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{{ notice }}</div>
    <div
      v-if="data && !data.llm_configured"
      class="rounded-[16px] border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800"
    >
      尚未配置智能模型，资讯频道公告将无法自动解析。请先到
      <router-link to="/capability" class="font-medium underline">AI 与验证码</router-link>
      页面配置模型服务。
    </div>

    <!-- 当前抢注任务 -->
    <section>
      <div class="mb-3 flex items-center justify-between">
        <h2 class="text-base font-semibold text-slate-900">当前抢注任务</h2>
        <span class="text-xs text-slate-400">等待定时或正在轮询注册的实时任务</span>
      </div>
      <EkEmpty v-if="!(data?.active || []).length">
        当前没有进行中的抢注任务。资讯频道公告解析到开注信息后，任务会自动出现在这里。
      </EkEmpty>
      <div v-else class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <div
          v-for="task in data?.active || []"
          :key="task.id"
          class="rounded-[18px] border border-slate-200/80 bg-white p-4 transition-all hover:-translate-y-0.5 hover:shadow-[0_16px_36px_-22px_rgba(15,23,42,0.4)]"
        >
          <div class="flex items-center gap-3">
            <div
              :class="[
                'grid h-10 w-10 shrink-0 place-items-center rounded-[13px] text-base font-bold text-white',
                botGradient(task.bot),
              ]"
            >
              {{ botInitial(task.bot) }}
            </div>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold text-slate-900">@{{ task.bot }}</p>
              <p class="mt-0.5 truncate font-mono text-xs text-slate-400">{{ task.username || '自动用户名' }}</p>
            </div>
            <span
              v-if="task.status === 'running'"
              class="ek-pulse-dot h-2.5 w-2.5 rounded-full bg-sky-500 text-sky-500"
              title="抢注中"
            />
            <ClockIcon v-else-if="task.status === 'scheduled'" class="h-5 w-5 text-amber-500" aria-hidden="true" />
          </div>
          <div class="mt-3 flex flex-wrap gap-1.5">
            <span
              :class="[
                'inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium',
                task.status === 'running' ? 'bg-sky-50 text-sky-700' : 'bg-amber-50 text-amber-700',
              ]"
            >
              {{ taskStatusMeta(task.status).label }}
            </span>
            <span class="rounded-lg bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
              {{ SOURCE_LABELS[task.source] || task.source || '—' }}
            </span>
            <span v-if="task.reason" class="rounded-lg bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
              {{ task.reason }}
            </span>
          </div>
          <p class="mt-2.5 text-xs text-slate-500">执行账号：<span class="font-mono">{{ task.account || '监听账号' }}</span></p>
          <div class="mt-3">
            <div class="h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div
                class="h-full rounded-full bg-gradient-to-r from-primary-500 to-sky-400 transition-all duration-700"
                :style="{ width: `${taskProgressPercent(task)}%` }"
              />
            </div>
            <div class="mt-1.5 flex justify-between text-[11px] text-slate-400">
              <span v-if="task.status === 'scheduled'">计划 {{ formatTime(task.scheduled_at) }}</span>
              <span v-else>已轮询 {{ taskElapsedSeconds(task) }}s</span>
              <span v-if="task.duration">上限 {{ task.duration }}s</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- 抢注结果时间线 -->
    <section>
      <div class="mb-3 flex items-center justify-between">
        <h2 class="text-base font-semibold text-slate-900">抢注结果</h2>
        <span class="text-xs text-slate-400">最近 50 条已结束的记录（缓存持久化，重启不丢失）</span>
      </div>
      <div class="rounded-[20px] border border-slate-200/80 bg-white p-5">
        <EkEmpty v-if="!(data?.history || []).length">还没有抢注结果记录。</EkEmpty>
        <div v-else class="relative pl-7">
          <span class="absolute bottom-2 left-[9px] top-2 w-0.5 rounded bg-slate-200/80" aria-hidden="true" />
          <div v-for="task in (data?.history || []).slice(0, 20)" :key="task.id" class="relative py-2.5">
            <span
              class="absolute -left-7 top-4 h-3 w-3 rounded-full border-[3px] border-white"
              :class="{
                'bg-emerald-500': task.status === 'success',
                'bg-rose-500': task.status === 'failed',
                'bg-amber-400': task.status === 'timeout',
                'bg-slate-300': task.status === 'cancelled' || task.status === 'interrupted',
              }"
              aria-hidden="true"
            />
            <div class="flex flex-wrap items-center gap-2">
              <span
                :class="[
                  'inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium',
                  task.status === 'success'
                    ? 'bg-emerald-50 text-emerald-700'
                    : task.status === 'failed'
                      ? 'bg-rose-50 text-rose-700'
                      : task.status === 'timeout'
                        ? 'bg-amber-50 text-amber-700'
                        : 'bg-slate-100 text-slate-500',
                ]"
              >
                {{ taskStatusMeta(task.status).label }}
              </span>
              <b class="text-sm text-slate-900">@{{ task.bot }}</b>
              <span class="font-mono text-xs text-slate-400">{{ task.username || '—' }}</span>
              <span class="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600" title="执行抢注的账号">
                账号 {{ task.account || '—' }}
              </span>
              <span class="text-xs text-slate-400">{{ formatTime(task.started_at || task.created_at) }}</span>
            </div>
            <p class="mt-1 text-xs leading-5 text-slate-500">
              {{ task.message || '—' }}
              <span class="text-slate-300">·</span>
              {{ SOURCE_LABELS[task.source] || task.source || '—' }}
              <template v-if="task.reason"> · {{ task.reason }}</template>
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- 监控配置 -->
    <section>
      <div class="mb-3 flex items-center justify-between">
        <h2 class="text-base font-semibold text-slate-900">监控配置</h2>
        <span class="text-xs text-slate-400">总开关与账号开关实时生效</span>
      </div>
      <div class="rounded-[20px] border border-slate-200/80 bg-white p-5">
        <div class="flex flex-wrap items-center justify-between gap-3 rounded-[14px] bg-slate-50 px-4 py-3">
          <div>
            <p class="text-sm font-medium text-slate-900">启用群组监控模块</p>
            <p class="mt-0.5 text-xs text-slate-400">关闭后所有账号的监控任务停止，抢注也不会由公告触发</p>
          </div>
          <Switch
            :model-value="data?.module_switches.monitor_enabled ?? false"
            :disabled="savingSwitch"
            aria-label="启用群组监控模块"
            @change="saveModuleSwitch('monitor_enabled', $event)"
          />
        </div>

        <div class="mt-4">
          <p class="mb-2 text-sm font-medium text-slate-900">账号监控开关</p>
          <EkEmpty v-if="!(data?.monitor.accounts || []).length">
            还没有 Telegram 账号，请先到「Telegram 账号」页添加。
          </EkEmpty>
          <div v-else class="space-y-2">
            <div
              v-for="account in data?.monitor.accounts || []"
              :key="account.phone"
              class="flex items-center gap-3 rounded-[14px] border border-slate-200/80 bg-white px-4 py-2.5"
            >
              <div class="grid h-8 w-8 shrink-0 place-items-center rounded-[11px] bg-primary-50 text-sm font-bold text-primary-600">
                {{ account.phone_masked.slice(-2) }}
              </div>
              <div class="min-w-0 flex-1">
                <b class="font-mono text-xs text-slate-800">{{ account.phone_masked }}</b>
                <span class="ml-2 text-xs" :class="account.enabled ? 'text-emerald-600' : 'text-slate-400'">
                  {{ account.enabled ? '已启用' : '已停用' }}
                </span>
              </div>
              <Switch
                :model-value="account.monitor"
                :disabled="savingAccount === account.phone || !account.enabled"
                size="sm"
                :aria-label="`${account.phone_masked} 监控开关`"
                @change="toggleAccountMonitor(account, $event)"
              />
            </div>
            <p class="text-[11px] text-slate-400">
              这里的开关只控制该账号是否「监听频道消息」；真正用哪个账号去注册 Bot，由下面每个频道的「执行抢注的账号」决定。
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- 监控与抢注频道 -->
    <section>
      <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-semibold text-slate-900">监控与抢注频道</h2>
          <p class="mt-0.5 text-xs text-slate-500">每个频道可单独配置监听关键词、抢注参数和由哪个账号执行抢注</p>
        </div>
        <UiButton size="sm" @click="openCreate">
          <PlusIcon class="h-4 w-4" aria-hidden="true" />
          新增监控频道
        </UiButton>
      </div>
      <EkEmpty v-if="!monitorSites.length" class="mb-3">还没有配置监控频道，点击右上角「新增监控频道」开始配置。</EkEmpty>
      <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <!-- 频道卡 -->
        <div
          v-for="site in monitorSites"
          :key="site.name"
          class="rounded-[18px] border border-slate-200/80 bg-white p-4 transition-all hover:-translate-y-0.5 hover:shadow-[0_16px_36px_-22px_rgba(15,23,42,0.4)]"
        >
          <div class="flex items-center gap-3">
            <div
              :class="[
                'grid h-10 w-10 shrink-0 place-items-center rounded-[13px] text-base font-bold text-white',
                botGradient(site.bot || site.name),
              ]"
            >
              {{ botInitial(site.bot || site.name) }}
            </div>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold text-slate-900">@{{ site.bot || site.name }}</p>
              <p class="mt-0.5 truncate text-[11px] text-slate-400">
                {{ site.builtin ? '内置监控站点' : site.in_site_list ? '监控已启用' : '未加入站点列表' }}
              </p>
            </div>
            <Switch
              v-if="!site.builtin"
              :model-value="site.in_site_list"
              disabled
              size="sm"
              :aria-label="`${site.name} 启用状态`"
            />
          </div>
          <div class="mt-3 flex flex-wrap gap-1.5">
            <span class="rounded-lg bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">{{ optionSummary(site) }}</span>
          </div>
          <div class="mt-3 flex items-center justify-between">
            <span class="font-mono text-[11px] text-slate-400">{{ site.name }}</span>
            <div v-if="!site.builtin && site.kind.startsWith('templ_')" class="flex gap-1.5">
              <button class="grid h-8 w-8 place-items-center rounded-[10px] bg-slate-100 text-slate-500 transition-colors hover:bg-primary-50 hover:text-primary-600" title="编辑" @click="openEdit(site)">
                <PencilSquareIcon class="h-4 w-4" aria-hidden="true" />
              </button>
              <button
                class="grid h-8 w-8 place-items-center rounded-[10px] bg-slate-100 text-slate-500 transition-colors hover:bg-rose-50 hover:text-rose-600"
                title="删除"
                :disabled="deletingSite === site.name"
                @click="deleteSite(site)"
              >
                <TrashIcon class="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </div>
      <EkEmpty v-if="!monitorSites.length && formOpen">
        填写上方表单并保存后，监控频道会显示在这里。
      </EkEmpty>
    </section>

    <!-- 最近监控运行 -->
    <section>
      <div class="mb-3 flex items-center justify-between">
        <h2 class="text-base font-semibold text-slate-900">最近监控运行记录</h2>
        <span class="text-xs text-slate-400">来自任务运行记录</span>
      </div>
      <div class="rounded-[20px] border border-slate-200/80 bg-white p-5">
        <EkEmpty v-if="!recentRuns.length">暂无监控运行记录。</EkEmpty>
        <div v-else>
          <div
            v-for="run in recentRuns"
            :key="run.id"
            class="flex items-center gap-3 border-b border-slate-100 py-2.5 text-sm last:border-b-0"
          >
            <span
              :class="[
                'inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium',
                run.status === 'running'
                  ? 'bg-sky-50 text-sky-700'
                  : run.status === 'success'
                    ? 'bg-emerald-50 text-emerald-700'
                    : run.status === 'fail' || run.status === 'error'
                      ? 'bg-rose-50 text-rose-700'
                      : 'bg-slate-100 text-slate-500',
              ]"
            >
              {{ runStatusMeta(run.status).label }}
            </span>
            <span class="min-w-0 flex-1 truncate text-slate-600">{{ run.description }}</span>
            <span class="text-xs text-slate-400">{{ formatTime(run.start_time) }}</span>
            <span class="w-16 text-right text-xs text-slate-400">{{ formatDuration(run.duration) }}</span>
          </div>
        </div>
      </div>
    </section>

    <!-- 新增/编辑表单 -->
    <div v-if="formOpen" class="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div class="absolute inset-0 bg-slate-900/50 backdrop-blur-sm" @click="formOpen = false" />
      <div class="relative max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-[22px] border border-slate-200/80 bg-white p-6 shadow-[0_30px_80px_-30px_rgba(15,23,42,0.6)]">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="text-base font-semibold text-slate-900">
            {{ editingName ? `编辑 ${editingName}` : '新增监控/抢注频道' }}
          </h3>
          <button class="text-slate-400 hover:text-slate-600" @click="formOpen = false">✕</button>
        </div>
        <div v-if="formError" class="mb-3 rounded-[12px] bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {{ formError }}
        </div>
        <div class="grid gap-4 sm:grid-cols-2">
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">频道用户名（不含 @）</span>
            <input
              v-model="siteForm.bot"
              :disabled="Boolean(editingName)"
              :class="inputClass"
              placeholder="例如 libhsulife"
            />
            <span class="mt-1 block text-[11px] text-slate-400">保存后站点标识为 templ_a&lt;频道用户名&gt;</span>
          </label>
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">监听频道 / 群（chat_name）</span>
            <input v-model="siteForm.chat_name" :class="inputClass" placeholder="留空则默认 @频道用户名" />
          </label>
          <label class="block sm:col-span-2">
            <span class="mb-1 block text-xs font-medium text-slate-600">触发关键词（逗号或换行分隔，支持 regex）</span>
            <input
              v-model="siteForm.chat_keywords"
              :class="inputClass"
              placeholder="例如：开注, 开放注册, 名额"
            />
          </label>
          <div class="flex items-center justify-between rounded-[14px] bg-slate-50 px-4 py-3 sm:col-span-2">
            <div>
              <p class="text-sm text-slate-800">启用 LLM 解析公告并自动抢注</p>
              <p class="mt-0.5 text-xs text-slate-400">解析公告中的 bot、开注时间与是否已开放，自动立即/定时抢注</p>
            </div>
            <Switch v-model="siteForm.llm_register" size="sm" aria-label="启用 LLM 抢注" />
          </div>
          <div class="rounded-[10px] bg-slate-50 p-4 sm:col-span-2">
            <p class="text-sm font-medium text-slate-800">执行抢注的账号（用哪个 Telegram 号去注册）</p>
            <p class="mt-0.5 text-xs text-slate-500">
              不勾选任何账号时，默认由监听到公告的账号自己抢注；勾选后只用选中的账号抢注（账号之间会自动去重，不会重复抢同一个 Bot）。
            </p>
            <div v-if="!(data?.monitor.accounts || []).length" class="mt-3 text-xs text-slate-400">
              还没有可用的 Telegram 账号，请先到「Telegram 账号」页添加。
            </div>
            <div v-else class="mt-3 grid gap-2 sm:grid-cols-2">
              <label
                v-for="acc in (data?.monitor.accounts || [])"
                :key="acc.phone"
                class="flex items-center justify-between rounded-[8px] border border-slate-200 bg-white px-3 py-2 text-sm"
                :class="acc.enabled ? 'cursor-pointer' : 'opacity-50'"
              >
                <span class="flex items-center gap-2">
                  <input
                    v-model="siteForm.register_accounts"
                    type="checkbox"
                    :value="phoneDigits(acc.phone)"
                    :disabled="!acc.enabled"
                    class="h-4 w-4 accent-primary-600"
                  />
                  <span class="font-mono text-xs text-slate-800">{{ acc.phone_masked }}</span>
                </span>
                <span class="text-[11px]" :class="acc.enabled ? 'text-emerald-600' : 'text-slate-400'">
                  {{ acc.enabled ? (acc.monitor ? '已启用·监听中' : '已启用') : '未启用' }}
                </span>
              </label>
            </div>
          </div>
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">抢注用户名（留空自动生成唯一名）</span>
            <input v-model="siteForm.register_username" :class="inputClass" placeholder="yourname" />
          </label>
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">抢注密码（留空随机生成）</span>
            <input v-model="siteForm.register_password" :class="inputClass" placeholder="留空随机" />
          </label>
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">定时抢注提前秒数</span>
            <input v-model.number="siteForm.register_lead_seconds" type="number" min="0" :class="inputClass" />
          </label>
          <label class="block">
            <span class="mb-1 block text-xs font-medium text-slate-600">单次抢注持续秒数</span>
            <input v-model.number="siteForm.register_duration" type="number" min="1" :class="inputClass" />
          </label>
          <label class="block sm:col-span-2">
            <span class="mb-1 block text-xs font-medium text-slate-600">静态抢注机器人（可选，不含 @）</span>
            <input v-model="siteForm.try_register_bot" :class="inputClass" placeholder="留空仅使用 LLM 动态抢注" />
          </label>
        </div>
        <div class="mt-5 flex justify-end gap-2">
          <UiButton size="sm" variant="secondary" :disabled="savingSite" @click="formOpen = false">取消</UiButton>
          <UiButton size="sm" :loading="savingSite" @click="saveSite">
            <CheckCircleIcon class="h-4 w-4" aria-hidden="true" />
            保存
          </UiButton>
        </div>
      </div>
    </div>

    <p class="px-1 text-xs text-slate-400">
      抢注任务由 LLM 解析资讯频道公告后触发，或在监控消息命中静态配置时单次尝试；结果写入缓存供本页展示。
    </p>
  </div>
</template>
