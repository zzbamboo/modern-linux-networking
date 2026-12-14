<script>
// 同一页的多个图表及站内导航后的图表使用不同的 SVG ID。
let diagramId = 0
</script>

<script setup>
import { onMounted, ref, watch } from 'vue'
import { useData } from 'vitepress'

const props = defineProps({ source: { type: String, required: true } })
const { isDark } = useData()
const svg = ref('')
const error = ref('')

onMounted(() => {
  watch([() => props.source, isDark], async ([source, dark], _, onCleanup) => {
    let cancelled = false
    onCleanup(() => { cancelled = true })

    try {
      // Mermaid 需要 DOM，仅在浏览器挂载后按需加载，避免静态构建访问 document。
      const { default: mermaid } = await import('mermaid')
      await document.fonts.ready
      if (cancelled) return

      mermaid.initialize({
        startOnLoad: false,
        securityLevel: 'strict',
        suppressErrorRendering: true,
        theme: dark ? 'dark' : 'default',
      })
      const result = await mermaid.render(`mermaid-${++diagramId}`, source)
      if (cancelled) return

      svg.value = result.svg
      error.value = ''
    } catch (cause) {
      if (cancelled) return
      svg.value = ''
      error.value = cause instanceof Error ? cause.message : String(cause)
    }
  }, { immediate: true })
})
</script>

<template>
  <div class="mermaid-diagram">
    <div v-if="svg" v-html="svg" />
    <pre v-else><code>{{ source }}</code></pre>
    <p v-if="error" class="mermaid-error" role="alert">Mermaid 图表渲染失败：{{ error }}</p>
  </div>
</template>

<style scoped>
.mermaid-diagram {
  margin: 16px 0;
  overflow-x: auto;
}

.mermaid-diagram :deep(svg) {
  display: block;
  margin: 0 auto;
}

.mermaid-error {
  color: var(--vp-c-danger-1);
}
</style>
