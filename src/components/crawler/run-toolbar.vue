<script setup lang="ts">
import { BarChart3, FolderOpen, Play, Square } from '@lucide/vue'

defineProps<{
  canStart: boolean
  running: boolean
  stopping: boolean
}>()

defineEmits<{
  start: []
  stop: []
  analyze: []
  results: []
}>()
</script>

<template>
  <div :class="['flex flex-wrap items-center gap-2']">
    <button
      v-if="!running"
      type="button"
      :disabled="!canStart"
      :class="[
        'h-10 rounded-md bg-emerald-700 px-4 text-sm font-medium text-white',
        'inline-flex items-center gap-2 hover:bg-emerald-800',
        'disabled:cursor-not-allowed disabled:bg-slate-300',
      ]"
      @click="$emit('start')"
    >
      <Play :size="17" fill="currentColor" aria-hidden="true" />
      开始采集
    </button>
    <button
      v-else
      type="button"
      :disabled="stopping"
      :class="[
        'h-10 rounded-md bg-red-700 px-4 text-sm font-medium text-white',
        'inline-flex items-center gap-2 hover:bg-red-800 disabled:cursor-wait disabled:opacity-60',
      ]"
      @click="$emit('stop')"
    >
      <Square :size="16" fill="currentColor" aria-hidden="true" />
      {{ stopping ? '正在停止' : '停止任务' }}
    </button>

    <button
      type="button"
      :disabled="running"
      :class="[
        'h-10 rounded-md border border-slate-300 bg-white px-4 text-sm font-medium text-slate-800',
        'inline-flex items-center gap-2 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40',
      ]"
      @click="$emit('analyze')"
    >
      <BarChart3 :size="17" aria-hidden="true" />
      分析已有数据
    </button>

    <button
      type="button"
      :disabled="running"
      :class="[
        'h-10 rounded-md border border-slate-300 bg-white px-4 text-sm font-medium text-slate-800',
        'inline-flex items-center gap-2 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40',
      ]"
      @click="$emit('results')"
    >
      <FolderOpen :size="17" aria-hidden="true" />
      查看结果
    </button>
  </div>
</template>
