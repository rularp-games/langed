import { ref, watch } from 'vue'

/**
 * Ошибки полей формы, которые не «залипают»: ошибка поля (своя или пришедшая с сервера)
 * исчезает, как только поле меняют, а при уходе из изменённого поля клиентская проверка
 * запускается снова — только для него, нетронутые поля не подсвечиваются.
 *
 *   const { errors, validate, recheck, reset } = useFormErrors(form, {
 *     check: () => ({ name: form.name.trim() ? '' : 'Укажите название' }),
 *     // Ключ ошибки → поля формы (или геттер), от которых она зависит. Без записи ключ
 *     // ошибки совпадает с полем: errors.name ↔ form.name.
 *     fields: { players: ['playersMin', 'playersMax'], city: 'cityId', poster: () => posterFile.value },
 *   })
 *   <form @submit.prevent="submit" @focusout="recheck" @change="recheck">
 *     <FormField :error="errors.name">…</FormField>
 *
 * errors — обычный ref: ошибки сервера по-прежнему записываются в errors.value целиком.
 * Перекрёстная ошибка («от» больше «до», конец раньше начала) снимается при правке любого
 * из связанных полей.
 */
export function useFormErrors(form, { check = () => ({}), fields = {} } = {}) {
  const errors = ref({})
  // Поля, изменённые после последней проверки: их и перепроверяем при уходе из поля.
  const dirty = new Set()

  // Источник изменений → ключи ошибок, которые он затрагивает.
  const affects = new Map()
  const link = (source, errorKey) => {
    if (!affects.has(source)) affects.set(source, new Set())
    affects.get(source).add(errorKey)
  }
  const getters = new Map(Object.keys(form).map((key) => [key, () => form[key]]))
  for (const key of Object.keys(form)) {
    if (!(key in fields)) link(key, key)
  }
  for (const [errorKey, deps] of Object.entries(fields)) {
    if (typeof deps === 'function') {
      const source = `getter:${errorKey}`
      getters.set(source, deps)
      link(source, errorKey)
    } else {
      for (const key of [deps].flat()) link(key, errorKey)
    }
  }

  function clear(keys) {
    if (![...keys].some((key) => errors.value[key])) return
    const next = { ...errors.value }
    for (const key of keys) delete next[key]
    errors.value = next
  }

  // sync: присваивание при загрузке данных и последующий reset() не оставляют «грязных» полей.
  for (const [source, getter] of getters) {
    watch(
      getter,
      () => {
        dirty.add(source)
        clear(affects.get(source) ?? [])
      },
      { deep: true, flush: 'sync' },
    )
  }

  const onlyErrors = (result) => Object.fromEntries(Object.entries(result ?? {}).filter(([, value]) => value))

  /** Полная проверка перед отправкой; true — ошибок нет. */
  function validate() {
    dirty.clear()
    errors.value = onlyErrors(check())
    return Object.keys(errors.value).length === 0
  }

  /** Повторная проверка только тех ошибок, чьи поля изменились с прошлого раза. */
  function recheck() {
    if (!dirty.size) return
    const keys = new Set([...dirty].flatMap((source) => [...(affects.get(source) ?? [])]))
    dirty.clear()
    if (!keys.size) return
    const result = onlyErrors(check())
    const next = { ...errors.value }
    for (const key of keys) {
      if (result[key]) next[key] = result[key]
      else delete next[key]
    }
    errors.value = next
  }

  /** Сбросить ошибки, например после загрузки исходных данных. */
  function reset() {
    dirty.clear()
    errors.value = {}
  }

  return { errors, validate, recheck, reset, clear: (...keys) => clear(keys) }
}
