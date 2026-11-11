<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex flex-col sm:flex-row justify-between items-center mb-8 gap-4">
      <h1 class="text-2xl font-bold text-cyan-400">Články</h1>
    </div>

    <!-- Filtry -->
    <div class="bg-gray-800 rounded-lg p-4 mb-6 flex flex-col sm:flex-row flex-wrap gap-4 items-center">
      <input v-model="searchQuery" type="text" placeholder="Hledat…" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:flex-1" @keyup.enter="applyFilters">
      <div class="flex flex-col sm:flex-row w-full sm:w-auto gap-2">
        <select v-model="filterSource" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto">
          <option value="">Všechny zdroje</option>
          <option v-for="s in sources" :key="s.id" :value="s.name">{{ s.name }}</option>
        </select>
        <select v-model="filterLang" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto">
          <option value="">Všechny jazyky</option>
          <option v-for="l in langs" :key="l.lang" :value="l.lang">{{ l.lang.toUpperCase() }} ({{ l.count }})</option>
        </select>
        <input v-model="filterCategory" type="text" placeholder="Kategorie" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-48" @keyup.enter="applyFilters">
      </div>
      <div class="flex gap-2 w-full sm:w-auto">
        <button @click="applyFilters" class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded flex-1 sm:flex-none">Filtrovat</button>
        <button @click="resetFilters" class="bg-gray-600 hover:bg-gray-500 px-4 py-2 rounded flex-1 sm:flex-none">Reset</button>
      </div>
    </div>

    <div v-if="loading && posts.length === 0" class="text-center text-gray-400 py-6">Načítám…</div>

    <!-- Tabulka (na mobilu karty) -->
    <div v-else class="bg-gray-800 rounded-lg overflow-hidden">
      <div class="hidden md:block">
        <table class="w-full text-left">
          <thead class="bg-gray-700 text-gray-400 text-sm uppercase">
            <tr>
              <th class="p-3">Datum</th>
              <th class="p-3">Zdroj</th>
              <th class="p-3">Jazyk</th>
              <th class="p-3">Titulek</th>
              <th class="p-3">Překlad</th>
              <th class="p-3">Akce</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="post in posts" :key="post.id" class="border-b border-gray-700 hover:bg-gray-750">
              <td class="p-3 text-sm">{{ formatDate(post.published || post.fetched_at) }}</td>
              <td class="p-3 font-bold">{{ post.source }}</td>
              <td class="p-3 text-sm text-gray-400">{{ post.lang?.toUpperCase() || '-' }}</td>
              <td class="p-3"><router-link :to="`/posts/${post.id}`" class="text-cyan-400 hover:underline">{{ post.tx_title || post.title }}</router-link></td>
              <td class="p-3">
                <span v-if="post.tx_title" class="bg-green-600 px-2 py-1 rounded text-xs">Přeloženo</span>
                <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs">Čeká</span>
              </td>
              <td class="p-3">
                <button type="button" @click.prevent.stop="deletePost(post.id)" class="text-red-400 hover:text-red-300 text-sm">Smazat</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      
      <!-- Mobilní karty -->
      <div class="md:hidden space-y-4 p-4">
        <div v-for="post in posts" :key="post.id" class="bg-gray-700 rounded-lg p-4 flex flex-col gap-2">
          <div class="flex justify-between items-start">
            <router-link :to="`/posts/${post.id}`" class="text-cyan-400 hover:underline font-bold text-lg">{{ post.tx_title || post.title }}</router-link>
          </div>
          <div class="text-sm text-gray-400">{{ post.source }} | {{ post.lang?.toUpperCase() }}</div>
          <div class="text-sm text-gray-500">{{ formatDate(post.published || post.fetched_at) }}</div>
          <div class="flex justify-between items-center mt-2">
            <span v-if="post.tx_title" class="bg-green-600 px-2 py-1 rounded text-xs">Přeloženo</span>
            <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs">Čeká</span>
            <button type="button" @click.prevent.stop="deletePost(post.id)" class="text-red-400 hover:text-red-300 text-sm">Smazat</button>
          </div>
        </div>
      </div>
      
      <div v-if="posts.length === 0" class="p-6 text-center text-gray-500">Žádné články nenalezeny.</div>
    </div>

    <!-- Načítání dalších (infinite scroll) -->
    <div v-if="loadingMore" class="text-center text-gray-400 py-4">Načítám další…</div>

    <!-- Konec seznamu -->
    <div v-if="!hasMore && posts.length > 0" class="text-center text-gray-500 py-4">
      ✅ Všechny články načteny ({{ total }})
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const posts = ref([])
const sources = ref([])
const langs = ref([])
const total = ref(0)
const loading = ref(false)
const loadingMore = ref(false)
const hasMore = ref(true)
const limit = ref(20)
const offset = ref(0)

const searchQuery = ref('')
const filterSource = ref('')
const filterLang = ref('')
const filterCategory = ref('')

const loadSources = async () => {
  try {
    const res = await axios.get('/api/sources')
    sources.value = res.data
  } catch (err) { console.error(err) }
}

const loadLangs = async () => {
  try {
    const res = await axios.get('/api/posts/langs')
    langs.value = res.data
  } catch (err) { console.error(err) }
}

const loadPosts = async (append = false) => {
  if (append) {
    loadingMore.value = true
  } else {
    loading.value = true
    offset.value = 0
  }

  try {
    const params = { limit: limit.value, offset: offset.value }
    if (filterSource.value) params.source = filterSource.value
    if (filterLang.value) params.lang = filterLang.value
    if (filterCategory.value) params.category = filterCategory.value
    if (searchQuery.value.trim()) params.q = searchQuery.value.trim()

    const res = await axios.get('/api/posts', { params })
    
    if (append) {
      posts.value = [...posts.value, ...res.data.items]
    } else {
      posts.value = res.data.items
    }
    
    total.value = res.data.total
    hasMore.value = posts.value.length < total.value
  } catch (err) {
    console.error(err)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

const loadMore = () => {
  if (loadingMore.value || !hasMore.value) return
  offset.value += limit.value
  loadPosts(true)
}

const handleScroll = () => {
  const scrollTop = window.scrollY || document.documentElement.scrollTop
  const scrollHeight = document.documentElement.scrollHeight
  const clientHeight = window.innerHeight

  // Pokud jsme blízko konce (např. 200px od konce), načteme další
  if (scrollTop + clientHeight >= scrollHeight - 200) {
    loadMore()
  }
}

const applyFilters = () => {
  loadPosts(false)
}

const resetFilters = () => {
  filterSource.value = ''
  filterLang.value = ''
  filterCategory.value = ''
  searchQuery.value = ''
  loadPosts(false)
}

watch([filterSource, filterLang, filterCategory], () => {
  loadPosts(false)
})

let searchTimeout = null
watch(searchQuery, () => {
  clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => {
    loadPosts(false)
  }, 500)
})

const deletePost = async (id) => {
  if (!confirm('Opravdu smazat tento článek?')) return
  try {
    await axios.delete(`/api/posts/${id}`)
    // Po smazání znovu načteme celý seznam
    loadPosts(false)
  } catch (err) { console.error(err) }
}

const formatDate = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return d.toLocaleDateString('cs-CZ') + ' ' + d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' })
}

onMounted(async () => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  await Promise.all([loadSources(), loadLangs()])
  loadPosts(false)
  window.addEventListener('scroll', handleScroll)
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
})
</script>