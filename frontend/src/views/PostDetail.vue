<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex justify-between items-center mb-8">
      <h1 class="text-2xl font-bold text-cyan-400">Detail článku</h1>
    </div>

    <div v-if="loading" class="text-center text-gray-400 py-10">Načítám...</div>
    <div v-else-if="error" class="text-red-400 text-center py-10">{{ error }}</div>

    <div v-else class="space-y-6">
      <!-- HLAVIČKA: Titulek + stav -->
      <div class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h1 class="text-2xl font-bold text-white mb-2">
          {{ post.tx_title || post.title }}
        </h1>
        <div class="flex flex-wrap items-center gap-2 text-sm">
          <span class="text-gray-400">Zdroj:</span>
          <span class="font-bold text-cyan-400">{{ post.source }}</span>
          <span class="text-gray-400">|</span>
          <span class="text-gray-400">Jazyk:</span>
          <span class="font-bold">{{ post.lang?.toUpperCase() || '-' }}</span>
          <span class="text-gray-400">|</span>
          <span class="text-gray-400">Datum:</span>
          <span>{{ formatDate(post.published || post.fetched_at) }}</span>
        </div>
        <div class="mt-4 flex flex-wrap items-center gap-2">
          <span class="text-gray-400">Stav překladu:</span>
          <span v-if="post.tx_title && post.tx_title !== '[vyhozeno]'" class="bg-green-600 px-3 py-1 rounded text-sm font-bold">Přeloženo</span>
          <span v-else-if="post.tx_title === '[vyhozeno]'" class="bg-gray-600 px-3 py-1 rounded text-sm font-bold">Vyhozeno z fronty</span>
          <span v-else class="bg-yellow-600 px-3 py-1 rounded text-sm font-bold">Čeká na překlad</span>
        </div>
      </div>

      <!-- PŘELOŽENÉ SUMMARY -->
      <div v-if="post.tx_summary" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🇨🇿 Přeložené summary</h2>
        <p class="text-gray-300 whitespace-pre-wrap">{{ post.tx_summary }}</p>
      </div>

      <!-- PŮVODNÍ SUMMARY (pokud není přeložené) -->
      <div v-else-if="post.summary" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">📄 Původní summary</h2>
        <p class="text-gray-300 whitespace-pre-wrap">{{ post.summary }}</p>
      </div>

      <!-- OBRÁZEK -->
      <div v-if="post.image_url" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🖼️ Obrázek</h2>
        <img :src="post.image_url" alt="Obrázek článku" class="w-full max-w-2xl mx-auto rounded-lg shadow-lg">
      </div>

      <!-- PŘELOŽENÝ OBSAH -->
      <div v-if="post.tx_content" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">🇨🇿 Přeložený obsah ({{ post.tx_content.length }} znaků)</h2>
        <pre class="mt-4 whitespace-pre-wrap text-sm text-gray-300">{{ post.tx_content }}</pre>
      </div>

      <!-- PŮVODNÍ OBSAH (pokud není přeložený) -->
      <div v-else-if="post.content" class="bg-gray-800 rounded-lg p-4 sm:p-6">
        <h2 class="text-lg font-bold text-cyan-400 mb-2">📄 Původní obsah ({{ post.content.length }} znaků)</h2>
        <pre class="mt-4 whitespace-pre-wrap text-sm text-gray-300">{{ post.content }}</pre>
      </div>

      <!-- METADATA (až dole) -->
      <div class="bg-gray-800 rounded-lg p-4 sm:p-6 overflow-x-auto">
        <h2 class="text-lg font-bold text-cyan-400 mb-4">Metadata</h2>
        <table class="w-full text-left min-w-[600px]">
          <tbody>
            <tr v-for="(value, key) in metadata" :key="key" class="border-b border-gray-700">
              <td class="p-3 font-bold text-cyan-400 w-1/4 align-top">{{ key }}</td>
              <td class="p-3 break-words">
                <span v-if="value === null || value === ''" class="text-gray-500 italic">(prázdné)</span>
                <a v-else-if="key === 'link'" :href="value" target="_blank" class="text-cyan-400 hover:underline">{{ value }}</a>
                <span v-else>{{ value }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'

const route = useRoute()
const post = ref({})
const loading = ref(true)
const error = ref('')

const HEAVY_FIELDS = ['content', 'tx_content', 'summary', 'tx_summary']

const metadata = computed(() => {
  const m = {}
  for (const [k, v] of Object.entries(post.value)) {
    if (!HEAVY_FIELDS.includes(k)) m[k] = v
  }
  return m
})

const formatDate = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return d.toLocaleDateString('cs-CZ') + ' ' + d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' })
}

const loadPost = async () => {
  loading.value = true
  try {
    const res = await axios.get(`/api/posts/${route.params.id}`)
    post.value = res.data
  } catch (err) {
    error.value = 'Nepodařilo se načíst článek. ' + (err.response?.data?.detail || err.message)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  await loadPost()
})
</script>