<script setup lang="ts">
import { onMounted } from 'vue'
import { Database, HardDrive, LoaderCircle, ShieldCheck, ShieldX } from '@lucide/vue'

import PlatformPicker from '@/components/crawler/platform-picker.vue'
import RunToolbar from '@/components/crawler/run-toolbar.vue'
import RuntimeLog from '@/components/crawler/runtime-log.vue'
import { useCrawlerRuntime } from '@/composables/use-crawler-runtime'
import { PLATFORMS } from '@/domain/platforms'

const {
  analyzeExistingData,
  canStart,
  currentPlatform,
  currentStep,
  initialize,
  isRunning,
  isStopping,
  logs,
  openResults,
  progress,
  runtimeStatus,
  selectedPlatformIds,
  setSelectedPlatforms,
  startCrawl,
  stop,
} = useCrawlerRuntime()

onMounted(initialize)
</script>

<template>
  <div :class="['min-h-screen bg-slate-100 text-slate-900']">
    <header :class="['h-16 border-b border-slate-200 bg-white px-6', 'flex items-center justify-between gap-4']">
      <div :class="['flex min-w-0 items-center gap-3']">
        <div :class="['flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-emerald-700 text-white']">
          <Database :size="19" aria-hidden="true" />
        </div>
        <div :class="['min-w-0']">
          <h1 :class="['truncate text-base font-semibold']">
            龙湖古寨评论采集
          </h1>
          <p :class="['truncate text-xs text-slate-500']">
            {{ currentPlatform || currentStep }}
          </p>
        </div>
      </div>

      <div
        :class="[
          'inline-flex h-8 items-center gap-2 rounded-md border px-3 text-xs font-medium',
          runtimeStatus?.ready
            ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
            : 'border-red-200 bg-red-50 text-red-800',
        ]"
      >
        <LoaderCircle v-if="!runtimeStatus" :size="15" class="animate-spin" aria-hidden="true" />
        <ShieldCheck v-else-if="runtimeStatus.ready" :size="15" aria-hidden="true" />
        <ShieldX v-else :size="15" aria-hidden="true" />
        {{ runtimeStatus?.message || '正在检查内置环境' }}
      </div>
    </header>

    <main :class="['mx-auto grid min-h-[calc(100vh-4rem)] max-w-[1440px] grid-cols-[300px_minmax(0,1fr)]']">
      <aside :class="['border-r border-slate-200 bg-white p-5']">
        <PlatformPicker
          :platforms="PLATFORMS"
          :selected-ids="selectedPlatformIds"
          :disabled="isRunning"
          @change="setSelectedPlatforms"
        />

        <section :class="['pt-5']">
          <div :class="['mb-3 flex items-center gap-2']">
            <HardDrive :size="16" class="text-slate-500" aria-hidden="true" />
            <h2 :class="['text-sm font-semibold']">
              本地数据
            </h2>
          </div>
          <p :class="['break-all text-xs leading-5 text-slate-500']">
            {{ runtimeStatus?.dataDir || '正在定位数据目录' }}
          </p>
          <dl v-if="runtimeStatus" :class="['mt-4 space-y-2 text-xs']">
            <div :class="['flex items-center justify-between gap-3']">
              <dt class="text-slate-500">采集后端</dt>
              <dd :class="runtimeStatus.backendReady ? 'text-emerald-700' : 'text-red-700'">
                {{ runtimeStatus.backendReady ? '就绪' : '缺失' }}
              </dd>
            </div>
            <div :class="['flex items-center justify-between gap-3']">
              <dt class="text-slate-500">内置浏览器</dt>
              <dd :class="runtimeStatus.browserReady ? 'text-emerald-700' : 'text-red-700'">
                {{ runtimeStatus.browserReady ? '就绪' : '缺失' }}
              </dd>
            </div>
            <div :class="['flex items-center justify-between gap-3']">
              <dt class="text-slate-500">签名运行时</dt>
              <dd :class="runtimeStatus.nodeReady ? 'text-emerald-700' : 'text-red-700'">
                {{ runtimeStatus.nodeReady ? '就绪' : '缺失' }}
              </dd>
            </div>
            <div :class="['flex items-center justify-between gap-3']">
              <dt class="text-slate-500">语义模型</dt>
              <dd :class="runtimeStatus.semanticModelReady ? 'text-emerald-700' : 'text-amber-700'">
                {{ runtimeStatus.semanticModelReady ? '就绪' : '未安装' }}
              </dd>
            </div>
          </dl>
        </section>
      </aside>

      <section :class="['min-w-0 p-6']">
        <div :class="['border border-slate-200 bg-white']">
          <div :class="['border-b border-slate-200 p-5']">
            <div :class="['flex flex-wrap items-center justify-between gap-4']">
              <div>
                <h2 :class="['text-sm font-semibold']">
                  采集任务
                </h2>
                <p :class="['mt-1 text-xs text-slate-500']">
                  {{ currentStep }}
                </p>
              </div>
              <RunToolbar
                :can-start="canStart"
                :running="isRunning"
                :stopping="isStopping"
                @start="startCrawl"
                @stop="stop"
                @analyze="analyzeExistingData"
                @results="openResults"
              />
            </div>

            <div :class="['mt-5 h-2 overflow-hidden bg-slate-100']">
              <div
                :class="['h-full bg-emerald-600 transition-[width] duration-300']"
                :style="{ width: `${progress}%` }"
              />
            </div>
            <div :class="['mt-2 flex items-center justify-between text-xs text-slate-500']">
              <span>{{ isRunning ? '任务运行中' : '等待任务' }}</span>
              <span>{{ progress }}%</span>
            </div>
          </div>

          <div>
            <div :class="['flex h-11 items-center border-b border-slate-800 bg-zinc-900 px-4']">
              <span :class="['text-xs font-medium text-zinc-300']">运行日志</span>
            </div>
            <RuntimeLog :entries="logs" />
          </div>
        </div>
      </section>
    </main>
  </div>
</template>
