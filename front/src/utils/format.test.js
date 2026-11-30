// Тесты форматирования: npm test (node:test, без сборки).
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { withUrlScheme } from './format.js'

describe('withUrlScheme', () => {
  it('адрес без схемы дополняется https://', () => {
    assert.equal(withUrlScheme('vk.com/test'), 'https://vk.com/test')
    assert.equal(withUrlScheme('  t.me/channel '), 'https://t.me/channel')
    assert.equal(withUrlScheme('//example.com/a'), 'https://example.com/a')
  })

  it('адрес со схемой и пустое значение не меняются', () => {
    assert.equal(withUrlScheme('http://example.com'), 'http://example.com')
    assert.equal(withUrlScheme('HTTPS://Example.com'), 'HTTPS://Example.com')
    assert.equal(withUrlScheme('mailto:org@example.com'), 'mailto:org@example.com')
    assert.equal(withUrlScheme('   '), '')
    assert.equal(withUrlScheme(null), '')
  })
})
