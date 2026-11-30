<script setup>
/**
 * Люди, записанные текстом (авторы, ведущие из импорта), через запятую.
 * Имя со ссылкой (обычно профиль ВКонтакте) — внешняя ссылка, без ссылки — просто текст.
 */
defineProps({
  /** [{ name, href }] — см. parseAuthorsText. */
  people: { type: Array, required: true },
  /** Тег обёртки: p — отдельной строкой, span — внутри другого текста. */
  as: { type: String, default: 'p' },
})
</script>

<template>
  <component :is="as" class="person-links">
    <template v-for="(person, index) in people" :key="index">
      <template v-if="index">, </template>
      <a v-if="person.href" :href="person.href" target="_blank" rel="noopener noreferrer nofollow">{{ person.name }}</a>
      <template v-else>{{ person.name }}</template>
    </template>
  </component>
</template>

<style scoped>
.person-links {
  overflow-wrap: anywhere;
}
</style>
