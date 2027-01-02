<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{
  label: string
  value: string | number
  icon?: Component
  trend?: 'up' | 'down'
  trendValue?: string
}>()
</script>

<template>
  <div class="flex items-center gap-4 rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-4 py-4 sm:px-5">
    <div v-if="icon" class="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-[8px] bg-[var(--accent-soft)] text-[var(--accent)]">
      <component :is="icon" class="h-5 w-5" aria-hidden="true" />
    </div>
    <div class="min-w-0">
      <p class="text-xs font-medium text-[var(--text-2)]">{{ label }}</p>
      <div class="mt-1 flex items-baseline gap-2">
        <p class="text-2xl font-semibold tracking-tight text-[var(--text)]">{{ value }}</p>
        <p v-if="trendValue" :class="[trend === 'up' ? 'text-emerald-600' : 'text-rose-600', 'text-xs font-medium']">
          {{ trend === 'up' ? '↑' : '↓' }} {{ trendValue }}
        </p>
      </div>
    </div>
  </div>
</template>
