import type { PlatformDefinition } from '@/types/runtime'

export const PLATFORMS: readonly PlatformDefinition[] = [
  { id: 'xhs', name: '小红书', accentClass: 'text-red-600' },
  { id: 'dy', name: '抖音', accentClass: 'text-cyan-700' },
  { id: 'ks', name: '快手', accentClass: 'text-orange-600' },
  { id: 'bili', name: 'B站', accentClass: 'text-pink-600' },
  { id: 'wb', name: '微博', accentClass: 'text-amber-700' },
  { id: 'tieba', name: '贴吧', accentClass: 'text-violet-700' },
  { id: 'zhihu', name: '知乎', accentClass: 'text-blue-700' },
]
