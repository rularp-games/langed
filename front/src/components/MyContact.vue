<script setup>
import { nextTick, ref } from 'vue'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/stores/auth'
import AppButton from './ui/AppButton.vue'
import AppInput from './ui/AppInput.vue'
import FormField from './ui/FormField.vue'

/** Контакт в собственной заявке: показать, указать или изменить. */
const props = defineProps({
  /** null — о контакте ещё не спрашивали. */
  contact: { type: String, default: null },
  /** Кто его увидит: «мастер», «организаторы». */
  audience: { type: String, required: true },
  /** (contact: string) => Promise */
  save: { type: Function, required: true },
})

const toast = useToast()
const auth = useAuthStore()
const editing = ref(false)
const saving = ref(false)
const value = ref('')
const input = ref(null)
const error = ref('')

async function edit() {
  value.value = props.contact || auth.user?.last_contact || ''
  error.value = ''
  editing.value = true
  await nextTick()
  input.value?.querySelector('input')?.focus()
}

async function submit() {
  if (saving.value) return
  saving.value = true
  error.value = ''
  try {
    await props.save(value.value.trim())
    editing.value = false
    toast.success('Контакт сохранён')
    auth.refresh()
  } catch (err) {
    error.value = err?.field?.('contact') || err?.detail || 'Не удалось сохранить контакт'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form v-if="editing" ref="input" class="my-contact" novalidate @submit.prevent="submit">
    <FormField label="Контакт" :error="error" :hint="`ВКонтакте, Telegram, почта или телефон. Увидят только ${audience}.`">
      <AppInput v-model="value" maxlength="200" autocomplete="off" />
    </FormField>
    <div class="my-contact__buttons">
      <AppButton type="submit" size="sm" variant="primary" :loading="saving">Сохранить</AppButton>
      <AppButton size="sm" variant="ghost" :disabled="saving" @click="editing = false">Отмена</AppButton>
    </div>
  </form>
  <p v-else class="my-contact__line">
    <span v-if="contact">Контакт: {{ contact }}</span>
    <span v-else class="text-muted">Контакт не указан — с вами не смогут связаться.</span>
    <button type="button" class="my-contact__edit" @click="edit">{{ contact ? 'Изменить' : 'Указать' }}</button>
  </p>
</template>

<style scoped>
.my-contact {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  width: 100%;
}
.my-contact__buttons {
  display: flex;
  gap: var(--space-2);
}
.my-contact__line {
  overflow-wrap: anywhere;
  font-size: var(--text-sm);
}
.my-contact__edit {
  margin-left: var(--space-2);
  padding: 0;
  border: 0;
  background: none;
  color: var(--accent-text);
  text-decoration: underline;
}
</style>
