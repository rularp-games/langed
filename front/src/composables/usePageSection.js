import { onBeforeUnmount, ref, toValue, watchEffect } from 'vue'
import { onBeforeRouteUpdate, useRoute } from 'vue-router'
import { useUiStore } from '@/stores/ui'

/**
 * Раздел шапки для страниц, где он известен только после загрузки данных. Статичный раздел
 * задаётся в meta.section маршрута; пустое значение здесь — оставить его.
 *   usePageSection(() => (run.value?.eventId ? 'conventions' : null))
 * Значение привязано к пути страницы: после ухода на другую страницу шапка снова берёт раздел
 * из маршрута, даже если эта страница ещё не размонтирована.
 */
export function usePageSection(source) {
  const route = useRoute()
  const ui = useUiStore()
  const path = ref(route.path)

  // Та же страница с другим id (переход с прогона на прогон) — путь меняется, компонент остаётся.
  onBeforeRouteUpdate((to) => {
    path.value = to.path
  })

  watchEffect(() => {
    ui.pageSection = { path: path.value, section: toValue(source) || null }
  })

  onBeforeUnmount(() => {
    if (ui.pageSection?.path === path.value) ui.pageSection = null
  })
}
