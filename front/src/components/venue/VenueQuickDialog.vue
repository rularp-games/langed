<script setup>
import { reactive, ref, watch } from 'vue'
import { venuesApi } from '@/api/venues'
import { useFormErrors } from '@/composables/useFormErrors'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import FormField from '@/components/ui/FormField.vue'

/**
 * Добавить площадку, не уходя из формы прогона. Сразу с помещением: прогон привязывается
 * к площадке через него. Событие created — с площадкой, помещение уже в rooms.
 */
const props = defineProps({
  cityId: { type: [Number, String], required: true },
  cityName: { type: String, default: '' },
})
const emit = defineEmits(['created'])
const open = defineModel('open', { type: Boolean, default: false })

const form = reactive({ name: '', address: '', room: '' })
const { errors, validate, recheck, reset: resetErrors } = useFormErrors(form, {
  check: () => ({
    name: form.name.trim() ? '' : 'Укажите название площадки',
    room: form.room.trim() ? '' : 'Укажите помещение, где пройдёт игра',
  }),
})
const formError = ref('')
const saving = ref(false)
// Площадка уже создана, а помещение не получилось: повтор не должен завести вторую площадку.
let createdVenue = null

watch(open, (value) => {
  if (!value) return
  Object.assign(form, { name: '', address: '', room: 'Основной зал' })
  createdVenue = null
  resetErrors()
  formError.value = ''
})

async function submit() {
  if (saving.value) return
  formError.value = ''
  if (!validate()) return
  saving.value = true
  try {
    const data = { name: form.name.trim(), address: form.address.trim(), cityId: Number(props.cityId) }
    createdVenue = createdVenue ? await venuesApi.update(createdVenue.id, data) : await venuesApi.create(data)
    const room = await venuesApi.createRoom({ venueId: createdVenue.id, name: form.room.trim() })
    open.value = false
    emit('created', { ...createdVenue, rooms: [room] })
  } catch (err) {
    errors.value = { name: err?.field?.('name'), address: err?.field?.('address') }
    if (!errors.value.name && !errors.value.address) {
      formError.value = err?.detail || 'Не удалось добавить площадку. Попробуйте ещё раз.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AppDialog v-model:open="open" title="Новая площадка" :dismissible="!saving">
    <form id="venue-quick-form" class="quick-form" novalidate @submit.prevent="submit" @focusout="recheck" @change="recheck">
      <p v-if="cityName" class="quick-form__note">Город: {{ cityName }}</p>
      <AppAlert v-if="formError" tone="danger">{{ formError }}</AppAlert>
      <FormField label="Название" :error="errors.name" required>
        <AppInput v-model="form.name" maxlength="255" autocomplete="off" autofocus />
      </FormField>
      <FormField label="Адрес" :error="errors.address" hint="Улица, дом, этаж. Необязательно.">
        <AppInput v-model="form.address" autocomplete="off" />
      </FormField>
      <FormField label="Помещение" :error="errors.room" hint="Остальные помещения можно добавить на странице площадки." required>
        <AppInput v-model="form.room" maxlength="255" autocomplete="off" />
      </FormField>
    </form>
    <template #footer>
      <AppButton :disabled="saving" @click="open = false">Отмена</AppButton>
      <AppButton type="submit" form="venue-quick-form" variant="primary" :loading="saving">Добавить площадку</AppButton>
    </template>
  </AppDialog>
</template>

<style scoped>
.quick-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.quick-form__note {
  color: var(--text-muted);
}
</style>
