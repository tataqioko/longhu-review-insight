<script setup lang="ts">
import type { RuntimeLogEntry } from '@/types/runtime'

import { nextTick, useTemplateRef, watch } from 'vue'

const props = defineProps<{
  entries: readonly RuntimeLogEntry[]
}>()

const logViewport = useTemplateRef<HTMLDivElement>('logViewport')

watch(
  () => props.entries.length,
  async () => {
    await nextTick()
    if (logViewport.value)
      logViewport.value.scrollTop = logViewport.value.scrollHeight
  },
)
</script>

<template>
  <div
    ref="logViewport"
    :class="['h-[360px] overflow-y-auto bg-zinc-950 p-4 font-mono text-xs leading-6 text-zinc-300']"
  >
    <p v-if="entries.length === 0" :class="['text-zinc-500']">
      等待任务开始
    </p>
    <p
      v-for="entry in entries"
      :key="entry.id"
      :class="[
        'break-words',
        entry.level === 'error' && 'text-red-300',
        entry.level === 'warning' && 'text-amber-300',
        entry.level === 'success' && 'text-emerald-300',
      ]"
    >
      <span :class="['mr-3 text-zinc-600']">{{ entry.timestamp }}</span>{{ entry.message }}
    </p>
  </div>
</template>
