<script setup>
import { computed, watch } from 'vue'
import { CalendarDays, CalendarPlus } from '@lucide/vue'
import { runsApi } from '@/api/runs'
import { useAsyncData } from '@/composables/useAsyncData'
import { useQueryParam } from '@/composables/useQueryParam'
import RunCard from '@/components/RunCard.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppPagination from '@/components/ui/AppPagination.vue'
import AppSkeleton from '@/components/ui/AppSkeleton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import ErrorState from '@/components/ui/ErrorState.vue'

/** Вкладки профиля «Мои записи» (прогоны, куда пользователь записан) и «Я веду» (где он мастер). */
const props = defineProps({
  /** upcoming | past */
  time: { type: String, required: true },
  /** player | master */
  role: { type: String, required: true },
})

const PAGE_SIZE = 48

const page = useQueryParam('page', { number: true, default: 1 })

const { data, error, loading, reload } = useAsyncData(
  (signal) => runsApi.list({ mine: true, role: props.role, time: props.time, page: page.value, pageSize: PAGE_SIZE }, { signal }),
  { watch: [page, () => props.time] },
)

watch(error, (value) => {
  if (value?.status === 404 && page.value > 1) page.value = 1
})

const emptyText = computed(() => {
  if (props.role === 'master') {
    return props.time === 'past'
      ? 'Здесь появятся прогоны, которые вы провели.'
      : 'Добавьте прогон — здесь будут видны заявки, которые ждут вашего ответа.'
  }
  return props.time === 'past'
    ? 'Здесь появятся прогоны, в которых вы участвовали.'
    : 'Запишитесь на прогон в афише — он появится здесь вместе со статусом заявки.'
})
</script>

<template>
  <ErrorState v-if="error" :error="error" title="Не удалось загрузить записи" @retry="reload" />

  <ul v-else-if="!data" class="profile-list" aria-busy="true" aria-label="Загрузка записей">
    <li v-for="n in 3" :key="n"><AppSkeleton height="120px" radius="lg" /></li>
  </ul>

  <EmptyState
    v-else-if="!data.items.length"
    :icon="CalendarDays"
    :title="time === 'past' ? 'Прошедших прогонов нет' : 'Предстоящих прогонов нет'"
    :description="emptyText"
  >
    <AppButton v-if="role === 'master'" variant="primary" :to="{ name: 'run-new' }">
      <CalendarPlus :size="16" aria-hidden="true" />
      Добавить прогон
    </AppButton>
    <AppButton v-else variant="primary" :to="{ name: 'afisha' }">Открыть афишу</AppButton>
  </EmptyState>

  <div v-else class="profile-groups" :class="{ 'is-loading': loading }" :aria-busy="loading">
    <ul class="profile-list">
      <li v-for="run in data.items" :key="run.id">
        <RunCard :run="run" />
      </li>
    </ul>
    <AppPagination v-model:page="page" :count="data.count" :page-size="PAGE_SIZE" :disabled="loading" />
  </div>
</template>

<style scoped>
.profile-groups {
  display: flex;
  flex-direction: column;
  gap: var(--space-6);
  transition: opacity var(--duration);
}
.profile-groups.is-loading {
  opacity: 0.6;
}
.profile-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: var(--space-4);
}
.profile-list > li {
  min-width: 0;
}

@media (max-width: 519px) {
  .profile-list {
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-3);
  }
}
</style>
