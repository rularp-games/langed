/** Похоже на VK ID или ссылку на профиль, а не на имя человека (точно проверяет сервер). */
export function looksLikeVk(text) {
  return /^(?:(?:https?:\/\/)?(?:www\.|m\.)?vk\.(?:com|ru)\/\S+|(?:id)?\d+)$/i.test(String(text ?? '').trim())
}
