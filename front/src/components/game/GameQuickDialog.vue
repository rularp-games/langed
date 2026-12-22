<script setup>
import { reactive, ref, watch } from 'vue'
import { gamesApi } from '@/api/games'
import { useFormErrors } from '@/composables/useFormErrors'
import { DEFAULT_GAME_KIND, GAME_KINDS } from '@/utils/game'
import AppAlert from '@/components/ui/AppAlert.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppDialog from '@/components/ui/AppDialog.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import FormField from '@/components/ui/FormField.vue'

/** Добавить игру, не уходя из формы прогона: только главное. Событие created — с новой игрой. */
const props = defineProps({
  /** Что искали в каталоге — станет названием. */
  name: { type: String, default: '' },
})
const emit = defineEmits(['created'])
const open = defineModel('open', { type: Boolean, default: false })

const kinds = GAME_KINDS.map(({ value, label }) => ({ value, label }))
const form = reactive({ name: '', kind: DEFAULT_GAME_KIND, playersMax: '' })
const { errors, validate, recheck, reset: resetErrors } = useFormErrors(form, { check })
const formError = ref('')
const saving = ref(false)

watch(open, (value) => {
  if (!value) return
  Object.assign(form, { name: props.name, kind: DEFAULT_GAME_KIND, playersMax: '' })
  resetErrors()
  formError.value = ''
})

function check() {
  const result = {}
  if (!form.name.trim()) result.name = 'Укажите название игры'
  if (form.playersMax !== '' && form.playersMax !== null) {
    const max = Number(form.playersMax)
    if (!Number.isInteger(max) || max < 1) result.playersMax = 'Укажите целое число от 1 или оставьте поле пустым'
  }
  return result
}

async function submit() {
  if (saving.value) return
  formError.value = ''
  if (!validate()) return
  saving.value = true
  try {
    const game = await gamesApi.create({
      name: form.name.trim(),
      kind: form.kind,
      playersMax: form.playersMax === '' || form.playersMax === null ? null : Number(form.playersMax),
    })
    open.value = false
    emit('created', game)
  } catch (err) {
    errors.value = { name: err?.field?.('name'), playersMax: err?.field?.('playersMax') }
    if (!errors.value.name && !errors.value.playersMax) {
      formError.value = err?.detail || 'Не удалось добавить игру. Попробуйте ещё раз.'
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <!-- Поле выбора игры стоит внутри другой формы: в body «Добавить» не отправит и её. -->
  <Teleport to="body">
    <AppDialog v-model:open="open" title="Новая игра" :dismissible="!saving">
      <form id="game-quick-form" class="quick-form" novalidate @submit.prevent="submit" @focusout="recheck" @change="recheck">
        <p class="quick-form__note">Вы станете автором игры. Анонс, постер и роли можно добавить позже на её странице.</p>
        <AppAlert v-if="formError" tone="danger">{{ formError }}</AppAlert>
        <FormField label="Название" :error="errors.name" required>
          <AppInput v-model="form.name" maxlength="255" autocomplete="off" autofocus />
        </FormField>
        <FormField label="Тип" hint="КРИ — кабинетная ролевая игра, НРИ — настольная ролевая.">
          <AppSelect v-model="form.kind" :options="kinds" />
        </FormField>
        <FormField label="Максимум игроков" :error="errors.playersMax" hint="Необязательно">
          <AppInput v-model="form.playersMax" type="number" min="1" step="1" inputmode="numeric" />
        </FormField>
      </form>
      <template #footer>
        <AppButton :disabled="saving" @click="open = false">Отмена</AppButton>
        <AppButton type="submit" form="game-quick-form" variant="primary" :loading="saving">Добавить игру</AppButton>
      </template>
    </AppDialog>
  </Teleport>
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
