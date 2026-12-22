<script setup>
import { computed } from 'vue'
import { contactHref } from '@/utils/contact'

/** Контакт, который человек указал в заявке: ссылка, если понятно куда, иначе текст. */
const props = defineProps({
  text: { type: String, required: true },
})
const href = computed(() => contactHref(props.text))
const external = computed(() => href.value?.startsWith('http'))
</script>

<template>
  <a
    v-if="href"
    :href="href"
    :target="external ? '_blank' : undefined"
    :rel="external ? 'noopener noreferrer nofollow' : undefined"
    class="contact"
  >{{ text }}</a>
  <span v-else class="contact">{{ text }}</span>
</template>

<style scoped>
.contact {
  overflow-wrap: anywhere;
}
</style>
