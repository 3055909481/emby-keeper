import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from './stores/auth'

// 各页面按需加载的 chunk 加载器 (同时供空闲预取复用)
const viewLoaders = {
  Login: () => import('./views/Login.vue'),
  Status: () => import('./views/Status.vue'),
  Telegram: () => import('./views/Telegram.vue'),
  Emby: () => import('./views/Emby.vue'),
  Subsonic: () => import('./views/Subsonic.vue'),
  Runinfo: () => import('./views/Runinfo.vue'),
  Sites: () => import('./views/Sites.vue'),
  CheckinBoard: () => import('./views/CheckinBoard.vue'),
  RegisterCenter: () => import('./views/RegisterCenter.vue'),
  Settings: () => import('./views/Settings.vue'),
  Capability: () => import('./views/Capability.vue'),
} as const

// 空闲时预取其余页面分块, 切页时几乎即时打开 (失败静默忽略)
export function preloadViews() {
  const run = () => {
    void Promise.allSettled(Object.values(viewLoaders).map((load) => load()))
  }
  const ric = (
    window as unknown as { requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => void }
  ).requestIdleCallback
  if (typeof ric === 'function') ric(run, { timeout: 4000 })
  else window.setTimeout(run, 1500)
}

// 路由按页懒加载: 首屏只下载当前页面组件, 其它页面访问时再加载对应分块
const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }

    if (to.hash) {
      return {
        el: to.hash,
        top: 24,
        behavior: 'smooth',
      }
    }

    return { top: 0 }
  },
  routes: [
    { path: '/login', component: viewLoaders.Login },
    { path: '/', redirect: '/status' },
    { path: '/status', component: viewLoaders.Status, meta: { requiresAuth: true } },
    { path: '/telegram', component: viewLoaders.Telegram, meta: { requiresAuth: true } },
    { path: '/emby', component: viewLoaders.Emby, meta: { requiresAuth: true } },
    { path: '/subsonic', component: viewLoaders.Subsonic, meta: { requiresAuth: true } },
    { path: '/runinfo', component: viewLoaders.Runinfo, meta: { requiresAuth: true } },
    { path: '/sites', component: viewLoaders.Sites, meta: { requiresAuth: true } },
    { path: '/checkin', component: viewLoaders.CheckinBoard, meta: { requiresAuth: true } },
    { path: '/register', component: viewLoaders.RegisterCenter, meta: { requiresAuth: true } },
    { path: '/settings', component: viewLoaders.Settings, meta: { requiresAuth: true } },
    { path: '/capability', component: viewLoaders.Capability, meta: { requiresAuth: true } },
  ]
})

// Cache auth result within a short window to avoid redundant /api/auth/me calls
let authCache: { valid: boolean; ts: number } | null = null
// 面板会话为 30 天有效; 切页时无需每次都先请求 /api/auth/me, 失效由业务接口 401 兜底
const AUTH_CACHE_TTL = 300_000

router.beforeEach(async (to, _from, next) => {
  const auth = useAuthStore()

  if (to.path === '/login') {
    authCache = null
    const isValid = await auth.checkAuth()
    if (isValid) next('/status')
    else next()
    return
  }

  if (!to.meta.requiresAuth) {
    next()
    return
  }

  const now = Date.now()
  if (!authCache || now - authCache.ts > AUTH_CACHE_TTL) {
    const isValid = await auth.checkAuth()
    authCache = { valid: isValid, ts: now }
    if (isValid) next()
    else next('/login')
  } else {
    if (authCache.valid) next()
    else next('/login')
  }
})

export default router
