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

      <div class="flex flex-col sm:flex-row w-full sm:w-auto gap-2">
        <select v-model="sortBy" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto">
          <option value="desc">Od nejnovějších</option>
          <option value="asc">Od nejstarších</option>
        </select>
        <input v-model="dateFrom" type="date" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto">
        <input v-model="dateTo" type="date" class="bg-gray-700 text-white p-2 rounded border border-gray-600 w-full sm:w-auto">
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
              <th class="p-3">Hodnocení</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="post in posts" :key="post.id" class="border-b border-gray-700 hover:bg-gray-750" :class="{'bg-yellow-900 bg-opacity-20': post.priority === 1}">
              <td class="p-3 text-sm">{{ formatDate(post.published || post.fetched_at) }}</td>
              <td class="p-3 font-bold">{{ post.source }}</td>
              <td class="p-3 text-sm text-gray-400">{{ post.lang?.toUpperCase() || '-' }}</td>
              <td class="p-3">
                <div class="flex items-center gap-2">
                  <i v-if="post.priority === 1" class="fas fa-star text-yellow-400"></i>
                  <router-link :to="`/posts/${post.id}`" :class="{'text-red-500 font-bold': post.disliked_at && getDaysLeft(post.disliked_at) <= 7, 'text-cyan-400 hover:underline': !(post.disliked_at && getDaysLeft(post.disliked_at) <= 7)}" @click="saveScrollPosition">
                    {{ post.tx_title || post.title }}
                  </router-link>
                </div>
                <span v-if="post.disliked_at && getDaysLeft(post.disliked_at) <= 7" class="text-red-500 text-xs ml-2">(smazání za {{ getDaysLeft(post.disliked_at) }} dní)</span>
              </td>
              <td class="p-3">
                <span v-if="post.tx_title" class="bg-green-600 px-2 py-1 rounded text-xs">Přeloženo</span>
                <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs">Čeká</span>
              </td>
              <td class="p-3">
                <div class="flex items-center gap-4">
                  <button @click="likePost(post.id, 1)" :class="post.like_status === 1 ? 'text-yellow-400' : 'text-gray-500 hover:text-yellow-400'">
                    <i class="fas fa-thumbs-up text-2xl"></i>
                  </button>
                  <button @click="likePost(post.id, -1)" :class="post.like_status === -1 ? 'text-red-500' : 'text-gray-500 hover:text-red-400'">
                    <i class="fas fa-thumbs-down text-2xl"></i>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      
      <!-- Mobilní karty -->
      <div class="md:hidden space-y-4 p-4">
        <div v-for="post in posts" :key="post.id" class="bg-gray-700 rounded-lg p-4 flex flex-col gap-2" :class="{'border border-yellow-500': post.priority === 1}">
          <div class="flex justify-between items-start">
            <router-link :to="`/posts/${post.id}`" :class="{'text-red-500 font-bold': post.disliked_at && getDaysLeft(post.disliked_at) <= 7, 'text-cyan-400 hover:underline font-bold text-lg': !(post.disliked_at && getDaysLeft(post.disliked_at) <= 7)}" @click="saveScrollPosition">
              <i v-if="post.priority === 1" class="fas fa-star text-yellow-400 mr-1"></i>
              {{ post.tx_title || post.title }}
            </router-link>
            <span v-if="post.disliked_at && getDaysLeft(post.disliked_at) <= 7" class="text-red-500 text-xs">(smazání za {{ getDaysLeft(post.disliked_at) }} dní)</span>
          </div>
          <div class="text-sm text-gray-400">{{ post.source }} | {{ post.lang?.toUpperCase() }}</div>
          <div class="text-sm text-gray-500">{{ formatDate(post.published || post.fetched_at) }}</div>
          <div class="flex justify-between items-center mt-2">
            <span v-if="post.tx_title" class="bg-green-600 px-2 py-1 rounded text-xs">Přeloženo</span>
            <span v-else class="bg-yellow-600 px-2 py-1 rounded text-xs">Čeká</span>
            <div class="flex gap-6">
              <button @click="likePost(post.id, 1)" :class="post.like_status === 1 ? 'text-yellow-400' : 'text-gray-500 hover:text-yellow-400'">
                <i class="fas fa-thumbs-up text-3xl"></i>
              </button>
              <button @click="likePost(post.id, -1)" :class="post.like_status === -1 ? 'text-red-500' : 'text-gray-500 hover:text-red-400'">
                <i class="fas fa-thumbs-down text-3xl"></i>
              </button>
            </div>
          </div>
        </div>
      </div>
      
      <div v-if="posts.length === 0" class="p-6 text-center text-gray-500">Žádné články nenalezeny.</div>
    </div>

    <div v-if="loadingMore" class="text-center text-gray-400 py-4">Načítám další…</div>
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
const sortBy = ref('desc')
const dateFrom = ref('')
const dateTo = ref('')

// ═══════════════════════════════════════════════════════════
// PAMATOVÁNÍ SI FILTRŮ A POZICE
// ═══════════════════════════════════════════════════════════

const saveFilters = () => {
  localStorage.setItem('posts_filters', JSON.stringify({
    source: filterSource.value,
    lang: filterLang.value,
    category: filterCategory.value,
    q: searchQuery.value,
    sort: sortBy.value,
    dateFrom: dateFrom.value,
    dateTo: dateTo.value
  }))
}

const loadFilters = () => {
  const saved = localStorage.getItem('posts_filters')
  if (saved) {
    try {
      const f = JSON.parse(saved)
      filterSource.value = f.source || ''
      filterLang.value = f.lang || ''
      filterCategory.value = f.category || ''
      searchQuery.value = f.q || ''
      sortBy.value = f.sort || 'desc'
      dateFrom.value = f.dateFrom || ''
      dateTo.value = f.dateTo || ''
    } catch (e) {
      console.error("Chyba načítání filtrů:", e)
    }
  }
}

// Uložíme ID prvního viditelného článku a počet načtených článků
const saveScrollPosition = () => {
  const links = document.querySelectorAll('a[href^="/posts/"]')
  let firstVisibleId = null
  
  for (const link of links) {
    const rect = link.getBoundingClientRect()
    // Pokud je odkaz viditelný na obrazovce
    if (rect.top >= 0 && rect.top <= window.innerHeight) {
      const href = link.getAttribute('href')
      if (href) {
        firstVisibleId = href.split('/posts/')[1]
        break
      }
    }
  }
  
  if (firstVisibleId) {
    localStorage.setItem('posts_scroll_id', firstVisibleId)
  }
  localStorage.setItem('posts_loaded_count', offset.value.toString())
}

// Po návratu načteme dostatek článků a posuneme se na uložené ID
const restoreScrollPosition = async () => {
  const savedId = localStorage.getItem('posts_scroll_id')
  const savedCount = localStorage.getItem('posts_loaded_count')

  if (savedId && savedCount) {
    const targetCount = parseInt(savedCount, 10)
    if (targetCount > 0 && targetCount < total.value) {
      loadingMore.value = true
      try {
        const params = { limit: targetCount, offset: 0 }
        if (filterSource.value) params.source = filterSource.value
        if (filterLang.value) params.lang = filterLang.value
        if (filterCategory.value) params.category = filterCategory.value
        if (searchQuery.value.trim()) params.q = searchQuery.value.trim()
        if (sortBy.value) params.sort_by = sortBy.value
        if (dateFrom.value) params.date_from = dateFrom.value
        if (dateTo.value) params.date_to = dateTo.value
        
        const res = await axios.get('/api/posts', { params })
        posts.value = res.data.items
        offset.value = posts.value.length
        hasMore.value = posts.value.length < total.value

        // Počkáme, až se DOM vykreslí
        setTimeout(() => {
          const targetEl = document.querySelector(`a[href="/posts/${savedId}"]`)
          if (targetEl) {
            targetEl.scrollIntoView({ block: 'center', behavior: 'smooth' })
          }
        }, 300)
      } catch (e) {
        console.error(e)
      } finally {
        loadingMore.value = false
      }
    }
  }
}

const clearScrollPosition = () => {
  localStorage.removeItem('posts_scroll_id')
  localStorage.removeItem('posts_loaded_count')
}

// ═══════════════════════════════════════════════════════════
// NAČÍTÁNÍ DAT
// ═══════════════════════════════════════════════════════════

const loadSources = async () => {
  try {
    const res = await axios.get('/api/sources')
    sources.value = res.data.filter(s => s.is_active)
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
    if (sortBy.value) params.sort_by = sortBy.value
    if (dateFrom.value) params.date_from = dateFrom.value
    if (dateTo.value) params.date_to = dateTo.value

    const res = await axios.get('/api/posts', { params })
    
    if (append) {
      posts.value = [...posts.value, ...res.data.items]
    } else {
      posts.value = res.data.items
    }
    
    total.value = res.data.total
    hasMore.value = posts.value.length < total.value
    offset.value = posts.value.length // Aktualizujeme offset podle skutečného počtu
  } catch (err) {
    console.error(err)
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

const loadMore = () => {
  if (loadingMore.value || !hasMore.value) return
  loadPosts(true)
}

const handleScroll = () => {
  const scrollTop = window.scrollY || document.documentElement.scrollTop
  const scrollHeight = document.documentElement.scrollHeight
  const clientHeight = window.innerHeight
  if (scrollTop + clientHeight >= scrollHeight - 200) {
    loadMore()
  }
}

const applyFilters = () => {
  saveFilters()
  clearScrollPosition() // Při změně filtrů zapomeneme pozici
  loadPosts(false)
}

const resetFilters = () => {
  filterSource.value = ''
  filterLang.value = ''
  filterCategory.value = ''
  searchQuery.value = ''
  sortBy.value = 'desc'
  dateFrom.value = ''
  dateTo.value = ''
  saveFilters()
  clearScrollPosition()
  loadPosts(false)
}

watch([filterSource, filterLang, filterCategory, sortBy, dateFrom, dateTo], () => {
  saveFilters()
  clearScrollPosition()
  loadPosts(false)
})

let searchTimeout = null
watch(searchQuery, () => {
  clearTimeout(searchTimeout)
  searchTimeout = setTimeout(() => {
    saveFilters()
    clearScrollPosition()
    loadPosts(false)
  }, 500)
})

const likePost = async (id, likeStatus) => {
  try {
    await axios.put(`/api/posts/${id}/like`, { like_status: likeStatus })
    const post = posts.value.find(p => p.id === id)
    if (post) {
      post.like_status = likeStatus
      if (likeStatus === 1) { post.priority = 1; post.disliked_at = null }
      else if (likeStatus === -1) { post.priority = 0; post.disliked_at = new Date().toISOString() }
      else { post.priority = 2; post.disliked_at = null }
    }
  } catch (err) { console.error(err) }
}

const getDaysLeft = (dislikedAt) => {
  if (!dislikedAt) return 999
  const now = new Date()
  const deleted = new Date(dislikedAt)
  const diffMs = 30 * 24 * 60 * 60 * 1000 - (now - deleted)
  const diffDays = Math.ceil(diffMs / (24 * 60 * 60 * 1000))
  return Math.max(0, diffDays)
}

const formatDate = (iso) => {
  if (!iso) return '-'
  const d = new Date(iso)
  return d.toLocaleDateString('cs-CZ') + ' ' + d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' })
}

// ═══════════════════════════════════════════════════════════
// ŽIVOTNÍ CYKLUS
// ═══════════════════════════════════════════════════════════

onMounted(async () => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  
  // 1. Načteme filtry z localStorage
  loadFilters()
  
  // 2. Načteme zdroje a jazyky
  await Promise.all([loadSources(), loadLangs()])
  
  // 3. Načteme první stránku článků
  await loadPosts(false)
  
  // 4. Pokud se vracíme z detailu, obnovíme pozici
  await restoreScrollPosition()
  
  window.addEventListener('scroll', handleScroll)
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
})
</script>