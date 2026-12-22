<script setup>
import { computed, ref } from 'vue'
import { Check, CheckCheck, Clock, X } from '@lucide/vue'
import { runsApi } from '@/api/runs'
import { useConfirm } from '@/composables/useConfirm'
import { plural } from '@/utils/format'
import { useToast } from '@/composables/useToast'
import { useInboxStore } from '@/stores/inbox'
import { formatTimestamp } from '@/utils/datetime'
import { ROLE_PREFERENCES, isRunOver, registrationStatusMeta, runAvailability } from '@/utils/registration'
import ContactLink from '@/components/ContactLink.vue'
import RegistrationStatusBadge from '@/components/RegistrationStatusBadge.vue'
import AppBadge from '@/components/ui/AppBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'

/**
 * Заявки на прогон для мастера, организатора конвента и staff: счётчики по статусам и таблица
 * с изменением статуса (на телефоне строки превращаются в карточки).
 * Обновлённый прогон (ответ update_registration) отдаёт родителю событием `update`.
 */
const props = defineProps({
  /** Полный прогон из runsApi.get с массивом registrations. */
  run: { type: Object, required: true },
})
const emit = defineEmits(['update'])

const toast = useToast()
const inbox = useInboxStore()
const confirm = useConfirm()

const STATUS_ORDER = ['pending', 'confirmed', 'waitlist', 'rejected', 'cancelled']
const ACTIONS = [
  { status: 'confirmed', label: 'Подтвердить', icon: Check, done: 'Заявка подтверждена' },
  { status: 'waitlist', label: 'В лист ожидания', icon: Clock, done: 'Заявка перенесена в лист ожидания' },
  { status: 'rejected', label: 'Отклонить', icon: X, done: 'Заявка отклонена' },
]

const rank = (status) => {
  const index = STATUS_ORDER.indexOf(status)
  return index === -1 ? STATUS_ORDER.length : index
}

const registrations = computed(() =>
  [...(props.run.registrations ?? [])].sort(
    (a, b) => rank(a.status) - rank(b.status) || String(a.createdAt).localeCompare(String(b.createdAt)),
  ),
)

const counters = computed(() =>
  STATUS_ORDER.map((status) => ({
    status,
    ...registrationStatusMeta(status),
    count: registrations.value.filter((item) => item.status === status).length,
  })).filter((item) => item.count),
)

const hasRoles = computed(() => {
  const game = props.run.game
  return Boolean(game && (game.femaleRolesMax || game.femaleRolesMin || game.maleRolesMax || game.maleRolesMin))
})
const showRole = computed(
  () => hasRoles.value || registrations.value.some((item) => item.rolePreference !== 'any' || item.isTechnician),
)

/** «Женская», «Игротехник»; игротехнику предпочтение роли не нужно. */
const roleLabel = (item) =>
  item.isTechnician
    ? 'Игротехник'
    : (ROLE_PREFERENCES.find((option) => option.value === item.rolePreference)?.label ?? item.rolePreference)
const actionsFor = (registration) => ACTIONS.filter((action) => action.status !== registration.status)

/** `${id}:${status}` заявки, статус которой сейчас меняется. */
const busy = ref('')

const pendingCount = computed(() => registrations.value.filter((item) => item.status === 'pending').length)
const canConfirmAll = computed(() => pendingCount.value > 1 && !isRunOver(runAvailability(props.run)))

async function confirmAll() {
  if (busy.value) return
  const limit = props.run.effectiveMaxPlayers
  const ok = await confirm({
    title: 'Подтвердить ожидающие заявки?',
    message: `Ждут ответа: ${pendingCount.value}. ${
      limit ? `Подтвердим по порядку подачи, пока не наберётся ${limit} ${plural(limit, ['игрок', 'игрока', 'игроков'])}.` : 'Лимита игроков нет — подтвердим все.'
    }`,
    confirmText: 'Подтвердить',
  })
  if (!ok) return
  busy.value = 'all'
  try {
    const { confirmed, run } = await runsApi.confirmPending(props.run.id)
    emit('update', run)
    inbox.refresh()
    if (confirmed) toast.success(`Подтверждено заявок: ${confirmed}`)
    else toast.info('Свободных мест нет — заявки остались ждать')
  } catch (err) {
    toast.apiError(err, 'Не удалось подтвердить заявки')
  } finally {
    busy.value = ''
  }
}

/** Подтверждение сверх лимита возможно, но только осознанное. */
async function overLimitAccepted(registration, status) {
  const limit = props.run.effectiveMaxPlayers
  if (status !== 'confirmed' || registration.isTechnician || !limit || props.run.confirmedCount < limit) return true
  return confirm({
    title: 'Все места заняты',
    message: `Уже подтверждено ${props.run.confirmedCount} из ${limit}. Подтвердить ещё одного игрока сверх лимита?`,
    confirmText: 'Подтвердить сверх лимита',
  })
}

async function setStatus(registration, action) {
  if (busy.value || !(await overLimitAccepted(registration, action.status))) return
  busy.value = `${registration.id}:${action.status}`
  try {
    const { run } = await runsApi.updateRegistration(props.run.id, registration.id, action.status)
    emit('update', run)
    inbox.refresh()
    toast.success(`${action.done}: ${registration.user.displayName}`)
  } catch (err) {
    toast.apiError(err, 'Не удалось изменить статус заявки')
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section class="regs" aria-labelledby="run-registrations-title">
    <div class="regs__head">
      <h2 id="run-registrations-title" class="regs__title">Заявки</h2>
      <ul v-if="counters.length" class="regs__counters" aria-label="Заявки по статусам">
        <li v-for="item in counters" :key="item.status">
          <AppBadge :tone="item.tone">{{ item.label }}: {{ item.count }}</AppBadge>
        </li>
      </ul>
      <AppButton v-if="canConfirmAll" size="sm" class="regs__all" :loading="busy === 'all'" :disabled="Boolean(busy)" @click="confirmAll">
        <CheckCheck :size="14" aria-hidden="true" />
        Подтвердить ожидающие
      </AppButton>
    </div>

    <p v-if="!registrations.length" class="text-muted">Заявок пока нет.</p>

    <div v-else class="regs__scroll">
      <table class="regs__table">
        <thead>
          <tr>
            <th scope="col">Игрок</th>
            <th v-if="showRole" scope="col">Роль</th>
            <th scope="col">Комментарий</th>
            <th scope="col">Статус</th>
            <th scope="col"><span class="visually-hidden">Действия</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="registration in registrations" :key="registration.id">
            <th scope="row" class="regs__name">
              {{ registration.user.displayName }}
              <span v-if="registration.contact" class="regs__contact"><ContactLink :text="registration.contact" /></span>
              <span class="regs__date">{{ formatTimestamp(registration.createdAt) }}</span>
            </th>
            <td v-if="showRole" data-label="Роль">{{ roleLabel(registration) }}</td>
            <td data-label="Комментарий" class="regs__comment" :class="{ 'regs__cell--empty': !registration.comment }">
              {{ registration.comment || '—' }}
            </td>
            <td data-label="Статус" class="regs__status">
              <RegistrationStatusBadge :status="registration.status" />
            </td>
            <td class="regs__actions">
              <AppButton
                v-for="action in actionsFor(registration)"
                :key="action.status"
                size="sm"
                :variant="action.status === 'confirmed' ? 'secondary' : 'ghost'"
                :loading="busy === `${registration.id}:${action.status}`"
                :disabled="Boolean(busy)"
                :aria-label="`${action.label}: ${registration.user.displayName}`"
                @click="setStatus(registration, action)"
              >
                <component :is="action.icon" :size="14" aria-hidden="true" />
                {{ action.label }}
              </AppButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.regs {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  min-width: 0;
}
.regs__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-2) var(--space-4);
}
.regs__head h2 {
  font-size: var(--text-md);
}
.regs__all {
  margin-left: auto;
}
.regs__counters {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.regs__scroll {
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
}
.regs__table {
  width: 100%;
  border-collapse: collapse;
  font-size: var(--text-sm);
}
.regs__table th,
.regs__table td {
  padding: var(--space-2) var(--space-3);
  text-align: left;
  vertical-align: top;
}
.regs__table thead th {
  border-bottom: 1px solid var(--border);
  background: var(--surface-2);
  color: var(--text-muted);
  font-weight: 550;
  white-space: nowrap;
}
.regs__table tbody tr + tr > * {
  border-top: 1px solid var(--border);
}
/* Шапка сайта закреплена: по ссылке «Ответить на заявки» заголовок не должен уехать под неё. */
.regs__title {
  scroll-margin-top: calc(var(--header-height) + var(--space-6));
}
.regs__name {
  min-width: 11rem;
  font-weight: 600;
}
.regs__comment {
  min-width: 10rem;
  max-width: 28rem;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.regs__status {
  white-space: nowrap;
}
.regs__contact {
  display: block;
  font-weight: 400;
}
.regs__date {
  display: block;
  color: var(--text-muted);
  font-size: var(--text-xs);
  font-weight: 400;
  font-variant-numeric: tabular-nums;
}
.regs__cell--empty {
  color: var(--text-subtle);
}
.regs__actions {
  white-space: nowrap;
}
.regs__actions > * + * {
  margin-left: var(--space-1);
}

/* Телефон и планшет: каждая заявка — карточка, подписи столбцов — перед значениями. */
@media (max-width: 1179px) {
  .regs__scroll {
    overflow: visible;
    border: 0;
    border-radius: 0;
    background: transparent;
  }
  .regs__table,
  .regs__table tbody {
    display: block;
  }
  .regs__table thead {
    display: none;
  }
  .regs__table tbody {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .regs__table tbody tr {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
    padding: var(--space-3);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    background: var(--surface);
  }
  .regs__table tbody tr > * {
    display: flex;
    gap: var(--space-3);
    padding: 0;
    border: 0;
  }
  .regs__table tbody tr + tr > * {
    border-top: 0;
  }
  .regs__table td[data-label]::before {
    content: attr(data-label);
    flex: none;
    width: 6.5rem;
    color: var(--text-muted);
  }
  .regs__name {
    font-size: var(--text-base);
  }
  .regs__comment {
    min-width: 0;
    max-width: none;
  }
  .regs__status {
    white-space: normal;
  }
  .regs__table .regs__name {
    flex-direction: column;
    gap: 0;
  }
  .regs__cell--empty {
    display: none !important;
  }
  .regs__actions {
    flex-wrap: wrap;
    gap: var(--space-2) !important;
    margin-top: var(--space-2);
    white-space: normal;
  }
  .regs__actions > * + * {
    margin-left: 0;
  }
}
</style>
