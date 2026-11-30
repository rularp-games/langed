import { formatRange, plural } from './format.js'

/**
 * Типы игры (как в модели Game.kind): value — код в API, label — короткое название для бейджей
 * и фильтров, title — полное название для подсказок, counted — формы для счётчика
 * («1 другая игра», «3 другие игры», «5 других игр»); у аббревиатур формы не нужны.
 */
export const GAME_KINDS = [
  { value: 'larp', label: 'КРИ', title: 'Кабинетная ролевая игра' },
  { value: 'ttrpg', label: 'НРИ', title: 'Настольная ролевая игра' },
  {
    value: 'other',
    label: 'Другое',
    title: 'Другая игра: настольная, карточная, спектакль',
    counted: ['другая игра', 'другие игры', 'других игр'],
  },
]
/** Тип игры по умолчанию — КРИ. */
export const DEFAULT_GAME_KIND = 'larp'

/** Тип игры по коду: { value, label, title }; неизвестный код — тип по умолчанию. */
export function gameKind(value) {
  return GAME_KINDS.find((kind) => kind.value === value) ?? GAME_KINDS[0]
}

/**
 * Счётчик каталога: «351 игра» без фильтра по типу; с фильтром — «279 КРИ из 351»,
 * где 351 — сколько нашлось бы среди всех типов (totalAll; без него — только число по типу).
 */
export function catalogCountLabel(count, kind, totalAll = null) {
  if (!kind || kind === 'all') return `${count} ${plural(count, ['игра', 'игры', 'игр'])}`
  const { label, counted } = gameKind(kind)
  const text = `${count} ${counted ? plural(count, counted) : label}`
  return totalAll === null || totalAll === undefined ? text : `${text} из ${totalAll}`
}

/**
 * Число игроков с подписью: «8–12 игроков», «2–4 игрока», «6 игроков», «от 5 игроков», «до 1 игрока»
 * либо null, если не указано. Склонение — по последнему числу; после «от»/«до» — родительный падеж.
 */
export function playersLabel(min, max) {
  const range = formatRange(min, max)
  if (!range) return null
  const last = Number(range.match(/(\d+)$/)[1])
  const forms = /^(от|до) /.test(range) ? ['игрока', 'игроков', 'игроков'] : ['игрок', 'игрока', 'игроков']
  return `${range} ${plural(last, forms)}`
}

/** Возрастные рейтинги игры (как в модели Game.age_rating); '' — не указан. */
export const AGE_RATINGS = ['0+', '6+', '12+', '13+', '14+', '16+', '18+', '21+']

/**
 * Число или диапазон состава игры: «5–8», «от 5», «до 8», «6», «нет» (0 — таких ролей нет)
 * либо null, если не указано (обе границы null).
 */
export function formatCount(min, max) {
  const lo = min === null || min === undefined || min === '' ? null : Number(min)
  const hi = max === null || max === undefined || max === '' ? null : Number(max)
  if (lo === null && hi === null) return null
  if (lo !== null && hi !== null) {
    if (lo === hi) return lo === 0 ? 'нет' : String(lo)
    return lo === 0 ? `до ${hi}` : `${lo}–${hi}`
  }
  if (lo !== null) return lo === 0 ? null : `от ${lo}`
  return hi === 0 ? 'нет' : `до ${hi}`
}

/**
 * Заполненные параметры игры для карточки и страницы: [{ key, label, value }].
 * Не указанные (null) не попадают в список.
 */
export function gameFacts(game) {
  return [
    { key: 'players', label: 'Игроки', value: formatCount(game.playersMin, game.playersMax) },
    { key: 'female', label: 'Женские роли', short: 'Жен. роли', value: formatCount(game.femaleRolesMin, game.femaleRolesMax) },
    { key: 'male', label: 'Мужские роли', short: 'Муж. роли', value: formatCount(game.maleRolesMin, game.maleRolesMax) },
    { key: 'technicians', label: 'Игротехники', value: Number(game.technicians) > 0 ? String(game.technicians) : null },
  ].filter((fact) => fact.value !== null)
}

// Короткие подписи состава для строки карточки: «Игроки 2–5 · Ж до 3 · М до 3».
const COMPOSITION_SHORT = { players: 'Игроки', female: 'Ж', male: 'М', technicians: 'Тех.' }

/**
 * Состав одной строкой для карточки: { short: 'Игроки 2–5 · Ж до 3', full: 'Игроки: 2–5, женские роли: до 3' }
 * либо null, если ничего не указано. full — для подсказки и экранного диктора.
 */
export function compositionLine(game) {
  const facts = gameFacts(game)
  if (!facts.length) return null
  return {
    short: facts.map((fact) => `${COMPOSITION_SHORT[fact.key]} ${fact.value}`).join(' · '),
    full: facts
      .map((fact, index) => `${index ? fact.label.toLowerCase() : fact.label}: ${fact.value}`)
      .join(', '),
  }
}

// Ссылка в тексте: http(s)://… или адрес без схемы на распространённых площадках.
const LINK_RE = /\bhttps?:\/\/[^\s<>"«»()]+|\b(?:www\.|(?:m\.)?vk\.(?:com|ru)\/|t\.me\/)[^\s<>"«»()]+/gi
// Знаки препинания, которыми обычно заканчивается фраза, а не адрес.
const TRAILING_RE = /[.,;:!?]+$/

/**
 * Разбор свободного текста на сегменты для безопасного вывода без v-html:
 * [{ type: 'text', text }, { type: 'link', text, href }]. href — всегда http(s).
 */
export function textSegments(value) {
  const text = String(value ?? '')
  const segments = []
  let last = 0
  for (const match of text.matchAll(LINK_RE)) {
    const raw = match[0].replace(TRAILING_RE, '')
    if (!raw) continue
    if (match.index > last) segments.push({ type: 'text', text: text.slice(last, match.index) })
    const href = /^https?:\/\//i.test(raw) ? raw : `https://${raw}`
    segments.push({ type: 'link', text: raw.replace(/^https?:\/\//i, '').replace(/\/$/, ''), href })
    last = match.index + raw.length
  }
  if (last < text.length) segments.push({ type: 'text', text: text.slice(last) })
  return segments
}

/** Адрес, который можно поставить в href: только http(s). */
export function safeHref(url) {
  return /^https?:\/\/\S+$/i.test(String(url ?? '').trim()) ? String(url).trim() : null
}
