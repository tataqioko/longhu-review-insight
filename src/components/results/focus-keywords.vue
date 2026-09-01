<script setup lang="ts">
import type { FocusKeyword } from '@/types/runtime'

defineProps<{
  groups: Readonly<Record<string, readonly FocusKeyword[]>>
}>()

const groupOrder = [
  { key: '好评', label: '好评重点', className: 'border-emerald-200 bg-emerald-50 text-emerald-800' },
  { key: '中评', label: '中评重点', className: 'border-amber-200 bg-amber-50 text-amber-800' },
  { key: '差评', label: '差评重点', className: 'border-red-200 bg-red-50 text-red-800' },
] as const
</script>

<template>
  <section>
    <div :class="['mb-3 flex items-center justify-between gap-4']">
      <div>
        <h2 :class="['text-sm font-semibold text-slate-900']">
          分类重点词
        </h2>
        <p :class="['mt-1 text-xs text-slate-500']">
          词云会优先放大这些类别相关的短语，数字仍是原始出现次数。
        </p>
      </div>
    </div>
    <div :class="['grid grid-cols-1 gap-3 lg:grid-cols-3']">
      <div
        v-for="group in groupOrder"
        :key="group.key"
        :class="['min-h-24 border p-4', group.className]"
      >
        <h3 :class="['text-xs font-semibold']">
          {{ group.label }}
        </h3>
        <div v-if="groups[group.key]?.length" :class="['mt-3 flex flex-wrap gap-2']">
          <span
            v-for="keyword in groups[group.key]"
            :key="keyword.word"
            :class="['inline-flex items-center gap-1 rounded border border-current/20 bg-white/70 px-2 py-1 text-xs']"
          >
            <span v-if="keyword.aspect" :class="['opacity-60']">{{ keyword.aspect }}:</span>
            {{ keyword.word }}
            <span :class="['opacity-60']">{{ keyword.count }}</span>
          </span>
        </div>
        <p v-else :class="['mt-3 text-xs opacity-60']">
          暂无明显重点词
        </p>
      </div>
    </div>
  </section>
</template>
