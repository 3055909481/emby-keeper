<script setup lang="ts">
import { computed } from 'vue'
import { MoonIcon, SunIcon } from '@heroicons/vue/24/outline'
import { useTheme } from '@/composables/useTheme'

const { theme, toggleTheme } = useTheme()
const icon = computed(() => (theme.value === 'dark' ? SunIcon : MoonIcon))
const label = computed(() => (theme.value === 'dark' ? '切换到浅色' : '切换到深色'))
</script>

<template>
  <button class="ek-theme-btn" :title="label" :aria-label="label" @click="toggleTheme">
    <component :is="icon" class="h-4.5 w-4.5 h-[18px] w-[18px]" aria-hidden="true" />
  </button>
</template>
