// Тесты подписей каталога игр: npm test (node:test, без сборки).
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { catalogCountLabel, compositionLine, playersLabel } from './game.js'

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

describe('compositionLine', () => {
  it('состав одной короткой строкой и полностью', () => {
    const game = { playersMin: 2, playersMax: 5, femaleRolesMin: 0, femaleRolesMax: 3, maleRolesMin: null, maleRolesMax: 3 }
    assert.deepEqual(compositionLine(game), {
      short: 'Игроки 2–5 · Ж до 3 · М до 3',
      full: 'Игроки: 2–5, женские роли: до 3, мужские роли: до 3',
    })
  })

  it('игротехники и пропуски', () => {
    assert.deepEqual(compositionLine({ maleRolesMin: 2, maleRolesMax: 2, technicians: 1 }), {
      short: 'М 2 · Тех. 1',
      full: 'Мужские роли: 2, игротехники: 1',
    })
  })

  it('ничего не указано — null', () => {
    assert.equal(compositionLine({ technicians: 0 }), null)
  })
})

describe('playersLabel', () => {
  it('число игроков со склонением', () => {
    assert.equal(playersLabel(8, 12), '8–12 игроков')
    assert.equal(playersLabel(2, 4), '2–4 игрока')
    assert.equal(playersLabel(6, 6), '6 игроков')
    assert.equal(playersLabel(1, 1), '1 игрок')
    assert.equal(playersLabel(5, null), 'от 5 игроков')
    assert.equal(playersLabel(null, 21), 'до 21 игрока')
    assert.equal(playersLabel(null, null), null)
  })
})
