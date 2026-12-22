import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import { useAuthStore } from './auth'

/**
 * Заявки, которые ждут ответа пользователя: runs — на прогоны, которые он ведёт, events — на
 * проведения, которые он организует. Обновляются при входе, переходах между страницами и после
 * ответа на заявку; ошибка загрузки оставляет прежние числа — это подсказка, а не данные страницы.
 */
export const useInboxStore = defineStore('inbox', () => {
  const auth = useAuthStore()
  const runs = ref(0)
  const events = ref(0)
  const total = computed(() => runs.value + events.value)
  let last = 0

  async function refresh() {
    const userId = auth.user?.id
    const current = ++last
    if (!userId) {
      runs.value = 0
      events.value = 0
      return
    }
    try {
      const data = await api.get('/api/pending-registrations/')
      if (current !== last) return
      runs.value = data.runs
      events.value = data.events
    } catch {
      // Счётчик не критичен: обновится при следующем переходе.
    }
  }

  watch(() => auth.user?.id, refresh, { immediate: true })

  return { runs, events, total, refresh }
})
