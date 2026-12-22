import { onBeforeUnmount, onMounted } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useConfirm } from './useConfirm'

/**
 * Не даёт потерять введённое: спрашивает при уходе со страницы с несохранённой формой.
 *   const unsaved = useUnsavedChanges(() => form)
 *   unsaved.reset()    // форма заполнена исходными данными
 *   unsaved.release()  // сохранено — уходим без вопросов
 * @param {() => any} snapshot  данные формы; сравниваются с исходными как JSON
 */
export function useUnsavedChanges(snapshot) {
  const confirm = useConfirm()
  const read = () => JSON.stringify(snapshot())
  let initial = read()
  let released = false

  const dirty = () => !released && read() !== initial

  function reset() {
    initial = read()
    released = false
  }

  function release() {
    released = true
  }

  // Закрытие вкладки и перезагрузка: текст вопроса задаёт браузер.
  function onBeforeUnload(event) {
    if (dirty()) event.preventDefault()
  }
  onMounted(() => window.addEventListener('beforeunload', onBeforeUnload))
  onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))

  onBeforeRouteLeave(async () => {
    if (!dirty()) return true
    return confirm({
      title: 'Уйти без сохранения?',
      message: 'Введённые изменения не сохранятся.',
      confirmText: 'Уйти',
      cancelText: 'Остаться',
      danger: true,
    })
  })

  return { reset, release }
}
