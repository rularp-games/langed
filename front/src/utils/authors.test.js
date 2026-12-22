// Тесты разбора «Авторов текстом»: npm test (node:test, без сборки).
// Строки взяты из импортированных игр (dev-стенд), имена и ссылки — как есть.
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import {
  findEditionHosts,
  gameAuthorsShort,
  groupEditions,
  hasConventionHosts,
  isSamePlace,
  mergeAuthors,
  parseAuthorsText,
  parsePerson,
  shortNames,
  truncateWords,
} from './authors.js'

const SUN =
  'Авторы: Леонид Мохов (https://vk.com/id14725471)\n' +
  'Ведущие на Кабинетко-Уикенде: Леонид Мохов (https://vk.com/id14725471) (КУ-14, 2026); ' +
  'Леонид Мохов (https://vk.com/id14725471) (КУ-4, 2018)'

const names = (people) => people.map((person) => person.name)

describe('parsePerson', () => {
  it('имя со ссылкой в скобках', () => {
    assert.deepEqual(parsePerson('Леонид Мохов (https://vk.com/id14725471)'), {
      name: 'Леонид Мохов',
      href: 'https://vk.com/id14725471',
    })
  })

  it('ник со ссылкой внутри скобок', () => {
    assert.deepEqual(parsePerson('Алла Лебедева (Фалька (https://vk.com/id13084418))'), {
      name: 'Алла Лебедева (Фалька)',
      href: 'https://vk.com/id13084418',
    })
  })

  it('ссылка через тире и без схемы', () => {
    assert.deepEqual(parsePerson('Румата - https://vk.com/irumata'), { name: 'Румата', href: 'https://vk.com/irumata' })
    assert.deepEqual(parsePerson('Анна vk.com/anna'), { name: 'Анна', href: 'https://vk.com/anna' })
  })

  it('имя без ссылки', () => {
    assert.deepEqual(parsePerson('Наташа Дмитричева (Фрейя)'), { name: 'Наташа Дмитричева (Фрейя)', href: null })
  })

  it('фраза, роль с двоеточием или две ссылки — не имя', () => {
    assert.equal(parsePerson('Звуковое сопровождение записал Роман "Gernsback" Льоренте Касас'), null)
    assert.equal(parsePerson('Проводит игру: Екатерина Маркус'), null)
    assert.equal(parsePerson('Керигаль (https://vk.com/id1) и Нэсса (https://vk.com/id2)'), null)
  })

  it('название группы в кавычках — одно слово', () => {
    assert.deepEqual(parsePerson('МГ "17 писем на другой конец радуги"'), {
      name: 'МГ "17 писем на другой конец радуги"',
      href: null,
    })
  })
})

describe('parseAuthorsText', () => {
  it('авторы и ведущие по выпускам', () => {
    const parsed = parseAuthorsText(SUN)
    assert.deepEqual(parsed.authors, [{ name: 'Леонид Мохов', href: 'https://vk.com/id14725471' }])
    assert.equal(parsed.authorsText, '')
    assert.equal(parsed.rest, '')
    assert.equal(parsed.hosts.length, 1)
    const [group] = parsed.hosts
    assert.equal(group.title, 'Ведущие на Кабинетко-Уикенде')
    assert.equal(group.place, 'Кабинетко-Уикенде')
    assert.deepEqual(
      group.editions.map(({ label, code, year }) => ({ label, code, year })),
      [
        { label: 'КУ-14, 2026', code: 'КУ-14', year: 2026 },
        { label: 'КУ-4, 2018', code: 'КУ-4', year: 2018 },
      ],
    )
  })

  it('выпуски с одними и теми же ведущими склеиваются', () => {
    const rows = groupEditions(parseAuthorsText(SUN).hosts[0].editions)
    assert.equal(rows.length, 1)
    assert.deepEqual(rows[0].labels, ['КУ-14, 2026', 'КУ-4, 2018'])
    assert.deepEqual(names(rows[0].people), ['Леонид Мохов'])
  })

  it('несколько ведущих одного выпуска: через запятую, «и», «/»', () => {
    const parsed = parseAuthorsText(
      'Ведущие на Кабинетко-Уикенде: Лота (https://vk.com/id218476876), Мари (https://vk.com/id7775353) (КУ-8, 2020); ' +
        'Керигаль (https://vk.com/id1926977) и Соль (https://vk.com/id1802805) (КУ-4, 2018); ' +
        'Керигаль (https://vk.com/id1926977)/ Коло (https://vk.com/id9368519) (КУ-12, 2024)',
    )
    const editions = parsed.hosts[0].editions
    assert.deepEqual(names(editions[0].people), ['Лота', 'Мари'])
    assert.deepEqual(names(editions[1].people), ['Керигаль', 'Соль'])
    assert.deepEqual(names(editions[2].people), ['Керигаль', 'Коло'])
  })

  it('повторы в авторах убираются, ссылка берётся из любого упоминания', () => {
    const parsed = parseAuthorsText('Авторы: Анна; анна (https://vk.com/anna); Иван (https://vk.ru/ivan), Ваня (vk.com/ivan)')
    assert.deepEqual(parsed.authors, [
      { name: 'Анна', href: 'https://vk.com/anna' },
      { name: 'Иван', href: 'https://vk.ru/ivan' },
    ])
  })

  it('«А и Б» без ссылок — одна подпись', () => {
    const parsed = parseAuthorsText('Авторы: Мартовицкие Алёна и Пётр, Голов Юрий')
    assert.deepEqual(names(parsed.authors), ['Мартовицкие Алёна и Пётр', 'Голов Юрий'])
  })

  it('строка авторов не по формату остаётся текстом, ведущие разбираются', () => {
    const line = 'Юрий Некрасов; Скрипт: Анатолий Казаков (https://vk.com/id1832783), Евгения Бурова'
    const parsed = parseAuthorsText(`Авторы: ${line}\nВедущие на Кабинетко-Уикенде: Коло (https://vk.com/id9368519) (КУ-3, 2017)`)
    assert.deepEqual(parsed.authors, [])
    assert.equal(parsed.authorsText, line)
    assert.equal(parsed.hosts[0].editions[0].label, 'КУ-3, 2017')
  })

  it('ведущие без выпуска в скобках — свободный текст', () => {
    const parsed = parseAuthorsText('Ведущие на Ролеконе: Анна (https://vk.com/anna)')
    assert.deepEqual(parsed.hosts, [])
    assert.equal(parsed.rest, 'Ведущие на Ролеконе: Анна (https://vk.com/anna)')
  })

  it('текст без заголовков целиком остаётся как есть', () => {
    const text = 'Анна (vk.com/anna), Иван\nспасибо тестерам'
    assert.deepEqual(parseAuthorsText(text), { authors: [], authorsText: '', hosts: [], rest: text })
  })

  it('пустое значение', () => {
    assert.deepEqual(parseAuthorsText(''), { authors: [], authorsText: '', hosts: [], rest: '' })
    assert.deepEqual(parseAuthorsText(null), { authors: [], authorsText: '', hosts: [], rest: '' })
  })
})

describe('ведущие проведения', () => {
  it('название конвента в предложном падеже', () => {
    assert.ok(isSamePlace('Кабинетко-Уикенде', 'Кабинетко-Уикенд'))
    assert.ok(isSamePlace('Мистерии', 'Мистерия'))
    assert.ok(!isSamePlace('Кабинетко-Уикенде', 'Кабинетка'))
    assert.ok(!isSamePlace('Ролеконе', 'Зиланткон'))
  })

  it('выпуск находится по конвенту и году', () => {
    const parsed = parseAuthorsText(SUN)
    assert.ok(hasConventionHosts(parsed, 'Кабинетко-Уикенд'))
    assert.ok(!hasConventionHosts(parsed, 'Зиланткон'))
    assert.deepEqual(findEditionHosts(parsed, { conventionName: 'Кабинетко-Уикенд', year: 2026 }), {
      label: 'КУ-14, 2026',
      people: [{ name: 'Леонид Мохов', href: 'https://vk.com/id14725471' }],
    })
    assert.equal(findEditionHosts(parsed, { conventionName: 'Кабинетко-Уикенд', year: 2025 }), null)
    assert.equal(findEditionHosts(parsed, { conventionName: 'Зиланткон', year: 2026 }), null)
  })

  it('два выпуска одного года — не угадываем', () => {
    const parsed = parseAuthorsText('Ведущие на Кабинетко-Уикенде: Анна (КУ-3, 2017); Иван (КУ-2, 2017)')
    assert.equal(findEditionHosts(parsed, { conventionName: 'Кабинетко-Уикенд', year: 2017 }), null)
  })
})

describe('подпись на карточке', () => {
  it('обрезка по границе слова', () => {
    assert.equal(truncateWords('Анна Смирнова, Иван Петров', 20), 'Анна Смирнова, Иван…')
    assert.equal(truncateWords('Коротко', 20), 'Коротко')
  })

  it('имена с «и ещё N»', () => {
    assert.equal(shortNames(['Анна', 'Иван']), 'Анна, Иван')
    assert.equal(shortNames(['Анна Смирнова', 'Иван Петров', 'Мария Иванова'], 30), 'Анна Смирнова и ещё 2')
  })

  it('пользователи-авторы важнее текста', () => {
    assert.equal(gameAuthorsShort({ creators: [{ displayName: 'Виктор Рейт' }], authorsText: SUN }), 'Виктор Рейт')
  })

  it('только авторы, без ведущих и ссылок', () => {
    assert.equal(gameAuthorsShort({ creators: [], authorsText: SUN }), 'Леонид Мохов')
    assert.equal(
      gameAuthorsShort({ creators: [], authorsText: 'Ведущие на Кабинетко-Уикенде: Анна (https://vk.com/a) (КУ-5, 2018)' }),
      '',
    )
  })

  it('текст не по формату — без ссылок', () => {
    assert.equal(gameAuthorsShort({ creators: [], authorsText: 'Анна (vk.com/anna)\nИван' }), 'Анна, Иван')
  })
})

it('mergeAuthors: привязанный автор показывается один раз и сохраняет ссылку', () => {
  const merged = mergeAuthors(
    [{ id: 1, displayName: 'Алёна Ким' }, { id: 2, displayName: 'Пётр' }],
    [{ name: 'Алена  Ким', href: 'https://vk.com/id1' }, { name: 'Иван', href: null }],
  )
  assert.deepEqual(merged, {
    creators: [{ id: 1, displayName: 'Алёна Ким', href: 'https://vk.com/id1' }, { id: 2, displayName: 'Пётр', href: '' }],
    authors: [{ name: 'Иван', href: null }],
  })
})
