<script setup lang="ts">
import type { AnalysisResults, ResultImage } from '@/types/runtime'

import { invoke } from '@tauri-apps/api/core'
import { ArrowLeft, FolderOpen, ImageOff, LoaderCircle, X } from '@lucide/vue'
import { onMounted, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import AnalysisFilter from '@/components/results/analysis-filter.vue'
import FocusKeywords from '@/components/results/focus-keywords.vue'
import WordcloudGallery from '@/components/results/wordcloud-gallery.vue'
import { useCrawlerRuntime } from '@/composables/use-crawler-runtime'

const router = useRouter()
const loading = shallowRef(true)
const results = shallowRef<AnalysisResults>()
const selectedImage = shallowRef<ResultImage>()
const { analyzeExistingData, initialize, isRunning } = useCrawlerRuntime()

async function loadResults() {
  loading.value = true
  try {
    results.value = await invoke<AnalysisResults>('get_analysis_results')
  }
  catch (error) {
    toast.error('加载分析结果失败', { description: String(error) })
  }
  finally {
    loading.value = false
  }
}

async function openDataFolder() {
  try {
    await invoke('open_data_folder')
  }
  catch (error) {
    toast.error('打开结果目录失败', { description: String(error) })
  }
}

async function reanalyze(options: { excludedWords: string[] }) {
  await analyzeExistingData(options)
  await loadResults()
}

onMounted(async () => {
  await Promise.all([loadResults(), initialize()])
})
</script>

<template>
  <div :class="['flex h-full min-h-0 flex-col bg-slate-100 text-slate-900']">
    <header :class="['flex h-16 shrink-0 items-center justify-between gap-4 border-b border-slate-200 bg-white px-6']">
      <div :class="['flex items-center gap-3']">
        <button
          type="button"
          title="返回采集页"
          :class="['flex h-9 w-9 items-center justify-center rounded-md text-slate-600 hover:bg-slate-100']"
          @click="router.push('/')"
        >
          <ArrowLeft :size="19" aria-hidden="true" />
        </button>
        <div>
          <h1 :class="['text-base font-semibold']">
            分析结果
          </h1>
          <p :class="['mt-0.5 text-xs text-slate-500']">
            {{ results?.summary.generatedAt ? new Date(results.summary.generatedAt).toLocaleString('zh-CN') : '暂无生成记录' }}
          </p>
        </div>
      </div>
      <button
        type="button"
        :class="[
          'inline-flex h-9 items-center gap-2 rounded-md border border-slate-300 bg-white px-3',
          'text-sm font-medium text-slate-700 hover:bg-slate-50',
        ]"
        @click="openDataFolder"
      >
        <FolderOpen :size="17" aria-hidden="true" />
        打开结果目录
      </button>
    </header>

    <main :class="['min-h-0 flex-1 overflow-y-auto']">
      <div :class="['mx-auto max-w-7xl p-6']">
      <div v-if="loading" :class="['flex min-h-[420px] items-center justify-center text-slate-500']">
        <LoaderCircle :size="26" class="animate-spin" aria-label="正在加载" />
      </div>

      <div
        v-else-if="!results?.available"
        :class="['flex min-h-[420px] flex-col items-center justify-center border border-slate-200 bg-white text-center']"
      >
        <ImageOff :size="36" class="text-slate-400" aria-hidden="true" />
        <h2 :class="['mt-4 text-base font-semibold']">
          暂无分析结果
        </h2>
        <button
          type="button"
          :class="['mt-5 rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800']"
          @click="router.push('/')"
        >
          返回采集页
        </button>
      </div>

      <template v-else>
          <section :class="['grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5']">
          <div :class="['border-l-4 border-slate-600 bg-white p-4']">
            <p :class="['text-xs text-slate-500']">总评论</p>
            <p :class="['mt-1 text-2xl font-semibold']">{{ results.summary.totalComments }}</p>
          </div>
          <div :class="['border-l-4 border-emerald-600 bg-white p-4']">
            <p :class="['text-xs text-slate-500']">好评</p>
            <p :class="['mt-1 text-2xl font-semibold text-emerald-700']">{{ results.summary.positiveComments }}</p>
          </div>
          <div :class="['border-l-4 border-amber-500 bg-white p-4']">
            <p :class="['text-xs text-slate-500']">中评</p>
            <p :class="['mt-1 text-2xl font-semibold text-amber-700']">{{ results.summary.neutralComments }}</p>
          </div>
          <div :class="['border-l-4 border-red-600 bg-white p-4']">
            <p :class="['text-xs text-slate-500']">差评</p>
            <p :class="['mt-1 text-2xl font-semibold text-red-700']">{{ results.summary.negativeComments }}</p>
          </div>
          <div :class="['border-l-4 border-slate-400 bg-white p-4']">
            <p :class="['text-xs text-slate-500']">未分类</p>
            <p :class="['mt-1 text-2xl font-semibold text-slate-600']">{{ results.summary.unknownComments }}</p>
          </div>
        </section>

        <section :class="['mt-6']">
          <AnalysisFilter
            :busy="isRunning"
            :initial-excluded-words="results.summary.excludedWords"
            @reanalyze="reanalyze"
          />
        </section>

        <section :class="['mt-6']">
          <FocusKeywords :groups="results.summary.focusKeywords" />
        </section>

        <section :class="['mt-6']">
          <div :class="['mb-3 flex items-center justify-between gap-4']">
            <h2 :class="['text-sm font-semibold']">
              词云图
            </h2>
            <span :class="['text-xs text-slate-500']">{{ results.images.length }} 张</span>
          </div>
          <WordcloudGallery :images="results.images" @select="selectedImage = $event" />
        </section>
      </template>
      </div>
    </main>

    <div
      v-if="selectedImage"
      :class="['fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/80 p-4 sm:p-8']"
      @click.self="selectedImage = undefined"
    >
      <div :class="['relative max-h-full max-w-6xl bg-white p-3']">
        <button
          type="button"
          title="关闭预览"
          :class="['absolute right-3 top-3 z-10 flex h-9 w-9 items-center justify-center rounded-md bg-black/70 text-white hover:bg-black']"
          @click="selectedImage = undefined"
        >
          <X :size="19" aria-hidden="true" />
        </button>
        <img
          :src="selectedImage.dataUrl"
          :alt="selectedImage.name"
          :class="['max-h-[82vh] max-w-[90vw] object-contain']"
        >
      </div>
    </div>
  </div>
</template>
