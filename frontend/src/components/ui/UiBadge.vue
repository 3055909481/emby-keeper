<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  variant?: 'default' | 'success' | 'warning' | 'error' | 'info'
  size?: 'sm' | 'md' | 'lg'
}>()

const variantClass = computed(() => {
  switch (props.variant) {
    case 'success': return 'bg-[var(--green-soft)] text-[var(--green)]'
    case 'warning': return 'bg-[var(--amber-soft)] text-[var(--amber)]'
    case 'error': return 'bg-[var(--red-soft)] text-[var(--red)]'
    case 'info': return 'bg-[var(--blue-soft)] text-[var(--blue)]'
    default: return 'bg-[var(--panel-hover)] text-[var(--text-2)] border border-[var(--border)]'
  }
})

const sizeClass = computed(() => {
  switch (props.size) {
    case 'sm': return 'px-2 py-0.5 text-[11px]'
    case 'lg': return 'px-2.5 py-1 text-xs'
    default: return 'px-2 py-0.5 text-xs'
  }
})
</script>

<template>
  <span :class="['inline-flex w-fit items-center self-start rounded-[5px] font-medium leading-5', variantClass, sizeClass]">
    <slot />
  </span>
</template>
