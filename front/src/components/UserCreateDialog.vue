<script setup>
import { reactive, ref, watch } from 'vue'
import { usersApi } from '@/api/users'
import { useFormErrors } from '@/composables/useFormErrors'
import { looksLikeVk } from '@/utils/vk'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import FormField from '@/components/ui/FormField.vue'

/**
 * Завести пользователя, которого ещё нет на портале (только администраторы).
 * Событие created: {id, username, displayName, isPending, created} — created: false, если
 * человек с таким VK ID уже есть.
 */
const props = defineProps({
  /** Что искали: ссылка попадёт в поле VK, остальное — в имя и фамилию. */
  query: { type: String, default: '' },
})
const emit = defineEmits(['created'])
const open = defineModel('open', { type: Boolean, default: false })

const form = reactive({ vk: '', firstName: '', lastName: '' })
const { errors, validate, recheck, reset: resetErrors } = useFormErrors(form, { check })
const formError = ref('')
const saving = ref(false)

watch(open, (value) => {
  if (!value) return
  const isVk = looksLikeVk(props.query)
  const [firstName = '', ...rest] = isVk ? [] : props.query.split(/\s+/)
  Object.assign(form, { vk: isVk ? props.query : '', firstName, lastName: rest.join(' ') })
  resetErrors()
  formError.value = ''
  saving.value = false
})

function check() {
  const result = {}
  if (!form.vk.trim()) result.vk = 'Укажите VK ID или ссылку на профиль'
  if (!form.firstName.trim()) result.firstName = 'Укажите имя'
  return result
}

async function submit() {
  if (saving.value) return
  formError.value = ''
  if (!validate()) return
  saving.value = true
  try {
    const user = await usersApi.precreate({
      vk: form.vk.trim(),
      firstName: form.firstName.trim(),
      lastName: form.lastName.trim(),
    })
    open.value = false
    emit('created', user)
  } catch (err) {
    errors.value = {
      vk: err?.field?.('vk'),
      firstName: err?.field?.('firstName'),
      lastName: err?.field?.('lastName'),
    }
    if (!Object.values(errors.value).some(Boolean)) {
      formError.value = err?.detail || 'Не удалось завести пользователя. Попробуйте ещё раз.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <!-- Поле выбора бывает внутри другой формы: в body «Завести» не отправит и её. -->
  <Teleport to="body">
    <AppDialog v-model:open="open" title="Новый пользователь" :dismissible="!saving">
      <form id="user-create-form" class="user-form" novalidate @submit.prevent="submit" @focusout="recheck" @change="recheck">
        <p class="user-form__note">
          Для тех, кто ещё не входил на портал. Когда человек войдёт через VK ID, он получит всё, что вы ему назначили.
        </p>
        <AppAlert v-if="formError" tone="danger">{{ formError }}</AppAlert>
        <FormField
          label="ВКонтакте"
          :error="errors.vk"
          hint="Числовой ID или ссылка вида vk.com/id123456. Короткое имя страницы не подходит."
          required
        >
          <AppInput v-model="form.vk" autocomplete="off" autofocus />
        </FormField>
        <FormField label="Имя" :error="errors.firstName" required>
          <AppInput v-model="form.firstName" maxlength="150" autocomplete="off" />
        </FormField>
        <FormField label="Фамилия" :error="errors.lastName">
          <AppInput v-model="form.lastName" maxlength="150" autocomplete="off" />
        </FormField>
      </form>
      <template #footer>
        <AppButton :disabled="saving" @click="open = false">Отмена</AppButton>
        <AppButton type="submit" form="user-create-form" variant="primary" :loading="saving">Завести</AppButton>
      </template>
    </AppDialog>
  </Teleport>
</template>

<style scoped>
.user-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.user-form__note {
  color: var(--text-muted);
}
</style>
