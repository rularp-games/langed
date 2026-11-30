// Тесты разбора ссылок конвента: npm test (node:test, без сборки).
// Ссылки — как у Кабинетко-Уикенда на dev-стенде.
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { externalRegistrationLink } from './links.js'

const link = (id, title, url = `https://example.org/${id}`) => ({ id, url, title, displayTitle: title || 'Сайт' })

describe('externalRegistrationLink', () => {
  it('находит ссылку на приём заявок по подписи', () => {
    const base = link(21, 'База заявок', 'https://ky.volk-nn.ru')
    const links = [link(22, 'Чат участников'), link(1, ''), base]
    assert.equal(externalRegistrationLink(links), base)
  })

  it('узнаёт регистрацию, анкету и запись', () => {
    for (const title of ['Регистрация', 'Анкета участника', 'Записаться на конвент', 'ЗАЯВКИ']) {
      assert.ok(externalRegistrationLink([link(1, title)]), title)
    }
  })

  it('не смотрит на тип и адрес ссылки без подписи', () => {
    assert.equal(externalRegistrationLink([link(1, '', 'https://example.org/registration')]), null)
    assert.equal(externalRegistrationLink([link(2, 'Сайт'), link(3, 'Чат участников')]), null)
  })

  it('терпит пустой список', () => {
    assert.equal(externalRegistrationLink(undefined), null)
    assert.equal(externalRegistrationLink([]), null)
  })
})
