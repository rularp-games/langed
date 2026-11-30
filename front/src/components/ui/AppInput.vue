<script setup>
import { ref } from 'vue'
import { useFormField } from '@/composables/useFormField'
import { withUrlScheme } from '@/utils/format'

defineOptions({ inheritAttrs: false })

const props = defineProps({
  /** text, url, … — для url при уходе из поля адрес без схемы дополняется https://. */
  type: { type: String, default: 'text' },
  /** sm | md | lg */
  size: { type: String, default: 'md' },
})

const model = defineModel({ type: [String, Number], default: '' })
const controlAttrs = useFormField()
const input = ref(null)

// «vk.com/test» → «https://vk.com/test»: иначе такой адрес не пройдёт проверку формы и backend.
function onBlur() {
  if (props.type !== 'url' || typeof model.value !== 'string') return
  const url = withUrlScheme(model.value)
  if (url !== model.value) model.value = url
}

defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <div class="input" :class="{ 'input--has-suffix': $slots.suffix }">
    <input
      ref="input"
      v-model="model"
      v-bind="controlAttrs"
      :type="type"
      class="control"
      :class="`control--${size}`"
      @blur="onBlur"
    />
    <span v-if="$slots.suffix" class="input__suffix"><slot name="suffix" /></span>
  </div>
</template>

<style scoped>
.input {
  position: relative;
  width: 100%;
}
.input--has-suffix .control {
  padding-right: var(--control-h-md);
}
.input__suffix {
  position: absolute;
  inset: 0 0 0 auto;
  display: flex;
  align-items: center;
  padding-right: var(--space-1);
}
</style>
