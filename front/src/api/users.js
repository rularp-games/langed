import { api } from './client'
import { normalizeList, normalizePerson } from './normalize'

/** isPending — заведён заранее и ещё не входил. */
const normalizeFound = (raw) => ({ ...normalizePerson(raw), isPending: Boolean(raw.is_pending) })

export const usersApi = {
  /**
   * Поиск пользователей по имени, фамилии, username или VK ID (от 2 символов; только для вошедших).
   * @returns {Promise<Array<{id, username, displayName, email|null, isPending}>>} не более 10; email — только для staff
   */
  async search(query, options) {
    const q = String(query ?? '').trim()
    if (q.length < 2) return []
    return normalizeList(await api.get('/api/users/search/', { ...options, params: { q } }), normalizeFound)
  },

  /**
   * Завести пользователя до его первого входа (только staff). Уже известный VK ID — вернётся
   * существующий пользователь, created: false.
   * @param {{vk: string, firstName: string, lastName: string}} data  vk — ID или ссылка на профиль
   */
  async precreate(data) {
    const raw = await api.post('/api/users/precreate/', {
      vk: data.vk,
      first_name: data.firstName,
      last_name: data.lastName,
    })
    return { ...normalizeFound(raw), created: Boolean(raw.created) }
  },
}
