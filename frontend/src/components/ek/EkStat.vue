<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(
  defineProps<{
    label: string
    value: string | number
    sub?: string
    icon?: Component
    tone?: 'blue' | 'green' | 'red' | 'purple' | 'amber'
  }>(),
  { tone: 'purple' },
)

const toneIconClass: Record<string, string> = {
  blue: 'bg-sky-50 text-sky-600',
  green: 'bg-emerald-50 text-emerald-600',
  red: 'bg-rose-50 text-rose-600',
  amber: 'bg-amber-50 text-amber-600',
  purple: 'bg-primary-50 text-primary-600',
}
</script>

<template>
  <div class="relative overflow-hidden rounded-[18px] border border-slate-200/80 bg-white/90 px-4 py-4 shadow-[0_14px_34px_-24px_rgba(15,23,42,0.35)]">
    <div class="flex items-center justify-between gap-2">
      <span class="text-xs text-slate-500">{{ label }}</span>
      <span v-if="icon" :class="['grid h-9 w-9 place-items-center rounded-xl', toneIconClass[tone]]">
        <component :is="icon" class="h-5 w-5" aria-hidden="true" />
      </span>
    </div>
    <p class="mt-2 text-[26px] font-bold leading-8 tracking-tight text-slate-900">{{ value }}</p>
    <p v-if="sub" class="mt-1 text-xs text-slate-400">{{ sub }}</p>
    <slot />
  </div>
</template>
