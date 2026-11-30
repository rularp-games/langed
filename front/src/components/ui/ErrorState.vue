<script setup>
import { computed } from 'vue'
import { CircleAlert, RotateCw, SearchX } from '@lucide/vue'
import AppButton from './AppButton.vue'
import EmptyState from './EmptyState.vue'
import NotFoundState from './NotFoundState.vue'

/**
 * Ошибка загрузки. Для 404 показывает «не найдено» без кнопки повтора; если задан
 * notFoundTitle (страница записи: «Игра не найдена»), — общий шаблон NotFoundState с кнопками
 * «На афишу» / «К играм» и заголовком вкладки.
 *   <ErrorState v-else-if="error" :error="error" not-found-title="Игра не найдена" @retry="reload" />
 */
const props = defineProps({
  /** ApiError (или любой объект с detail/status) либо строка. */
  error: { type: [Object, String], default: null },
  title: { type: String, default: '' },
  /** Заголовок для случая 404 на странице записи. */
  notFoundTitle: { type: String, default: '' },
})
defineEmits(['retry'])

const notFound = computed(() => props.error?.status === 404)
const heading = computed(() => {
  if (notFound.value) return 'Страница не найдена'
  return props.title || 'Не удалось загрузить данные'
})
const description = computed(() => {
  if (notFound.value) return 'Возможно, ссылка устарела или запись удалена.'
  return typeof props.error === 'string' ? props.error : props.error?.detail || ''
})
</script>

<template>
  <NotFoundState
    v-if="notFound && notFoundTitle"
    :title="notFoundTitle"
    description="Возможно, ссылка устарела или запись удалена."
  />
  <EmptyState v-else :title="heading" :description="description" :icon="notFound ? SearchX : CircleAlert" role="alert">
    <slot>
      <AppButton v-if="!notFound" @click="$emit('retry')">
        <RotateCw :size="16" aria-hidden="true" />
        Повторить
      </AppButton>
    </slot>
  </EmptyState>
</template>
