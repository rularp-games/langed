import assert from 'node:assert/strict'
import { test } from 'node:test'
import { contactHref } from './contact.js'

test('contactHref: ссылка по виду контакта', () => {
  const cases = {
    'https://vk.com/anna': 'https://vk.com/anna',
    'vk.com/id1': 'https://vk.com/id1',
    ' t.me/anna ': 'https://t.me/anna',
    '@anna_k': 'https://t.me/anna_k',
    'anna@example.com': 'mailto:anna@example.com',
    '+7 (912) 345-67-89': 'tel:+79123456789',
  }
  for (const [text, href] of Object.entries(cases)) assert.equal(contactHref(text), href, text)
})

test('contactHref: остальное — просто текст', () => {
  for (const text of ['', null, 'спросите у Пети', 'javascript:alert(1)', 'data:text/html,x', '@a', '123', 'vk.com/a b']) {
    assert.equal(contactHref(text), null, String(text))
  }
})
