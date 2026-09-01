<script setup lang="ts">
import type { ResultImage } from '@/types/runtime'

defineProps<{
  images: readonly ResultImage[]
}>()

defineEmits<{
  select: [image: ResultImage]
}>()
</script>

<template>
  <div v-if="images.length" :class="['grid grid-cols-1 gap-4 lg:grid-cols-2']">
    <button
      v-for="image in images"
      :key="image.name"
      type="button"
      :class="[
        'overflow-hidden rounded-md border border-slate-200 bg-white text-left',
        'transition-colors hover:border-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-600',
      ]"
      @click="$emit('select', image)"
    >
      <img
        :src="image.dataUrl"
        :alt="image.name"
        :class="['aspect-[3/2] w-full bg-white object-contain']"
      >
      <span :class="['block border-t border-slate-100 px-3 py-2 text-sm font-medium text-slate-800']">
        {{ image.name }}
      </span>
    </button>
  </div>
</template>
