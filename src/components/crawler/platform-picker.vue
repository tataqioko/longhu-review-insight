<script setup lang="ts">
import type { PlatformDefinition } from '@/types/runtime'

import { Check } from '@lucide/vue'

const props = defineProps<{
  platforms: readonly PlatformDefinition[]
  selectedIds: readonly string[]
  disabled: boolean
}>()

const emit = defineEmits<{
  change: [ids: string[]]
}>()

function toggle(id: string) {
  if (props.disabled)
    return
  const selected = props.selectedIds.includes(id)
    ? props.selectedIds.filter(selectedId => selectedId !== id)
    : [...props.selectedIds, id]
  emit('change', selected)
}

function selectAll() {
  emit('change', props.platforms.map(platform => platform.id))
}

function clear() {
  emit('change', [])
}
</script>

<template>
  <section :class="['border-b border-slate-200 pb-5']">
    <div :class="['mb-3 flex items-center justify-between gap-3']">
      <div>
        <h2 :class="['text-sm font-semibold text-slate-900']">
          采集平台
        </h2>
        <p :class="['mt-1 text-xs text-slate-500']">
          已选择 {{ selectedIds.length }} 个
        </p>
      </div>
      <div :class="['flex items-center gap-1']">
        <button
          type="button"
          :disabled="disabled"
          :class="['px-2 py-1 text-xs text-slate-600 hover:text-slate-950', 'disabled:cursor-not-allowed disabled:opacity-40']"
          @click="selectAll"
        >
          全选
        </button>
        <button
          type="button"
          :disabled="disabled"
          :class="['px-2 py-1 text-xs text-slate-600 hover:text-slate-950', 'disabled:cursor-not-allowed disabled:opacity-40']"
          @click="clear"
        >
          清空
        </button>
      </div>
    </div>

    <div :class="['grid grid-cols-2 gap-2']">
      <button
        v-for="platform in platforms"
        :key="platform.id"
        type="button"
        :disabled="disabled"
        :class="[
          'h-10 border px-3 text-left text-sm transition-colors',
          'flex items-center justify-between gap-2 rounded-md',
          selectedIds.includes(platform.id)
            ? 'border-slate-900 bg-slate-900 text-white'
            : 'border-slate-200 bg-white hover:border-slate-400',
          'disabled:cursor-not-allowed disabled:opacity-50',
        ]"
        @click="toggle(platform.id)"
      >
        <span :class="selectedIds.includes(platform.id) ? 'text-white' : platform.accentClass">
          {{ platform.name }}
        </span>
        <Check v-if="selectedIds.includes(platform.id)" :size="15" aria-hidden="true" />
      </button>
    </div>
  </section>
</template>
