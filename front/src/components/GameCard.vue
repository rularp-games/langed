<script setup>
import { computed } from 'vue'
import { Drama } from '@lucide/vue'
import { gameAuthorsShort } from '@/utils/authors'
import AppCard from './ui/AppCard.vue'
import GameMeta from './game/GameMeta.vue'
import PosterImage from './PosterImage.vue'

const props = defineProps({
  /** Игра из gamesApi (см. normalizeGame). */
  game: { type: Object, required: true },
})

// Только имена авторов, коротко и по границе слова: карточка целиком — ссылка,
// поэтому ссылки из авторов текстом и ведущих конвентов здесь не показываем.
const creators = computed(() => gameAuthorsShort(props.game))
</script>

<template>
  <AppCard as="article" :to="{ name: 'game', params: { id: game.id } }" padding="none" class="game-card">
    <!-- Рамка постера есть всегда: без постера — нейтральная заглушка, чтобы карточки в сетке были одинаковыми. -->
    <PosterImage :src="game.poster" alt="" :placeholder="Drama" class="game-card__poster" />
    <div class="game-card__body">
      <h2 class="game-card__title">{{ game.name }}</h2>
      <p v-if="creators" class="game-card__creators">{{ creators }}</p>
      <p v-if="game.announcementExcerpt" class="game-card__excerpt">{{ game.announcementExcerpt }}</p>
      <GameMeta :game="game" compact class="game-card__meta" />
    </div>
  </AppCard>
</template>

<style scoped>
.game-card {
  display: flex;
  flex-direction: column;
  height: 100%;
}
.game-card__poster {
  aspect-ratio: 16 / 10;
  border-bottom: 1px solid var(--border);
}
.game-card__body {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  flex: 1;
  min-width: 0;
  padding: var(--space-3) var(--space-4) var(--space-4);
}
.game-card__title {
  font-size: var(--text-md);
}
.game-card__creators {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  margin-top: calc(-1 * var(--space-1));
  overflow: hidden;
  color: var(--text-muted);
  font-size: var(--text-sm);
}
.game-card__excerpt {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  overflow: hidden;
  color: var(--text-muted);
  font-size: var(--text-sm);
}
.game-card__meta {
  margin-top: auto;
  padding-top: var(--space-2);
}

/* Телефон: компактная строка — миниатюра слева, текст справа. */
@media (max-width: 519px) {
  .game-card {
    flex-direction: row;
  }
  .game-card__poster {
    flex: none;
    width: 96px;
    aspect-ratio: auto;
    border-bottom: 0;
    border-right: 1px solid var(--border);
  }
  .game-card__body {
    padding: var(--space-3);
  }
  .game-card__excerpt {
    -webkit-line-clamp: 2;
    line-clamp: 2;
  }
}
</style>
