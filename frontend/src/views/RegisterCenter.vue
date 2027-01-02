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
import UiBadge from '@/components/ui/UiBadge.vue'
import UiButton from '@/components/ui/UiButton.vue'
import UiCard from '@/components/ui/UiCard.vue'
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
  'block w-full rounded-[16px] border-0 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 ring-1 ring-inset ring-slate-200 focus:ring-2 focus:ring-primary-600 disabled:bg-slate-100 disabled:text-slate-400'

const asMessage = (e: unknown) => (e instanceof Error ? e.message : String(e))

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

const summary = computed(() => {
  const active = data.value?.active || []
  const history = data.value?.history || []
  const accounts = data.value?.monitor.accounts || []
  return {
    active: active.length,
    monitorAccounts: accounts.filter((a) => a.enabled && a.monitor).length,
    success: history.filter((t) => t.status === 'success').length,
    failed: history.filter((t) => t.status === 'failed' || t.status === 'timeout').length,
  }
})

const monitorSites = computed<MonitorSiteItem[]>(() => data.value?.monitor.sites || [])
const customSites = computed(() => monitorSites.value.filter((s) => !s.builtin && s.kind.startsWith('templ_')))
const builtinSites = computed(() => monitorSites.value.filter((s) => s.builtin))
const recentRuns = computed(() => data.value?.monitor.recent_runs || [])

const optionSummary = (site: MonitorSiteItem): string => {
  const opts = site.options || {}
  const parts: string[] = []
  if (opts.chat_name) parts.push(`频道 ${String(opts.chat_name)}`)
  if (opts.llm_register) parts.push('LLM 抢注')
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
onMounted(() => {
  fetchTasks()
  timer = window.setInterval(() => {
    if (autoRefresh.value) fetchTasks(true)
  }, 10000)
})

onUnmounted(() => {
  if (timer) window.clearInterval(timer)
})
</script>

<template>
  <div class="space-y-6">
    <UiCard>
      <div class="flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <ClockIcon class="h-7 w-7 text-primary-600" aria-hidden="true" />
          <div>
            <h1 class="text-2xl font-semibold tracking-tight text-slate-950">抢注与监控</h1>
            <p class="mt-0.5 text-sm text-slate-500">
              配置资讯频道监控与自动抢注，查看抢注任务执行情况与结果
            </p>
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <label class="flex cursor-pointer items-center gap-2 text-xs text-slate-500">
            <Switch v-model="autoRefresh" size="sm" aria-label="自动刷新" />
            每 10 秒自动刷新
          </label>
          <span v-if="updatedAt" class="text-xs text-slate-400">更新于 {{ updatedAt }}</span>
          <UiButton size="sm" variant="secondary" :loading="loading" @click="fetchTasks()">
            <ArrowPathIcon class="h-4 w-4" aria-hidden="true" />
            刷新
          </UiButton>
        </div>
      </div>

      <div class="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div class="rounded-[16px] border border-slate-200 bg-slate-50 px-4 py-3">
          <p class="text-xs text-slate-500">当前抢注任务</p>
          <p class="mt-1 text-2xl font-semibold text-slate-900">{{ summary.active }}</p>
        </div>
        <div class="rounded-[16px] border border-sky-200 bg-sky-50 px-4 py-3">
          <p class="text-xs text-sky-600">启用监控的账号</p>
          <p class="mt-1 text-2xl font-semibold text-sky-700">{{ summary.monitorAccounts }}</p>
        </div>
        <div class="rounded-[16px] border border-emerald-200 bg-emerald-50 px-4 py-3">
          <p class="text-xs text-emerald-600">抢注成功</p>
          <p class="mt-1 text-2xl font-semibold text-emerald-700">{{ summary.success }}</p>
        </div>
        <div class="rounded-[16px] border border-rose-200 bg-rose-50 px-4 py-3">
          <p class="text-xs text-rose-600">失败 / 超时</p>
          <p class="mt-1 text-2xl font-semibold text-rose-700">{{ summary.failed }}</p>
        </div>
      </div>
    </UiCard>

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
    <UiCard>
      <div class="mb-4 flex items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-semibold text-slate-900">当前抢注任务</h2>
          <p class="mt-0.5 text-xs text-slate-500">等待定时或正在轮询注册的任务</p>
        </div>
      </div>
      <div
        v-if="!(data?.active || []).length"
        class="rounded-[16px] bg-slate-50 px-4 py-8 text-center text-sm text-slate-500"
      >
        当前没有进行中的抢注任务。资讯频道公告解析到开注信息后，任务会自动出现在这里。
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full min-w-[720px] text-left text-sm">
          <thead>
            <tr class="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
              <th class="px-3 py-3 font-medium">状态</th>
              <th class="px-3 py-3 font-medium">目标 Bot</th>
              <th class="px-3 py-3 font-medium">用户名</th>
              <th class="px-3 py-3 font-medium">来源 / 原因</th>
              <th class="px-3 py-3 font-medium">计划开始</th>
              <th class="px-3 py-3 font-medium">实际开始</th>
              <th class="px-3 py-3 font-medium">持续</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="task in data?.active || []" :key="task.id" class="hover:bg-slate-50/70">
              <td class="px-3 py-3">
                <UiBadge :variant="taskStatusMeta(task.status).variant" size="sm">
                  {{ taskStatusMeta(task.status).label }}
                </UiBadge>
              </td>
              <td class="px-3 py-3 font-mono text-xs text-slate-800">@{{ task.bot }}</td>
              <td class="px-3 py-3 font-mono text-xs text-slate-600">{{ task.username || '—' }}</td>
              <td class="px-3 py-3">
                <p class="text-xs text-slate-600">{{ SOURCE_LABELS[task.source] || task.source || '—' }}</p>
                <p class="mt-0.5 text-xs text-slate-400">{{ task.reason || '—' }}</p>
              </td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(task.scheduled_at) }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(task.started_at) }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">
                {{ task.duration ? `${task.duration} 秒` : '—' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </UiCard>

    <!-- 执行结果 -->
    <UiCard>
      <div class="mb-4">
        <h2 class="text-base font-semibold text-slate-900">抢注结果</h2>
        <p class="mt-0.5 text-xs text-slate-500">最近 50 条已结束的抢注记录（保存在缓存，重启后仍可查看）</p>
      </div>
      <div
        v-if="!(data?.history || []).length"
        class="rounded-[16px] bg-slate-50 px-4 py-8 text-center text-sm text-slate-500"
      >
        还没有抢注结果记录。
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full min-w-[860px] text-left text-sm">
          <thead>
            <tr class="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
              <th class="px-3 py-3 font-medium">状态</th>
              <th class="px-3 py-3 font-medium">目标 Bot</th>
              <th class="px-3 py-3 font-medium">用户名</th>
              <th class="px-3 py-3 font-medium">账号</th>
              <th class="px-3 py-3 font-medium">来源 / 原因</th>
              <th class="px-3 py-3 font-medium">开始</th>
              <th class="px-3 py-3 font-medium">结束</th>
              <th class="px-3 py-3 font-medium">结果说明</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="task in data?.history || []" :key="task.id" class="hover:bg-slate-50/70">
              <td class="px-3 py-3">
                <UiBadge :variant="taskStatusMeta(task.status).variant" size="sm">
                  {{ taskStatusMeta(task.status).label }}
                </UiBadge>
              </td>
              <td class="px-3 py-3 font-mono text-xs text-slate-800">@{{ task.bot }}</td>
              <td class="px-3 py-3 font-mono text-xs text-slate-600">{{ task.username || '—' }}</td>
              <td class="px-3 py-3 font-mono text-xs text-slate-500">{{ task.account || '—' }}</td>
              <td class="px-3 py-3">
                <p class="text-xs text-slate-600">{{ SOURCE_LABELS[task.source] || task.source || '—' }}</p>
                <p class="mt-0.5 text-xs text-slate-400">{{ task.reason || '—' }}</p>
              </td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(task.started_at || task.created_at) }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(task.finished_at) }}</td>
              <td class="px-3 py-3 text-xs text-slate-600">{{ task.message || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </UiCard>

    <!-- 监控配置 -->
    <UiCard>
      <div class="mb-4">
        <h2 class="text-base font-semibold text-slate-900">监控配置</h2>
        <p class="mt-0.5 text-xs text-slate-500">
          总开关与账号开关实时生效；修改后请刷新账号列表或配置，监控器会自动按新配置收敛
        </p>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-3 rounded-[16px] border border-slate-200 bg-slate-50 px-4 py-3">
        <div>
          <p class="text-sm font-medium text-slate-900">启用群组监控模块</p>
          <p class="mt-0.5 text-xs text-slate-500">
            关闭后所有账号的监控任务停止，抢注也不会由公告触发
          </p>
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
        <div
          v-if="!(data?.monitor.accounts || []).length"
          class="rounded-[16px] bg-slate-50 px-4 py-6 text-center text-sm text-slate-500"
        >
          还没有 Telegram 账号，请先到「Telegram 账号」页添加。
        </div>
        <div v-else class="overflow-x-auto">
          <table class="w-full min-w-[520px] text-left text-sm">
            <thead>
              <tr class="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                <th class="px-3 py-2 font-medium">账号</th>
                <th class="px-3 py-2 font-medium">账号状态</th>
                <th class="px-3 py-2 font-medium">参与监控</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100">
              <tr v-for="account in data?.monitor.accounts || []" :key="account.phone">
                <td class="px-3 py-2.5 font-mono text-xs text-slate-700">{{ account.phone_masked }}</td>
                <td class="px-3 py-2.5">
                  <UiBadge :variant="account.enabled ? 'success' : 'default'" size="sm">
                    {{ account.enabled ? '已启用' : '已停用' }}
                  </UiBadge>
                </td>
                <td class="px-3 py-2.5">
                  <Switch
                    :model-value="account.monitor"
                    :disabled="savingAccount === account.phone || !account.enabled"
                    size="sm"
                    :aria-label="`${account.phone_masked} 监控开关`"
                    @change="toggleAccountMonitor(account, $event)"
                  />
                  <span v-if="!account.enabled" class="ml-2 text-xs text-slate-400">需先在 Telegram 账号页启用</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </UiCard>

    <!-- 监控与抢注站点 -->
    <UiCard>
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-base font-semibold text-slate-900">监控与抢注频道</h2>
          <p class="mt-0.5 text-xs text-slate-500">
            使用 templ_a 模板监听资讯频道或群组：收到关键词消息后由 LLM 解析公告并自动定时抢注
          </p>
        </div>
        <UiButton size="sm" @click="openCreate">
          <PlusIcon class="h-4 w-4" aria-hidden="true" />
          新增监控频道
        </UiButton>
      </div>

      <div v-if="formOpen" class="mb-4 rounded-[20px] border border-slate-200 bg-slate-50/70 p-4">
        <p class="mb-3 text-sm font-semibold text-slate-900">
          {{ editingName ? `编辑 ${editingName}` : '新增监控/抢注频道' }}
        </p>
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
            <span class="mt-1 block text-xs text-slate-400">保存后站点标识为 templ_a&lt;频道用户名&gt;</span>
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
          <div class="flex items-center justify-between rounded-[16px] bg-white px-4 py-3 ring-1 ring-inset ring-slate-200 sm:col-span-2">
            <div>
              <p class="text-sm text-slate-800">启用 LLM 解析公告并自动抢注</p>
              <p class="mt-0.5 text-xs text-slate-400">
                解析公告中的 bot、开注时间与是否已开放，自动立即/定时抢注
              </p>
            </div>
            <Switch v-model="siteForm.llm_register" size="sm" aria-label="启用 LLM 抢注" />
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
        <div class="mt-4 flex justify-end gap-2">
          <UiButton size="sm" variant="secondary" :disabled="savingSite" @click="formOpen = false">取消</UiButton>
          <UiButton size="sm" :loading="savingSite" @click="saveSite">
            <CheckCircleIcon class="h-4 w-4" aria-hidden="true" />
            保存
          </UiButton>
        </div>
      </div>

      <div
        v-if="!customSites.length && !builtinSites.length"
        class="rounded-[16px] bg-slate-50 px-4 py-8 text-center text-sm text-slate-500"
      >
        还没有配置监控站点。点击右上角「新增监控频道」添加资讯频道。
      </div>
      <div v-else class="space-y-2">
        <div
          v-for="site in monitorSites"
          :key="site.name"
          class="flex flex-wrap items-center justify-between gap-3 rounded-[16px] border border-slate-200/80 bg-white px-4 py-3"
        >
          <div class="min-w-0">
            <div class="flex flex-wrap items-center gap-2">
              <p class="font-mono text-sm text-slate-900">{{ site.name }}</p>
              <UiBadge v-if="site.builtin" variant="default" size="sm">内置</UiBadge>
              <UiBadge v-else variant="info" size="sm">{{ site.kind }}</UiBadge>
              <UiBadge :variant="site.in_site_list ? 'success' : 'warning'" size="sm">
                {{ site.in_site_list ? '已启用' : '未加入列表' }}
              </UiBadge>
            </div>
            <p class="mt-1 break-all text-xs text-slate-500">{{ optionSummary(site) }}</p>
          </div>
          <div v-if="!site.builtin && site.kind.startsWith('templ_')" class="flex items-center gap-2">
            <UiButton size="sm" variant="secondary" @click="openEdit(site)">
              <PencilSquareIcon class="h-4 w-4" aria-hidden="true" />
              编辑
            </UiButton>
            <UiButton
              size="sm"
              variant="ghost"
              :loading="deletingSite === site.name"
              @click="deleteSite(site)"
            >
              <TrashIcon class="h-4 w-4" aria-hidden="true" />
              删除
            </UiButton>
          </div>
        </div>
      </div>
    </UiCard>

    <!-- 最近监控运行 -->
    <UiCard>
      <div class="mb-4">
        <h2 class="text-base font-semibold text-slate-900">最近监控运行记录</h2>
        <p class="mt-0.5 text-xs text-slate-500">监控器最近的任务执行状态（来自任务运行记录）</p>
      </div>
      <div
        v-if="!recentRuns.length"
        class="rounded-[16px] bg-slate-50 px-4 py-8 text-center text-sm text-slate-500"
      >
        暂无监控运行记录。
      </div>
      <div v-else class="overflow-x-auto">
        <table class="w-full min-w-[640px] text-left text-sm">
          <thead>
            <tr class="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
              <th class="px-3 py-3 font-medium">任务</th>
              <th class="px-3 py-3 font-medium">状态</th>
              <th class="px-3 py-3 font-medium">说明</th>
              <th class="px-3 py-3 font-medium">开始</th>
              <th class="px-3 py-3 font-medium">结束</th>
              <th class="px-3 py-3 font-medium">耗时</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100">
            <tr v-for="run in recentRuns" :key="run.id" class="hover:bg-slate-50/70">
              <td class="px-3 py-3 text-xs text-slate-700">{{ run.description }}</td>
              <td class="px-3 py-3">
                <UiBadge :variant="runStatusMeta(run.status).variant" size="sm">
                  {{ runStatusMeta(run.status).label }}
                </UiBadge>
              </td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ run.status_info || '—' }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(run.start_time) }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatTime(run.end_time) }}</td>
              <td class="px-3 py-3 text-xs text-slate-500">{{ formatDuration(run.duration) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </UiCard>

    <p class="px-1 text-xs text-slate-400">
      抢注任务由 LLM 解析资讯频道公告后触发，或在监控消息命中静态配置时单次尝试；结果会写入缓存供本页展示。
    </p>
  </div>
</template>
