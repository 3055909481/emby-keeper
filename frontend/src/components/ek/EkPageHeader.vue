<script setup lang="ts">
defineProps<{
  title: string
  subtitle?: string
  eyebrow?: string
}>()
</script>

<template>
  <section class="rounded-[10px] border border-[var(--border)] bg-[var(--panel)] px-5 py-5 sm:px-6">
    <div class="flex min-w-0 flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div class="max-w-2xl space-y-1">
        <h1 class="text-[21px] font-semibold tracking-tight text-[var(--text)]">{{ title }}</h1>
        <p v-if="subtitle || $slots.subtitle" class="text-[13.5px] leading-6 text-[var(--text-2)]">
          <slot name="subtitle">{{ subtitle }}</slot>
        </p>
        <slot />
      </div>
      <div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-2">
        <slot name="actions" />
      </div>
    </div>
  </section>
</template>
