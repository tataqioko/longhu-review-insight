<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { QrCode, CheckCircle2, AlertCircle, Loader2, X } from '@lucide/vue'
import { invoke } from '@tauri-apps/api/core'
import { toast } from 'vue-sonner'

const router = useRouter()

interface Platform {
  id: string
  name: string
  loginUrl: string
  status: 'unknown' | 'checking' | 'logged_in' | 'not_logged_in'
  color: string
}

const platforms = ref<Platform[]>([
  { id: 'xhs', name: '小红书', loginUrl: 'https://www.xiaohongshu.com/explore', status: 'unknown', color: 'bg-red-500' },
  { id: 'dy', name: '抖音', loginUrl: 'https://www.douyin.com/', status: 'unknown', color: 'bg-blue-500' },
  { id: 'ks', name: '快手', loginUrl: 'https://www.kuaishou.com/', status: 'unknown', color: 'bg-orange-500' },
  { id: 'bili', name: 'B站', loginUrl: 'https://www.bilibili.com/', status: 'unknown', color: 'bg-pink-500' },
  { id: 'wb', name: '微博', loginUrl: 'https://weibo.com/', status: 'unknown', color: 'bg-red-600' },
  { id: 'tieba', name: '贴吧', loginUrl: 'https://tieba.baidu.com/', status: 'unknown', color: 'bg-blue-600' },
  { id: 'zhihu', name: '知乎', loginUrl: 'https://www.zhihu.com/', status: 'unknown', color: 'bg-blue-700' },
])

const loading = ref(true)
const showLoginDialog = ref(false)
const currentPlatform = ref<Platform | null>(null)

onMounted(async () => {
  await checkAllPlatforms()
})

const checkAllPlatforms = async () => {
  loading.value = true
  for (const platform of platforms.value) {
    platform.status = 'checking'
  }

  // TODO: 调用后端检查各平台登录状态
  // 暂时模拟检查
  await new Promise(resolve => setTimeout(resolve, 1000))

  platforms.value.forEach(p => {
    p.status = 'not_logged_in' // 默认未登录
  })

  loading.value = false
}

const openLoginWindow = (platform: Platform) => {
  currentPlatform.value = platform
  showLoginDialog.value = true

  toast.info(`正在打开${platform.name}登录窗口`, {
    description: '请在新窗口中完成登录'
  })

  // 调用 Tauri 命令打开登录窗口
  invoke('open_login_window', {
    platform: platform.id,
    url: platform.loginUrl,
    title: `${platform.name} - 登录`
  }).catch(error => {
    toast.error('打开登录窗口失败', {
      description: String(error)
    })
  })
}

const testLogin = async (platform: Platform) => {
  platform.status = 'checking'

  try {
    // TODO: 调用后端测试登录状态
    await new Promise(resolve => setTimeout(resolve, 1500))

    // 模拟结果
    platform.status = 'logged_in'
    toast.success(`${platform.name}已登录`)
  } catch (error) {
    platform.status = 'not_logged_in'
    toast.error(`${platform.name}未登录`)
  }
}

const goBack = () => {
  router.push('/')
}
</script>

<template>
  <div class="h-screen bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-800">
    <!-- Header -->
    <div class="h-16 bg-white/80 dark:bg-slate-900/80 backdrop-blur-sm border-b border-slate-200 dark:border-slate-700 flex items-center px-6">
      <button
        @click="goBack"
        class="flex items-center gap-2 px-4 py-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
      >
        <X class="w-5 h-5" />
        <span>关闭</span>
      </button>
      <h1 class="ml-6 text-xl font-bold text-slate-900 dark:text-slate-100">
        🔐 平台登录管理
      </h1>
    </div>

    <!-- Main Content -->
    <div class="h-[calc(100vh-4rem)] overflow-y-auto p-6">
      <div class="max-w-5xl mx-auto space-y-6">

        <!-- 说明卡片 -->
        <div class="bg-blue-50 dark:bg-blue-900/20 rounded-xl p-6 border border-blue-200 dark:border-blue-800">
          <h3 class="text-lg font-semibold text-blue-900 dark:text-blue-100 mb-3">
            📖 使用说明
          </h3>
          <div class="space-y-2 text-sm text-blue-800 dark:text-blue-200">
            <p>1. 点击平台卡片的"登录"按钮，会在应用内打开登录窗口</p>
            <p>2. 在新窗口中使用手机扫码或输入账号密码完成登录</p>
            <p>3. 登录成功后，窗口会自动关闭，登录状态会被保存</p>
            <p>4. 所有平台登录完成后，即可开始采集评论</p>
          </div>
        </div>

        <!-- 平台列表 -->
        <div class="grid grid-cols-2 gap-4">
          <div
            v-for="platform in platforms"
            :key="platform.id"
            class="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-lg border-2 transition-all"
            :class="platform.status === 'logged_in' ? 'border-green-500' : 'border-slate-200 dark:border-slate-700'"
          >
            <div class="flex items-start justify-between mb-4">
              <div class="flex items-center gap-3">
                <div :class="platform.color" class="w-12 h-12 rounded-xl flex items-center justify-center text-white text-xl font-bold">
                  {{ platform.name.substring(0, 1) }}
                </div>
                <div>
                  <h3 class="text-lg font-bold text-slate-900 dark:text-slate-100">{{ platform.name }}</h3>
                  <div class="flex items-center gap-2 mt-1">
                    <Loader2 v-if="platform.status === 'checking'" class="w-4 h-4 animate-spin text-blue-500" />
                    <CheckCircle2 v-else-if="platform.status === 'logged_in'" class="w-4 h-4 text-green-500" />
                    <AlertCircle v-else-if="platform.status === 'not_logged_in'" class="w-4 h-4 text-orange-500" />
                    <QrCode v-else class="w-4 h-4 text-slate-400" />

                    <span v-if="platform.status === 'checking'" class="text-sm text-blue-600">检查中...</span>
                    <span v-else-if="platform.status === 'logged_in'" class="text-sm text-green-600">✓ 已登录</span>
                    <span v-else-if="platform.status === 'not_logged_in'" class="text-sm text-orange-600">● 未登录</span>
                    <span v-else class="text-sm text-slate-500">未检查</span>
                  </div>
                </div>
              </div>
            </div>

            <div class="flex gap-2">
              <button
                v-if="platform.status !== 'logged_in'"
                @click="openLoginWindow(platform)"
                class="flex-1 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors flex items-center justify-center gap-2"
              >
                <QrCode class="w-4 h-4" />
                登录
              </button>
              <button
                @click="testLogin(platform)"
                :disabled="platform.status === 'checking'"
                class="flex-1 px-4 py-2 bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-900 dark:text-slate-100 rounded-lg font-medium transition-colors disabled:opacity-50"
              >
                测试连接
              </button>
            </div>
          </div>
        </div>

        <!-- 底部操作 -->
        <div class="bg-white dark:bg-slate-800 rounded-xl p-6 shadow-lg">
          <div class="flex items-center justify-between">
            <div>
              <p class="text-lg font-semibold text-slate-900 dark:text-slate-100">
                已登录: {{ platforms.filter(p => p.status === 'logged_in').length }} / {{ platforms.length }}
              </p>
              <p class="text-sm text-slate-600 dark:text-slate-400 mt-1">
                建议所有平台都登录后再开始采集
              </p>
            </div>
            <button
              @click="goBack"
              class="px-8 py-3 bg-green-600 hover:bg-green-700 text-white rounded-xl font-medium transition-colors"
            >
              完成，开始采集
            </button>
          </div>
        </div>

      </div>
    </div>
  </div>
</template>
