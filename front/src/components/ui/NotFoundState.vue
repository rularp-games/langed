<script setup>
import { watchEffect } from 'vue'
import { Compass } from '@lucide/vue'
import { formatTitle } from '@/composables/usePageTitle'
import AppButton from './AppButton.vue'
import EmptyState from './EmptyState.vue'

/**
 * «Не найдено» — одинаково для неизвестного адреса и для отсутствующей записи (игры, прогона…):
 * заголовок, пояснение, кнопки «На афишу» и «К играм». Ставит заголовок вкладки «<title> — Langed».
 *   <NotFoundState title="Игра не найдена" />
 */
const props = defineProps({
  title: { type: String, default: 'Страница не найдена' },
  description: {
    type: String,
    default: 'Такой страницы нет. Возможно, ссылка устарела или в адресе опечатка.',
  },
})

watchEffect(() => {
  document.title = formatTitle(props.title)
})
</script>

<template>
  <EmptyState :icon="Compass" :title="title" :description="description">
    <AppButton variant="primary" to="/">На афишу</AppButton>
    <AppButton :to="{ name: 'games' }">К играм</AppButton>
  </EmptyState>
</template>
