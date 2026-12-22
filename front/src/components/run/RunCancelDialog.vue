<script setup>
import { ref, watch } from 'vue'
import { runsApi } from '@/api/runs'
import { plural } from '@/utils/format'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppTextarea from '@/components/ui/AppTextarea.vue'
import FormField from '@/components/ui/FormField.vue'

/** Отмена прогона с причиной. Событие cancelled — с обновлённым прогоном. */
const props = defineProps({
  run: { type: Object, required: true },
})
const emit = defineEmits(['cancelled'])
const open = defineModel('open', { type: Boolean, default: false })

const reason = ref('')
const failure = ref('')
const saving = ref(false)

watch(open, (value) => {
  if (!value) return
  reason.value = ''
  failure.value = ''
})

async function submit() {
  if (saving.value) return
  saving.value = true
  failure.value = ''
  try {
    const run = await runsApi.cancel(props.run.id, reason.value.trim())
    open.value = false
    emit('cancelled', run)
  } catch (err) {
    failure.value = err?.detail || 'Не удалось отменить прогон. Попробуйте ещё раз.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppDialog v-model:open="open" title="Отменить прогон?" :dismissible="!saving">
    <form id="run-cancel-form" class="cancel" novalidate @submit.prevent="submit">
      <p>
        Прогон пропадёт из афиши, запись закроется. Заявки сохранятся, вернуть прогон можно в любой момент.
      </p>
      <!-- Рассылки на портале нет: мастер должен знать, что предупредить игроков нужно самому. -->
      <AppAlert v-if="run.registeredCount" tone="warning">
        На прогон {{ plural(run.registeredCount, ['записан', 'записаны', 'записано']) }} {{ run.registeredCount }}
        {{ plural(run.registeredCount, ['игрок', 'игрока', 'игроков']) }}. Уведомлений портал не рассылает — отмену
        они увидят у себя в «Моих записях». Предупредите их сами.
      </AppAlert>
      <AppAlert v-if="failure" tone="danger">{{ failure }}</AppAlert>
      <FormField label="Причина" hint="Необязательно. Её увидят все, кто откроет прогон.">
        <AppTextarea v-model="reason" rows="3" maxlength="500" autofocus />
      </FormField>
    </form>
    <template #footer>
      <AppButton :disabled="saving" @click="open = false">Не отменять</AppButton>
      <AppButton variant="danger" type="submit" form="run-cancel-form" :loading="saving">Отменить прогон</AppButton>
    </template>
  </AppDialog>
</template>

<style scoped>
.cancel {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
</style>
