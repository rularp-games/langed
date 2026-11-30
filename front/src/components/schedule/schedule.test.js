// Тесты пересечений в расписании: npm test (node:test, без сборки).
import { describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { draftConflicts, findConflicts } from './schedule.js'

const museum = { id: 32, name: 'Музей' }
const hall = { id: 37, name: 'Белый зал' }
const anna = { id: 1, displayName: 'Анна' }
const boris = { id: 2, displayName: 'Борис' }

const run = (id, dateLocal, { duration = 180, rooms = [], masters = [], name = `Игра ${id}` } = {}) => ({
  id,
  dateLocal,
  duration,
  rooms,
  masters,
  game: { name },
})

const schedule = [
  run(1, '2026-11-21T10:00:00', { rooms: [museum], masters: [anna], name: 'Солнышко' }),
  run(2, '2026-11-21T14:00:00', { rooms: [hall], masters: [boris], name: 'Дом' }),
  run(3, '2026-11-21T22:00:00', { rooms: [hall], masters: [anna], name: 'Ночь' }),
]

describe('findConflicts', () => {
  it('находит прогоны в общем помещении в одно время', () => {
    const conflicts = findConflicts([...schedule, run(4, '2026-11-21T12:00:00', { rooms: [museum, hall] })])
    assert.deepEqual([...conflicts.keys()].sort(), [1, 2, 4])
    assert.deepEqual(
      conflicts.get(4).map((item) => [item.room.name, item.run.id]),
      [
        ['Музей', 1],
        ['Белый зал', 2],
      ],
    )
  })

  it('не считает пересечением стык по времени', () => {
    assert.equal(findConflicts([...schedule, run(4, '2026-11-21T13:00:00', { rooms: [museum] })]).size, 0)
  })
})

describe('draftConflicts', () => {
  it('предупреждает о занятом помещении и о мастере, который ведёт другую игру', () => {
    const draft = run(-1, '2026-11-21T12:00:00', { rooms: [museum], masters: [boris] })
    const { rooms, masters } = draftConflicts(schedule, draft)
    assert.deepEqual(
      rooms.map((item) => [item.room.name, item.run.game.name]),
      [['Музей', 'Солнышко']],
    )
    assert.deepEqual(
      masters.map((item) => [item.master.displayName, item.run.game.name]),
      [['Борис', 'Дом']],
    )
  })

  it('учитывает прогоны, переходящие через полночь', () => {
    const draft = run(-1, '2026-11-22T00:30:00', { duration: 60, masters: [anna] })
    assert.deepEqual(
      draftConflicts(schedule, draft).masters.map((item) => item.run.id),
      [3],
    )
  })

  it('при изменении прогона не сравнивает его с самим собой', () => {
    const { rooms, masters } = draftConflicts(schedule, { ...schedule[0] })
    assert.deepEqual(rooms, [])
    assert.deepEqual(masters, [])
  })

  it('без мастеров и помещений пересечений нет', () => {
    assert.deepEqual(draftConflicts(schedule, run(-1, '2026-11-21T10:00:00')), { rooms: [], masters: [] })
  })
})
