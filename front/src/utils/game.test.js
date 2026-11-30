// Тесты подписей каталога игр: npm test (node:test, без сборки).
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { catalogCountLabel } from './game.js'

describe('catalogCountLabel', () => {
  it('без фильтра по типу — число игр', () => {
    assert.equal(catalogCountLabel(351, 'all', null), '351 игра')
    assert.equal(catalogCountLabel(352, 'all'), '352 игры')
    assert.equal(catalogCountLabel(0, ''), '0 игр')
  })

  it('с фильтром — число по типу из всех', () => {
    assert.equal(catalogCountLabel(279, 'larp', 351), '279 КРИ из 351')
    assert.equal(catalogCountLabel(12, 'ttrpg', 351), '12 НРИ из 351')
    assert.equal(catalogCountLabel(1, 'other', 351), '1 другая игра из 351')
    assert.equal(catalogCountLabel(3, 'other', 351), '3 другие игры из 351')
    assert.equal(catalogCountLabel(11, 'other', 351), '11 других игр из 351')
  })

  it('без общего числа — только число по типу', () => {
    assert.equal(catalogCountLabel(279, 'larp', null), '279 КРИ')
  })
})
