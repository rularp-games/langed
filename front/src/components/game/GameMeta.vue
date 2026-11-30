<script setup>
import { computed } from 'vue'
import { DEFAULT_GAME_KIND, gameFacts, gameKind } from '@/utils/game'
import AppBadge from '@/components/ui/AppBadge.vue'

/**
 * Краткие параметры игры одной строкой: тип (если не КРИ), возрастной рейтинг, состав.
 * Используется в карточке игры и на странице прогона; в слот можно добавить свои отметки.
 */
const props = defineProps({
  /** Игра из gamesApi (см. normalizeGame). */
  game: { type: Object, required: true },
})

const facts = computed(() => gameFacts(props.game))
// Большинство игр каталога — КРИ: тип показываем только у остальных, чтобы не шуметь.
const kind = computed(() => (props.game.kind && props.game.kind !== DEFAULT_GAME_KIND ? gameKind(props.game.kind) : null))
</script>

<template>
  <div v-if="facts.length || game.ageRating || kind || $slots.default" class="game-meta">
    <AppBadge v-if="kind" tone="info" :title="kind.title">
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
.game-meta__age {
  font-variant-numeric: tabular-nums;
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
