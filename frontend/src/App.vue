<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { Dialog, DialogPanel, TransitionChild, TransitionRoot } from '@headlessui/vue'
import {
  Bars3Icon,
  XMarkIcon,
  HomeIcon,
  ChatBubbleLeftRightIcon,
  TvIcon,
  MusicalNoteIcon,
  ChartBarIcon,
  PuzzlePieceIcon,
  ClipboardDocumentListIcon,
  ClockIcon,
  Cog6ToothIcon,
  SparklesIcon,
  ArrowRightOnRectangleIcon,
} from '@heroicons/vue/24/outline'
import EkThemeToggle from '@/components/ek/EkThemeToggle.vue'
import { useTheme } from '@/composables/useTheme'

const authStore = useAuthStore()
const route = useRoute()
const { theme } = useTheme()

const sidebarOpen = ref(false)

const navGroups = [
  {
    label: '总览',
    items: [
      { name: '概览', href: '/status', icon: HomeIcon },
      { name: 'Telegram 账号', href: '/telegram', icon: ChatBubbleLeftRightIcon },
      { name: 'Emby 账号', href: '/emby', icon: TvIcon },
      { name: 'Subsonic 账号', href: '/subsonic', icon: MusicalNoteIcon },
    ],
  },
  {
    label: '任务与结果',
    items: [
      { name: '任务记录', href: '/runinfo', icon: ChartBarIcon },
      { name: '签到看板', href: '/checkin', icon: ClipboardDocumentListIcon },
      { name: '抢注与监控', href: '/register', icon: ClockIcon },
    ],
  },
  {
    label: '配置',
    items: [
      { name: '自定义站点', href: '/sites', icon: PuzzlePieceIcon },
      { name: 'AI 与验证码', href: '/capability', icon: SparklesIcon },
      { name: '系统设置', href: '/settings', icon: Cog6ToothIcon },
    ],
  },
]

const isActive = (href: string) => route.path.startsWith(href)

const isLoginPage = computed(() => route.path === '/login')

const logout = async () => {
  await authStore.logout()
  window.location.href = '/login'
}
</script>

<template>
  <div v-if="isLoginPage" class="h-full">
    <router-view />
  </div>

  <div v-else class="h-full">
    <TransitionRoot as="template" :show="sidebarOpen">
      <Dialog as="div" class="relative z-50 xl:hidden" @close="sidebarOpen = false">
        <TransitionChild as="template" enter="transition-opacity ease-linear duration-300" enter-from="opacity-0" enter-to="opacity-100" leave="transition-opacity ease-linear duration-300" leave-from="opacity-100" leave-to="opacity-0">
          <div class="fixed inset-0 bg-gray-900/80" />
        </TransitionChild>

        <div class="fixed inset-0 flex">
          <TransitionChild as="template" enter="transition ease-in-out duration-300 transform" enter-from="-translate-x-full" enter-to="translate-x-0" leave="transition ease-in-out duration-300 transform" leave-from="translate-x-0" leave-to="-translate-x-full">
            <DialogPanel class="relative mr-16 flex w-full max-w-xs flex-1">
              <TransitionChild as="template" enter="ease-in-out duration-300" enter-from="opacity-0" enter-to="opacity-100" leave="transition ease-in-out duration-300" leave-from="opacity-100" leave-to="opacity-0">
                <div class="absolute left-full top-0 flex w-16 justify-center pt-5">
                  <button type="button" class="-m-2.5 p-2.5" @click="sidebarOpen = false">
                    <span class="sr-only">Close sidebar</span>
                    <XMarkIcon class="h-6 w-6 text-white" aria-hidden="true" />
                  </button>
                </div>
              </TransitionChild>

              <!-- Mobile Sidebar -->
              <div class="ek-glass flex grow flex-col gap-y-4 overflow-y-auto border-r border-slate-200/80 bg-white px-4 pb-4">
                <div class="flex items-center gap-3 px-2 pb-2 pt-5">
                  <div class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary-500 to-primary-700 text-sm font-bold text-white shadow-[0_6px_14px_-6px_rgba(79,70,229,0.8)]">EK</div>
                  <div><b class="text-sm leading-4">Embykeeper</b><span class="block text-[11px] text-slate-400">管理面板</span></div>
                </div>
                <nav class="mt-2 flex flex-1 flex-col">
                  <template v-for="group in navGroups" :key="group.label">
                    <p class="ek-nav-group">{{ group.label }}</p>
                    <ul role="list" class="mb-1 space-y-1">
                      <li v-for="item in group.items" :key="item.name">
                        <router-link :to="item.href" :class="['ek-nav', isActive(item.href) && 'active']" @click="sidebarOpen = false">
                          <component :is="item.icon" class="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
                          {{ item.name }}
                        </router-link>
                      </li>
                    </ul>
                  </template>
                  <div class="mt-auto flex items-center justify-between border-t border-slate-200/80 pt-3">
                    <EkThemeToggle />
                    <button @click="logout" class="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-red-600 hover:bg-rose-50">
                      <ArrowRightOnRectangleIcon class="h-5 w-5" aria-hidden="true" />
                      退出登录
                    </button>
                  </div>
                </nav>
              </div>
            </DialogPanel>
          </TransitionChild>
        </div>
      </Dialog>
    </TransitionRoot>

    <!-- Static sidebar for desktop -->
    <div class="ek-glass fixed inset-y-0 left-0 z-50 hidden w-60 flex-col border-r border-slate-200/80 bg-white/85 xl:flex">
      <div class="flex flex-col px-3 pb-4">
        <div class="flex items-center gap-3 px-2 pb-3 pt-6">
          <div class="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary-500 to-primary-700 text-sm font-bold text-white shadow-[0_6px_14px_-6px_rgba(79,70,229,0.8)]">EK</div>
          <div><b class="text-[15px] leading-4 tracking-tight text-slate-900">Embykeeper</b><span class="block text-[11px] text-slate-400">管理面板</span></div>
        </div>
        <nav class="flex flex-1 flex-col overflow-y-auto">
          <template v-for="group in navGroups" :key="group.label">
            <p class="ek-nav-group">{{ group.label }}</p>
            <ul role="list" class="mb-1 space-y-1">
              <li v-for="item in group.items" :key="item.name">
                <router-link :to="item.href" :class="['ek-nav', isActive(item.href) && 'active']">
                  <component :is="item.icon" class="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
                  {{ item.name }}
                </router-link>
              </li>
            </ul>
          </template>
          <div class="mt-auto flex items-center justify-between border-t border-slate-200/80 px-1 pb-1 pt-3">
            <EkThemeToggle />
            <span class="text-[11px] text-slate-400">{{ theme === 'dark' ? '深色模式' : '浅色模式' }}</span>
            <button @click="logout" class="flex items-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-medium text-red-600 hover:bg-rose-50">
              <ArrowRightOnRectangleIcon class="h-[18px] w-[18px]" aria-hidden="true" />
              退出
            </button>
          </div>
        </nav>
      </div>
    </div>

    <!-- Main content area -->
    <div class="flex h-dvh min-w-0 flex-col xl:pl-60">
      <!-- Mobile header -->
      <div class="ek-glass sticky top-0 z-40 flex h-14 shrink-0 items-center gap-x-4 border-b border-slate-200/80 bg-white/85 px-4 sm:h-16 sm:px-6 xl:hidden">
        <button type="button" class="-m-2.5 p-2.5 text-slate-600" @click="sidebarOpen = true">
          <span class="sr-only">打开导航菜单</span>
          <Bars3Icon class="h-6 w-6" aria-hidden="true" />
        </button>
        <div class="flex-1 text-sm font-semibold leading-6 text-slate-900">Embykeeper</div>
        <EkThemeToggle />
      </div>

      <main class="min-h-0 min-w-0 flex-1 overflow-y-auto">
        <div class="mx-auto w-full min-w-0 max-w-7xl p-4 sm:p-6 xl:p-8">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>
