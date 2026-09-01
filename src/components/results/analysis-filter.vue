<script setup lang="ts">
import { RefreshCw } from '@lucide/vue'
import { shallowRef, watch } from 'vue'

const props = defineProps<{
  busy: boolean
  initialExcludedWords: readonly string[]
}>()

const emit = defineEmits<{
  reanalyze: [options: { excludedWords: string[] }]
}>()

const excludedWordsText = shallowRef(props.initialExcludedWords.join('\n'))

watch(
  () => props.initialExcludedWords.join('\n'),
  value => excludedWordsText.value = value,
)
function parseExcludedWords(value: string) {
  return [...new Set(
    value
      .split(/[\n,，;；]+/)
      .map(word => word.trim())
      .filter(Boolean),
  )]
}

function submit() {
  emit('reanalyze', {
    excludedWords: parseExcludedWords(excludedWordsText.value),
  })
}
</script>

<template>
  <section :class="['border border-slate-200 bg-white p-5']">
    <div :class="['flex flex-wrap items-start justify-between gap-4']">
      <div>
        <h2 :class="['text-sm font-semibold text-slate-900']">
          词云筛选
        </h2>
        <p :class="['mt-1 text-xs leading-5 text-slate-500']">
          手动填写需要排除的词、短语或表情内容，重新分析已有评论；不会删除原始数据。
        </p>
      </div>
      <button
        type="button"
        :disabled="busy"
        :class="[
          'inline-flex h-9 items-center gap-2 rounded-md bg-emerald-700 px-3 text-sm font-medium text-white',
          'hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50',
        ]"
        @click="submit"
      >
        <RefreshCw :size="16" :class="busy ? 'animate-spin' : ''" aria-hidden="true" />
        {{ busy ? '正在重新分析' : '重新生成词云' }}
      </button>
    </div>

    <div :class="['mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end']">
      <label :class="['block']">
        <span :class="['mb-1.5 block text-xs font-medium text-slate-700']">排除词</span>
        <textarea
          v-model="excludedWordsText"
          :disabled="busy"
          rows="3"
          placeholder="输入要排除的词，用逗号、分号或换行分隔"
          :class="[
            'block w-full resize-y rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900',
            'placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-100',
            'disabled:cursor-not-allowed disabled:bg-slate-50',
          ]"
        />
      </label>
      <div :class="['min-h-10 text-xs leading-5 text-slate-500 lg:max-w-56']">
        每行一项即可，也可以直接粘贴平台显示的表情文本。
      </div>
    </div>
  </section>
</template>
