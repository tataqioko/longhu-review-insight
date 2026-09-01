import type { UnlistenFn } from '@tauri-apps/api/event'
import type { AnalysisOptions, RuntimeEventPayload, RuntimeLogEntry, RuntimeStatus } from '@/types/runtime'

import { invoke } from '@tauri-apps/api/core'
import { listen } from '@tauri-apps/api/event'
import { computed, onScopeDispose, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import { PLATFORMS } from '@/domain/platforms'

export function useCrawlerRuntime() {
  const router = useRouter()
  const selectedPlatformIds = shallowRef<string[]>(PLATFORMS.map(platform => platform.id))
  const runtimeStatus = shallowRef<RuntimeStatus>()
  const isRunning = shallowRef(false)
  const isStopping = shallowRef(false)
  const progress = shallowRef(0)
  const currentStep = shallowRef('就绪')
  const currentPlatform = shallowRef('')
  const analysisOptions = shallowRef<AnalysisOptions>({ excludedWords: [] })
  const logs = shallowRef<RuntimeLogEntry[]>([])
  let nextLogId = 1
  let unlistenRuntime: UnlistenFn | undefined

  const canStart = computed(() => Boolean(
    runtimeStatus.value?.ready
    && selectedPlatformIds.value.length
    && !isRunning.value,
  ))

  function addLog(message: string, level: RuntimeLogEntry['level'] = 'info') {
    const entry: RuntimeLogEntry = {
      id: nextLogId++,
      timestamp: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
      level,
      message,
    }
    logs.value = [...logs.value.slice(-499), entry]
  }

  function platformName(id?: string | null) {
    return PLATFORMS.find(platform => platform.id === id)?.name ?? id ?? ''
  }

  function handleRuntimeEvent(event: RuntimeEventPayload) {
    if (typeof event.progress === 'number')
      progress.value = event.progress

    if (event.platform)
      currentPlatform.value = platformName(event.platform)

    if (event.kind === 'platformStarted')
      currentStep.value = `正在采集 ${currentPlatform.value}`
    else if (event.kind === 'analysisStarted')
      currentStep.value = '正在分析数据'
    else if (event.kind === 'analysisCompleted')
      currentStep.value = '分析完成'
    else if (event.kind === 'cancelled')
      currentStep.value = '任务已停止'

    addLog(event.message.replace(/^\[(?:MediaCrawler|Rust)(?: ERR)?\]\s*/, ''), event.level)
  }

  async function initialize() {
    unlistenRuntime = await listen<RuntimeEventPayload>('runtime-event', event => handleRuntimeEvent(event.payload))
    try {
      runtimeStatus.value = await invoke<RuntimeStatus>('check_runtime')
      analysisOptions.value = await invoke<AnalysisOptions>('get_analysis_settings')
      addLog(runtimeStatus.value.message, runtimeStatus.value.ready ? 'success' : 'error')
    }
    catch (error) {
      addLog(`运行环境检查失败: ${String(error)}`, 'error')
      toast.error('运行环境检查失败', { description: String(error) })
    }
  }

  async function startCrawl() {
    if (!canStart.value)
      return

    isRunning.value = true
    isStopping.value = false
    progress.value = 0
    currentStep.value = '准备采集'
    addLog(`开始采集 ${selectedPlatformIds.value.length} 个平台`, 'info')

    try {
      const cancelled = await invoke<boolean>('start_crawl', {
        platforms: selectedPlatformIds.value,
      })
      if (cancelled)
        return

      currentPlatform.value = ''
      currentStep.value = '正在自动分析'
      addLog('采集完成，开始自动生成词云和报告', 'success')
      const analysisCancelled = await invoke<boolean>('analyze_data', {
        excludeWords: analysisOptions.value.excludedWords,
      })
      if (!analysisCancelled) {
        progress.value = 100
        toast.success('采集和分析已完成')
        await router.push('/result')
      }
    }
    catch (error) {
      currentStep.value = '任务失败'
      addLog(String(error), 'error')
      toast.error('任务执行失败', { description: String(error) })
    }
    finally {
      isRunning.value = false
      isStopping.value = false
      currentPlatform.value = ''
    }
  }

  async function analyzeExistingData(options: AnalysisOptions = {
    excludedWords: analysisOptions.value.excludedWords,
  }) {
    if (isRunning.value)
      return

    isRunning.value = true
    progress.value = 0
    currentStep.value = '正在分析数据'
    try {
      const cancelled = await invoke<boolean>('analyze_data', {
        excludeWords: options.excludedWords,
      })
      if (!cancelled) {
        analysisOptions.value = options
        progress.value = 100
        toast.success('分析完成')
        await router.push('/result')
      }
    }
    catch (error) {
      currentStep.value = '分析失败'
      addLog(String(error), 'error')
      toast.error('分析失败', { description: String(error) })
    }
    finally {
      isRunning.value = false
      isStopping.value = false
    }
  }

  async function stop() {
    if (!isRunning.value || isStopping.value)
      return
    isStopping.value = true
    currentStep.value = '正在停止'
    try {
      const stopped = await invoke<boolean>('stop_current_task')
      if (stopped)
        addLog('已请求停止当前任务', 'warning')
    }
    catch (error) {
      isStopping.value = false
      toast.error('停止任务失败', { description: String(error) })
    }
  }

  function setSelectedPlatforms(ids: string[]) {
    if (!isRunning.value)
      selectedPlatformIds.value = ids
  }

  function openResults() {
    return router.push('/result')
  }

  onScopeDispose(() => {
    unlistenRuntime?.()
  })

  return {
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
    analyzeExistingData,
    stop,
  }
}
