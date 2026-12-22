import assert from 'node:assert/strict'
import { test } from 'node:test'
import { looksLikeVk } from './vk.js'

test('looksLikeVk отличает ссылку и ID от имени', () => {
  for (const text of ['123456', 'id123456', 'vk.com/id1', 'https://vk.ru/durov', ' https://m.vk.com/id1 ']) {
    assert.equal(looksLikeVk(text), true, text)
  }
  for (const text of ['', null, 'Анна', 'Анна Смирнова', 'https://example.com/id1', 'id1 Анна']) {
    assert.equal(looksLikeVk(text), false, String(text))
  }
})
