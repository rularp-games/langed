import { isDatePast, isPast } from './datetime'
import { plural } from './format'

/**
 * Статусы заявок (на прогон и на проведение конвента): tone для AppBadge, label — нейтральная
 * подпись (для списков заявок), mine — подпись для самого участника.
 */
export const REGISTRATION_STATUSES = {
  pending: { tone: 'warning', label: 'Ожидает подтверждения', mine: 'Заявка на рассмотрении' },
  confirmed: { tone: 'success', label: 'Подтверждена', mine: 'Вы участвуете' },
  waitlist: { tone: 'info', label: 'Лист ожидания', mine: 'Вы в листе ожидания' },
  rejected: { tone: 'danger', label: 'Отклонена', mine: 'Заявка отклонена' },
  cancelled: { tone: 'neutral', label: 'Отменена', mine: 'Заявка отменена' },
}

export function registrationStatusMeta(status) {
  return REGISTRATION_STATUSES[status] ?? { tone: 'neutral', label: status || '', mine: status || '' }
}

/** Варианты предпочтения роли при записи на прогон. */
export const ROLE_PREFERENCES = [
  { value: 'any', label: 'Любая' },
  { value: 'female', label: 'Женская' },
  { value: 'male', label: 'Мужская' },
]

/**
 * Состояние записи на прогон: {key: cancelled|past|closed|full|open, tone, label, canRegister}.
 * При full записаться можно — заявка попадёт в лист ожидания.
 */
export function runAvailability(run) {
  if (run.cancelledAt) return { key: 'cancelled', tone: 'danger', label: 'Отменён', canRegister: false }
  if (isPast(run.date)) return { key: 'past', tone: 'neutral', label: 'Прошёл', canRegister: false }
  if (!run.registrationOpen) return { key: 'closed', tone: 'neutral', label: 'Запись закрыта', canRegister: false }
  if (run.isFull) return { key: 'full', tone: 'warning', label: 'Мест нет', canRegister: true }
  return { key: 'open', tone: 'success', label: 'Запись открыта', canRegister: true }
}

/**
 * «Подтверждено 3 из 10 · на рассмотрении 2» либо '' — если лимит неизвестен. Ожидающие заявки
 * тоже держат место, но участие ещё не подтверждено — показываем их отдельно.
 */
export function runSeatsLabel(run) {
  if (!run.effectiveMaxPlayers) return ''
  const waiting = run.registeredCount - run.confirmedCount
  const label = `Подтверждено ${run.confirmedCount} из ${run.effectiveMaxPlayers}`
  return waiting > 0 ? `${label} · на рассмотрении ${waiting}` : label
}

/** Записываться и отвечать на заявки уже незачем: прогон прошёл или отменён. */
export const isRunOver = (availability) => ['past', 'cancelled'].includes(availability.key)

/** «2 заявки ждут ответа» либо '' — для мастеров и организаторов. */
export function pendingLabel(count) {
  if (!count) return ''
  return `${count} ${plural(count, ['заявка ждёт', 'заявки ждут', 'заявок ждут'])} ответа`
}

/** Состояние регистрации на проведение конвента: {key: past|closed|full|open, tone, label, canRegister}. */
export function eventAvailability(event) {
  if (isDatePast(event.dateEnd, { timeZone: event.cityTimezone })) {
    return { key: 'past', tone: 'neutral', label: 'Завершён', canRegister: false }
  }
  if (!event.registrationOpen) {
    return { key: 'closed', tone: 'neutral', label: 'Регистрация закрыта', canRegister: false }
  }
  if (event.isFull) return { key: 'full', tone: 'warning', label: 'Мест нет', canRegister: false }
  return { key: 'open', tone: 'success', label: 'Регистрация открыта', canRegister: true }
}

/** «Осталось 12 мест» либо '' — если проведение без ограничения. */
export function eventSeatsLabel(event) {
  if (event.availableSlots === null || event.availableSlots === undefined) return ''
  const n = event.availableSlots
  return `Осталось ${n} ${plural(n, ['место', 'места', 'мест'])}`
}
