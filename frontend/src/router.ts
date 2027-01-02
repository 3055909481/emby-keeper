import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from './stores/auth'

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
    { path: '/login', component: () => import('./views/Login.vue') },
    { path: '/', redirect: '/status' },
    { path: '/status', component: () => import('./views/Status.vue'), meta: { requiresAuth: true } },
    { path: '/telegram', component: () => import('./views/Telegram.vue'), meta: { requiresAuth: true } },
    { path: '/emby', component: () => import('./views/Emby.vue'), meta: { requiresAuth: true } },
    { path: '/subsonic', component: () => import('./views/Subsonic.vue'), meta: { requiresAuth: true } },
    { path: '/runinfo', component: () => import('./views/Runinfo.vue'), meta: { requiresAuth: true } },
    { path: '/sites', component: () => import('./views/Sites.vue'), meta: { requiresAuth: true } },
    { path: '/checkin', component: () => import('./views/CheckinBoard.vue'), meta: { requiresAuth: true } },
    { path: '/register', component: () => import('./views/RegisterCenter.vue'), meta: { requiresAuth: true } },
    { path: '/settings', component: () => import('./views/Settings.vue'), meta: { requiresAuth: true } },
    { path: '/capability', component: () => import('./views/Capability.vue'), meta: { requiresAuth: true } },
  ]
})

// Cache auth result within a short window to avoid redundant /api/auth/me calls
let authCache: { valid: boolean; ts: number } | null = null
const AUTH_CACHE_TTL = 10_000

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
