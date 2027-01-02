<script setup lang="ts">
defineProps<{
  title: string
  subtitle?: string
  eyebrow?: string
}>()
</script>

<template>
  <section
    class="overflow-hidden rounded-[24px] border border-slate-200/80 bg-gradient-to-br from-white via-slate-50 to-slate-100 shadow-[0_18px_44px_-30px_rgba(15,23,42,0.4)]"
  >
    <div class="flex min-w-0 flex-col gap-4 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-7 sm:py-6">
      <div class="max-w-2xl space-y-1.5">
        <p v-if="$slots.eyebrow || eyebrow" class="text-xs font-semibold uppercase tracking-[0.2em] text-primary-600">
          <slot name="eyebrow">{{ eyebrow }}</slot>
        </p>
        <h1 class="text-2xl font-semibold tracking-tight text-slate-950">{{ title }}</h1>
        <p v-if="subtitle || $slots.subtitle" class="text-sm leading-6 text-slate-600">
          <slot name="subtitle">{{ subtitle }}</slot>
        </p>
        <slot />
      </div>
      <div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-2.5">
        <slot name="actions" />
      </div>
    </div>
  </section>
</template>
