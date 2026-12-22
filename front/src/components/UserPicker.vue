<script setup>
import { computed, onBeforeUnmount, ref, useId } from 'vue'
import { Search, UserPlus } from '@lucide/vue'
import { isAbortError } from '@/api/client'
import { usersApi } from '@/api/users'
import { useAuthStore } from '@/stores/auth'
import { useToast } from '@/composables/useToast'
import AppBadge from './ui/AppBadge.vue'
import AppSpinner from './ui/AppSpinner.vue'
import UserCreateDialog from './UserCreateDialog.vue'

/**
 * Поиск и выбор пользователя (GET /api/users/search/, только для вошедших).
 * Стрелки — перемещение по списку, Enter — выбор, Esc — закрыть. После выбора поле очищается.
 *   <UserPicker label="Добавить автора" :exclude="game.creators.map((c) => c.id)" @select="add" />
 * Администратору последним пунктом предлагается завести человека, которого ещё нет на портале.
 * Событие select: {id, displayName, username|null, email|null} — логин и почта приходят только администраторам.
 */
const props = defineProps({
  /** Подпись поля для экранных дикторов. */
  label: { type: String, required: true },
  placeholder: { type: String, default: 'Имя, фамилия или ссылка ВКонтакте' },
  /** id пользователей, которых не предлагать (уже добавленные). */
  exclude: { type: Array, default: () => [] },
  disabled: Boolean,
  debounce: { type: Number, default: 250 },
})
const emit = defineEmits(['select'])

const auth = useAuthStore()
const toast = useToast()

const listId = `users-${useId()}`
const query = ref('')
const results = ref([])
const open = ref(false)
const loading = ref(false)
const failed = ref(false)
const active = ref(-1)
const input = ref(null)
let timer = null
let controller = null

const options = computed(() => results.value.filter((user) => !props.exclude.includes(user.id)))
// Пункт «Завести пользователя» идёт за найденными и выбирается с клавиатуры так же, как они.
const canCreate = computed(() => Boolean(auth.user?.isStaff) && !loading.value && !failed.value)
const count = computed(() => options.value.length + (canCreate.value ? 1 : 0))
const tooShort = computed(() => query.value.trim().length < 2)

async function search() {
  controller?.abort()
  const text = query.value.trim()
  if (text.length < 2) {
    results.value = []
    loading.value = false
    return
  }
  const current = new AbortController()
  controller = current
  loading.value = true
  failed.value = false
  try {
    results.value = await usersApi.search(text, { signal: current.signal })
    active.value = options.value.length ? 0 : -1
  } catch (error) {
    if (isAbortError(error)) return
    results.value = []
    failed.value = true
  } finally {
    if (controller === current) loading.value = false
  }
}

function onInput() {
  open.value = true
  active.value = -1
  clearTimeout(timer)
  timer = setTimeout(search, props.debounce)
}

function choose(user) {
  emit('select', user)
  query.value = ''
  results.value = []
  open.value = false
  active.value = -1
  input.value?.focus()
}

// --- Новый пользователь ---
const createOpen = ref(false)
const createQuery = ref('')

function openCreate() {
  createQuery.value = query.value.trim()
  open.value = false
  createOpen.value = true
}

function onCreated(user) {
  if (props.exclude.includes(user.id)) {
    toast.info(`${user.displayName} уже в списке`)
    return
  }
  toast.success(
    user.created
      ? `${user.displayName}: пользователь заведён, владение перейдёт к нему при входе через VK ID`
      : `${user.displayName} уже есть на портале`,
  )
  choose(user)
}

function onKeydown(event) {
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    open.value = true
    if (!count.value) return
    const step = event.key === 'ArrowDown' ? 1 : -1
    active.value = (active.value + step + count.value) % count.value
  } else if (event.key === 'Enter') {
    if (!open.value || tooShort.value || active.value < 0) return
    if (options.value[active.value]) {
      event.preventDefault()
      choose(options.value[active.value])
    } else if (canCreate.value && active.value === options.value.length) {
      event.preventDefault()
      openCreate()
    }
  } else if (event.key === 'Escape' && open.value) {
    // Не даём Esc закрыть диалог, в котором стоит поле.
    event.preventDefault()
    event.stopPropagation()
    open.value = false
  }
}

const notFoundText = computed(() =>
  auth.user?.isStaff
    ? 'Никого не нашли'
    : 'Никого не нашли. Человек должен хотя бы раз войти на портал — или попросите администратора завести его.',
)

function onBlur() {
  // Клик по варианту обрабатывается на mousedown, поэтому закрывать можно сразу.
  open.value = false
}

onBeforeUnmount(() => {
  clearTimeout(timer)
  controller?.abort()
})

defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <div class="picker">
    <Search class="picker__icon" :size="16" aria-hidden="true" />
    <input
      ref="input"
      v-model="query"
      type="text"
      class="control picker__input"
      role="combobox"
      autocomplete="off"
      aria-autocomplete="list"
      :aria-label="label"
      :aria-expanded="open && !tooShort"
      :aria-controls="listId"
      :aria-activedescendant="active >= 0 ? `${listId}-${active}` : undefined"
      :placeholder="placeholder"
      :disabled="disabled"
      @input="onInput"
      @focus="open = true"
      @blur="onBlur"
      @keydown="onKeydown"
    />
    <AppSpinner v-if="loading" class="picker__spinner" :size="16" />

    <div v-show="open && !tooShort" class="picker__popup">
      <ul :id="listId" class="picker__list" role="listbox" :aria-label="label">
        <li
          v-for="(user, index) in options"
          :id="`${listId}-${index}`"
          :key="user.id"
          role="option"
          class="picker__option"
          :class="{ 'is-active': index === active }"
          :aria-selected="index === active"
          @mousedown.prevent="choose(user)"
          @mousemove="active = index"
        >
          <span class="picker__name">{{ user.displayName }}</span>
          <AppBadge v-if="user.isPending" class="picker__pending">ещё не входил</AppBadge>
          <span v-else-if="user.username && user.username !== user.displayName" class="picker__username">{{ user.username }}</span>
        </li>
        <li
          v-if="canCreate"
          :id="`${listId}-${options.length}`"
          role="option"
          class="picker__option picker__option--create"
          :class="{ 'is-active': active === options.length }"
          :aria-selected="active === options.length"
          @mousedown.prevent="openCreate"
          @mousemove="active = options.length"
        >
          <UserPlus :size="16" aria-hidden="true" />
          <span class="picker__name">Завести пользователя по VK ID</span>
        </li>
      </ul>
      <p v-if="!options.length" class="picker__status" role="status">
        {{ failed ? 'Не удалось выполнить поиск' : loading ? 'Ищем…' : notFoundText }}
      </p>
    </div>

    <UserCreateDialog v-if="auth.user?.isStaff" v-model:open="createOpen" :query="createQuery" @created="onCreated" />
  </div>
</template>

<style scoped>
.picker {
  position: relative;
  width: 100%;
}
.picker__icon {
  position: absolute;
  top: 50%;
  left: var(--space-3);
  translate: 0 -50%;
  color: var(--text-subtle);
  pointer-events: none;
}
.picker__input {
  padding-inline: calc(var(--space-3) + 16px + var(--space-2)) var(--space-8);
}
.picker__spinner {
  position: absolute;
  top: 50%;
  right: var(--space-3);
  translate: 0 -50%;
  color: var(--text-subtle);
}
.picker__popup {
  position: absolute;
  top: calc(100% + var(--space-1));
  left: 0;
  right: 0;
  z-index: 30;
  max-height: 260px;
  padding: var(--space-1);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  box-shadow: var(--shadow-md);
  overflow-y: auto;
}
.picker__option {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-3);
  min-height: var(--control-h-md);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.picker__option.is-active {
  background: var(--surface-hover);
}
.picker__option--create {
  align-items: center;
  justify-content: flex-start;
  gap: var(--space-2);
  color: var(--accent-text);
  font-weight: 550;
}
.picker__pending {
  flex: none;
}
.picker__name {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.picker__username {
  flex: none;
  color: var(--text-subtle);
  font-size: var(--text-sm);
}
.picker__status {
  padding: var(--space-2) var(--space-3);
  color: var(--text-muted);
  font-size: var(--text-sm);
}
</style>
