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
  blue: 'bg-[var(--blue-soft)] text-[var(--blue)]',
  green: 'bg-[var(--green-soft)] text-[var(--green)]',
  red: 'bg-[var(--red-soft)] text-[var(--red)]',
  amber: 'bg-[var(--amber-soft)] text-[var(--amber)]',
  purple: 'bg-[var(--accent-soft)] text-[var(--accent)]',
}
</script>

<template>
  <div class="rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-4 py-4">
    <div class="flex items-center justify-between gap-2">
      <span class="text-xs font-medium text-[var(--text-2)]">{{ label }}</span>
      <span v-if="icon" :class="['grid h-8 w-8 place-items-center rounded-[8px]', toneIconClass[tone]]">
        <component :is="icon" class="h-4 w-4" aria-hidden="true" />
      </span>
    </div>
    <p class="mt-2 text-[26px] font-semibold leading-8 tracking-tight text-[var(--text)]">{{ value }}</p>
    <p v-if="sub" class="mt-1 text-xs text-[var(--text-3)]">{{ sub }}</p>
    <slot />
  </div>
</template>
