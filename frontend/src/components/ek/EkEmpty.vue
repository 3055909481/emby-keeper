<script setup lang="ts">
withDefaults(defineProps<{ text?: string }>(), { text: '暂无数据' })
</script>

<template>
  <div class="rounded-[16px] bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">
    <slot>{{ text }}</slot>
  </div>
</template>
