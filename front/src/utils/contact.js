/**
 * Адрес для перехода по контакту, который человек ввёл сам, либо null — показать просто текстом.
 * Понимает ссылки, vk.com/… и t.me/… без схемы, @ник (Telegram), почту и телефон.
 */
export function contactHref(text) {
  const value = String(text ?? '').trim()
  if (/^https?:\/\/[^\s]+$/i.test(value)) return value
  if (/^(?:www\.|m\.)?(?:vk\.com|vk\.ru|t\.me)\/[\w.+/-]+$/i.test(value)) return `https://${value}`
  if (/^@[a-z]\w{3,31}$/i.test(value)) return `https://t.me/${value.slice(1)}`
  if (/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>"]+$/.test(value)) return `mailto:${value}`
  if (/^\+?[\d\s()-]{7,20}$/.test(value) && value.replace(/\D/g, '').length >= 7) {
    return `tel:${value.replace(/[^\d+]/g, '')}`
  }
  return null
}
