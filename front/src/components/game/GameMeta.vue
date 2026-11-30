<script setup>
import { computed } from 'vue'
import { DEFAULT_GAME_KIND, compositionLine, gameFacts, gameKind } from '@/utils/game'
import AppBadge from '@/components/ui/AppBadge.vue'

/**
 * Краткие параметры игры: тип, возрастной рейтинг, состав.
 * Обычный вид (страница прогона) — тип только у не-КРИ и состав списком; в слот можно добавить
 * свои отметки. Компактный (карточка каталога) — тип всегда, чтобы в режиме «Все» было видно,
 * что это за игра, и состав одной строкой с многоточием.
 */
const props = defineProps({
  /** Игра из gamesApi (см. normalizeGame). */
  game: { type: Object, required: true },
  /** Вид для карточки каталога. */
  compact: { type: Boolean, default: false },
})

const facts = computed(() => (props.compact ? [] : gameFacts(props.game)))
const composition = computed(() => (props.compact ? compositionLine(props.game) : null))
const isDefaultKind = computed(() => !props.game.kind || props.game.kind === DEFAULT_GAME_KIND)
// В обычном виде тип показываем только у не-КРИ: большинство игр каталога — КРИ.
const kind = computed(() => (props.compact || !isDefaultKind.value ? gameKind(props.game.kind) : null))
</script>

<template>
  <div
    v-if="kind || game.ageRating || facts.length || composition || $slots.default"
    class="game-meta"
    :class="{ 'game-meta--compact': compact }"
  >
    <p v-if="composition" class="game-meta__line" :title="composition.full">
      <span aria-hidden="true">{{ composition.short }}</span>
      <span class="visually-hidden">{{ composition.full }}</span>
    </p>
    <AppBadge v-if="kind" :tone="compact && isDefaultKind ? 'neutral' : 'info'" :title="kind.title">
      <span class="visually-hidden">Тип игры:</span>
      {{ kind.label }}
    </AppBadge>
    <AppBadge v-if="game.ageRating" title="Возрастной рейтинг" class="game-meta__age">
      <span class="visually-hidden">Возрастной рейтинг:</span>
      {{ game.ageRating }}
    </AppBadge>
    <dl v-if="facts.length" class="game-meta__facts">
      <div v-for="fact in facts" :key="fact.key">
        <dt>{{ fact.short || fact.label }}</dt>
        <dd>{{ fact.value }}</dd>
      </div>
    </dl>
    <slot />
  </div>
</template>

<style scoped>
.game-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--space-1) var(--space-3);
}
.game-meta--compact {
  gap: var(--space-2) var(--space-1);
}
.game-meta__age {
  font-variant-numeric: tabular-nums;
}
/* Состав в карточке: всегда одна строка, лишнее — под многоточие (полный текст — в подсказке).
   Стоит над отметками, чтобы отметки во всех карточках были внизу на одной линии. */
.game-meta__line {
  flex: 1 1 100%;
  min-width: 0;
  overflow: hidden;
  color: var(--text-muted);
  font-size: var(--text-sm);
  font-variant-numeric: tabular-nums;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.game-meta__facts {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-1) var(--space-4);
  font-size: var(--text-sm);
}
.game-meta__facts div {
  display: flex;
  gap: var(--space-1);
}
.game-meta__facts dt {
  color: var(--text-subtle);
}
.game-meta__facts dd {
  font-weight: 550;
  font-variant-numeric: tabular-nums;
}
</style>
