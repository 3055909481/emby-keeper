<script setup lang="ts">
withDefaults(defineProps<{ text?: string }>(), { text: '暂无数据' })
</script>

<template>
  <div class="rounded-[10px] bg-[var(--panel-subtle)] px-4 py-10 text-center text-sm text-[var(--text-2)]">
    <slot>{{ text }}</slot>
  </div>
</template>
