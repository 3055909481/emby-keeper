<script setup lang="ts">
withDefaults(defineProps<{
  hover?: boolean
  padding?: 'sm' | 'md' | 'lg' | 'none'
  bodyVisible?: boolean
}>(), {
  bodyVisible: true,
})

defineOptions({
  inheritAttrs: false
})
</script>

<template>
  <div
    :class="[
      'min-w-0 rounded-[10px] border border-[var(--border)] bg-[var(--panel)]',
      hover && 'cursor-pointer hover:bg-[var(--panel-hover)]',
      $attrs.class
    ]"
  >
    <div v-if="$slots.header" class="border-b border-[var(--border)] bg-[var(--panel-subtle)] px-4 py-3.5 sm:px-5">
      <slot name="header" />
    </div>
    <div
      v-show="bodyVisible"
      :class="[
        padding === 'sm' && 'p-3.5',
        padding === 'lg' && 'p-5 sm:p-6',
        padding === 'none' && 'p-0',
        (!padding || padding === 'md') && 'p-4 sm:p-5',
      ]"
    >
      <slot />
    </div>
    <div v-if="$slots.footer" class="border-t border-[var(--border)] bg-[var(--panel-subtle)] px-4 py-3.5 sm:px-5">
      <slot name="footer" />
    </div>
  </div>
</template>
