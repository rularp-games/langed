/**
 * Разбор поля «Авторы текстом» (Game.authorsText). Импорт из ВКонтакте пишет его так:
 *
 *   Авторы: Имя (https://vk.com/id1), Имя2
 *   Ведущие на Кабинетко-Уикенде: Имя (https://vk.com/id1) (КУ-14, 2026); Имя3 (…) (КУ-13, 2025)
 *
 * Поле при этом можно править руками, поэтому разбор осторожный: строка, которая не похожа
 * на этот формат, целиком остаётся свободным текстом (выводится со ссылками и переносами строк).
 * Модуль без зависимостей от Vue и алиасов — его проверяют тесты на node:test.
 */
import { textSegments } from './game.js'

/** Имя длиннее этого числа слов — скорее фраза («Звуковое сопровождение записал …»), чем имя. */
const MAX_NAME_WORDS = 6
/** Подпись с авторами на карточке игры не длиннее этого числа символов. */
const SHORT_LINE_LIMIT = 60

const HEAD_RE = /^\s*(Авторы?|Ведущие(?:\s+на\s+(.+?))?)\s*:\s*(.*)$/i
// Выпуск конвента в конце записи: «(КУ-14, 2026)».
const EDITION_RE = /\(([^()]*?\b((?:19|20)\d{2}))\)\s*$/

/**
 * Делит строку по разделителям верхнего уровня — вне скобок и кавычек.
 * @param {string} text
 * @param {RegExp} separator  разделитель, проверяемый с текущей позиции (с флагом y)
 */
function splitTopLevel(text, separator) {
  const parts = []
  let depth = 0
  let quote = false
  let start = 0
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i]
    if (char === '(' || char === '«') depth += 1
    else if ((char === ')' || char === '»') && depth > 0) depth -= 1
    else if (char === '"') quote = !quote
    else if (!depth && !quote) {
      separator.lastIndex = i
      const match = separator.exec(text)
      if (match) {
        parts.push(text.slice(start, i))
        start = i + match[0].length
        i = start - 1
      }
    }
  }
  parts.push(text.slice(start))
  return parts.map((part) => part.trim()).filter(Boolean)
}

// Запятая, точка с запятой или одиночная «/» с пробелом хотя бы с одной стороны
// (в адресах «/» без пробелов, к тому же они в скобках; «//» — это не список, а перевод имени).
const LIST_SEPARATOR = /\s*[,;]\s*|\s*(?<!\/)\/(?!\/)\s+|\s+(?<!\/)\/(?!\/)\s*/y
const AND_SEPARATOR = /\s+и\s+/y
const ENTRY_SEPARATOR = /\s*;\s*/y

/** Ключ для сравнения имён: регистр, «ё» и пробелы не важны. */
const nameKey = (name) => name.toLowerCase().replace(/ё/g, 'е').replace(/\s+/g, ' ').trim()

/** Ключ для сравнения ссылок: vk.com и vk.ru, http и https, слэш в конце — одно и то же. */
const hrefKey = (href) =>
  href
    .toLowerCase()
    .replace(/^https?:\/\/(?:www\.|m\.)?/, '')
    .replace(/^vk\.ru\//, 'vk.com/')
    .replace(/\/+$/, '')

/**
 * Текст без ссылок одной строкой: «Анна (https://vk.com/a), Иван» → «Анна, Иван».
 * Переносы строк становятся запятыми; пустые скобки, оставшиеся от ссылок, и лишние пробелы убираются.
 * @param {string|object[]} value  текст или его сегменты (textSegments)
 */
export function plainText(value) {
  const segments = typeof value === 'string' ? textSegments(value) : value
  return segments
    .filter((segment) => segment.type === 'text')
    .map((segment) => segment.text)
    .join('')
    .replace(/\s*\n\s*/g, ', ')
    .replace(/\s+/g, ' ')
    .replace(/\(\s+/g, '(')
    .replace(/\s+\)/g, ')')
    .replace(/\s*\(\)/g, '')
    .replace(/\s+([,;])/g, '$1')
    .replace(/^[\s.,:;—–-]+|[\s,:;—–-]+$/g, '')
}

/**
 * Один человек из записи: «Имя (https://vk.com/id1)», «Имя - vk.com/x», «Имя (Ник)».
 * @returns {{name: string, href: string|null}|null} null — запись не похожа на имя
 */
export function parsePerson(text) {
  const segments = textSegments(text)
  const links = segments.filter((segment) => segment.type === 'link')
  if (links.length > 1) return null
  const name = plainText(segments)
  // Название в кавычках («МГ "Дети Ананси"») считается за одно слово.
  const words = name.replace(/«[^»]*»|"[^"]*"/g, 'Q').split(' ')
  if (name.includes(':') || words.length > MAX_NAME_WORDS) return null
  const href = links[0]?.href ?? null
  if (!name) return href ? { name: links[0].text, href } : null
  return { name, href }
}

/**
 * Список людей через запятую или точку с запятой; «А (ссылка) и Б (ссылка)» — тоже двое.
 * «Мартовицкие Алёна и Пётр» без ссылок не делится: это одна подпись.
 * @returns {{name, href}[]|null} null — хотя бы одна часть не похожа на имя
 */
function parsePeople(text) {
  const people = []
  for (const chunk of splitTopLevel(text, LIST_SEPARATOR)) {
    const parts = textSegments(chunk).some((segment) => segment.type === 'link')
      ? splitTopLevel(chunk, AND_SEPARATOR)
      : [chunk]
    for (const part of parts) {
      const person = parsePerson(part)
      if (!person) return null
      people.push(person)
    }
  }
  return people.length ? people : null
}

/** Тот же человек: совпадает ссылка или имя. */
const samePerson = (a, b) =>
  (a.href && b.href && hrefKey(a.href) === hrefKey(b.href)) || nameKey(a.name) === nameKey(b.name)

/** Убирает повторы, сохраняя порядок; у повтора без ссылки берётся ссылка из другого упоминания. */
export function uniquePeople(people) {
  const result = []
  for (const person of people) {
    const existing = result.find((other) => samePerson(other, person))
    if (!existing) result.push({ ...person })
    else if (!existing.href && person.href) existing.href = person.href
  }
  return result
}

/**
 * Авторы-пользователи и авторы текстом без повторов: одно имя показывается один раз, а ссылка
 * из текста переходит к пользователю.
 * @returns {{creators: object[], authors: {name, href}[]}}
 */
export function mergeAuthors(creators, authors) {
  const byName = new Map(authors.map((author) => [nameKey(author.name), author]))
  const names = new Set(creators.map((creator) => nameKey(creator.displayName)))
  return {
    creators: creators.map((creator) => ({ ...creator, href: byName.get(nameKey(creator.displayName))?.href ?? '' })),
    authors: authors.filter((author) => !names.has(nameKey(author.name))),
  }
}

/** Ключ состава людей — чтобы склеить выпуски с одними и теми же ведущими. */
const peopleKey = (people) =>
  people
    .map((person) => (person.href ? hrefKey(person.href) : nameKey(person.name)))
    .sort()
    .join('|')

/**
 * Строка ведущих: «Имя (ссылка) (КУ-14, 2026); Имя2 (ссылка) (КУ-13, 2025)».
 * @returns {{label, code, year, people}[]|null} выпуски в исходном порядке; null — формат не совпал
 */
function parseEditions(text) {
  const editions = []
  for (const entry of splitTopLevel(text, ENTRY_SEPARATOR)) {
    const match = entry.match(EDITION_RE)
    if (!match) return null
    const people = parsePeople(entry.slice(0, match.index))
    if (!people) return null
    const label = match[1].replace(/\s+/g, ' ').trim()
    const existing = editions.find((edition) => edition.label === label)
    if (existing) {
      existing.people = uniquePeople([...existing.people, ...people])
    } else {
      editions.push({
        label,
        code: label.replace(/[\s,]*(?:19|20)\d{2}$/, ''),
        year: Number(match[2]),
        people: uniquePeople(people),
      })
    }
  }
  return editions.length ? editions : null
}

/**
 * Разбор поля «Авторы текстом».
 * @param {string} text
 * @returns {{
 *   authors: {name: string, href: string|null}[],
 *   authorsText: string,
 *   hosts: {title: string, place: string, editions: {label, code, year, people}[]}[],
 *   rest: string,
 * }}
 *   authors     — люди из строки «Авторы:», без повторов;
 *   authorsText — та же строка, если разобрать её на имена не вышло (показывается как текст);
 *   hosts       — строки «Ведущие на …:» по выпускам конвента;
 *   rest        — всё остальное, свободным текстом.
 */
export function parseAuthorsText(text) {
  const result = { authors: [], authorsText: '', hosts: [], rest: '' }
  const rest = []
  for (const line of String(text ?? '').split(/\r?\n/)) {
    const match = line.match(HEAD_RE)
    if (!match || !match[3].trim()) {
      rest.push(line)
      continue
    }
    const [, head, place, body] = match
    if (/^автор/i.test(head)) {
      const people = parsePeople(body)
      if (people) result.authors = uniquePeople([...result.authors, ...people])
      else result.authorsText = [result.authorsText, body.trim()].filter(Boolean).join('\n')
      continue
    }
    const editions = parseEditions(body)
    if (!editions) {
      rest.push(line)
      continue
    }
    const title = place ? `Ведущие на ${place.trim()}` : 'Ведущие'
    const group = result.hosts.find((item) => item.title === title)
    if (group) group.editions.push(...editions)
    else result.hosts.push({ title, place: place?.trim() ?? '', editions })
  }
  result.rest = rest.join('\n').trim()
  return result
}

/**
 * Выпуски с одинаковым составом ведущих — одной строкой: [{labels: ['КУ-14, 2026', 'КУ-4, 2018'], people}].
 * Порядок — по первому упоминанию.
 */
export function groupEditions(editions) {
  const rows = []
  for (const edition of editions) {
    const key = peopleKey(edition.people)
    const row = rows.find((item) => item.key === key)
    if (row) row.labels.push(edition.label)
    else rows.push({ key, labels: [edition.label], people: edition.people })
  }
  return rows.map(({ labels, people }) => ({ labels, people }))
}

/** Буквы и цифры названия в нижнем регистре: «Кабинетко-Уикенд» → «кабинеткоуикенд». */
const placeKey = (value) =>
  String(value ?? '')
    .toLowerCase()
    .replace(/ё/g, 'е')
    .replace(/[^\p{L}\p{N}]/gu, '')

/**
 * Совпадает ли место из строки ведущих с названием конвента. В строке оно в предложном падеже
 * («на Кабинетко-Уикенде», «на Мистерии»), поэтому окончание (до двух букв) не учитывается.
 */
export function isSamePlace(place, conventionName) {
  const a = placeKey(place)
  const b = placeKey(conventionName)
  if (a.length < 4 || b.length < 4) return false
  let common = 0
  while (common < a.length && common < b.length && a[common] === b[common]) common += 1
  return common >= Math.max(a.length, b.length) - 2
}

/** Есть ли в тексте ведущие на этом конвенте (любого выпуска). */
export function hasConventionHosts(parsed, conventionName) {
  return parsed.hosts.some((group) => isSamePlace(group.place, conventionName))
}

/**
 * Ведущие конкретного проведения: конвент совпадает по названию, а выпуск — по году,
 * причём выпуск этого года у игры ровно один (иначе — весенний и осенний — не угадываем).
 * @param {object} parsed  результат parseAuthorsText
 * @param {{conventionName: string, year: number}} where
 * @returns {{label: string, people: {name, href}[]}|null}
 */
export function findEditionHosts(parsed, { conventionName, year }) {
  if (!conventionName || !year) return null
  const editions = parsed.hosts
    .filter((group) => isSamePlace(group.place, conventionName))
    .flatMap((group) => group.editions)
    .filter((edition) => edition.year === year)
  if (editions.length !== 1) return null
  return { label: editions[0].label, people: editions[0].people }
}

/**
 * Обрезает строку по границе слова: «Анна Смирнова, Иван Петров» (limit 20) → «Анна Смирнова, Иван…».
 */
export function truncateWords(text, limit) {
  const value = String(text ?? '').trim()
  if (value.length <= limit) return value
  const cut = value.slice(0, limit + 1)
  const space = cut.lastIndexOf(' ')
  const head = space > limit / 2 ? cut.slice(0, space) : value.slice(0, limit)
  return `${head.replace(/[\s.,:;—–-]+$/, '')}…`
}

/** Имена через запятую, не длиннее limit: «Анна, Иван и ещё 2». */
export function shortNames(names, limit = SHORT_LINE_LIMIT) {
  const list = names.filter(Boolean)
  if (!list.length) return ''
  const suffix = (count) => (count < list.length ? ` и ещё ${list.length - count}` : '')
  const line = (count) => list.slice(0, count).join(', ') + suffix(count)
  let shown = 1
  while (shown < list.length && line(shown + 1).length <= limit) shown += 1
  // Даже первое имя не помещается — обрезаем его по слову, оставляя место для «и ещё N».
  if (shown === 1 && line(1).length > limit) return truncateWords(list[0], limit - suffix(1).length) + suffix(1)
  return line(shown)
}

/**
 * Подпись с авторами для карточки игры: пользователи-авторы, а если их нет — имена из строки
 * «Авторы:». Ведущие конвентов авторами не считаются. Текст без формата — целиком, без ссылок.
 */
export function gameAuthorsShort(game) {
  const creators = (game.creators ?? []).map((creator) => creator.displayName)
  if (creators.length) return shortNames(creators)
  const parsed = parseAuthorsText(game.authorsText)
  if (parsed.authors.length) return shortNames(parsed.authors.map((person) => person.name))
  if (parsed.authorsText) return truncateWords(plainText(parsed.authorsText), SHORT_LINE_LIMIT)
  if (!parsed.hosts.length && parsed.rest) return truncateWords(plainText(parsed.rest), SHORT_LINE_LIMIT)
  return ''
}
