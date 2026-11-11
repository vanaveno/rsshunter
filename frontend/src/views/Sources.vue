<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-6">
    <div class="flex flex-col sm:flex-row justify-between items-center mb-6 gap-4">
      <h1 class="text-2xl font-bold text-cyan-400">Zdroje</h1>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 mb-6 flex flex-col sm:flex-row flex-wrap items-center justify-between gap-4 text-sm">
      <div class="flex flex-col sm:flex-row items-start sm:items-center gap-4">
        <div><span class="text-gray-400">Celkem článků:</span> <span class="text-xl font-bold text-cyan-400 ml-2">{{ stats.total_posts }}</span></div>
        <div v-if="stats.top_source_24h"><span class="text-gray-400">Nejaktivnější:</span> <span class="text-xl font-bold ml-2" :style="{ color: stats.top_source_24h.color }">{{ stats.top_source_24h.name }} ({{ stats.top_source_24h.count }})</span></div>
      </div>
      <div class="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full sm:w-auto">
        <input v-model.number="globalLimit" type="number" min="0" class="bg-gray-700 text-white p-1.5 rounded border border-gray-600 w-full sm:w-20 text-center">
        <button @click="runHunterAll" :disabled="isRunning" class="bg-green-600 hover:bg-green-500 px-4 py-1.5 rounded font-bold disabled:opacity-50 whitespace-nowrap">{{ isRunning ? 'Stahuji...' : 'Stáhnout vše' }}</button>
        <button @click="startTranslation" :disabled="isStartingTranslation" class="bg-purple-600 hover:bg-purple-500 px-4 py-1.5 rounded font-bold disabled:opacity-50 whitespace-nowrap">{{ isStartingTranslation ? 'Spouštím...' : 'Překlad na PC' }}</button>
      </div>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-lg font-bold text-cyan-400 mb-4">📊 Aktivita za 24h</h2>
      <div class="flex items-end justify-around h-48 sm:h-64 gap-2 overflow-x-auto pb-2">
        <div v-for="(data, name) in stats.sources" :key="name" class="flex flex-col items-center justify-end h-full min-w-[40px]" :title="`${name}: ${data.last_24h}`">
          <span class="text-xs text-gray-400 mb-1">{{ data.last_24h }}</span>
          <div class="w-full rounded-t transition-all duration-500" :style="{ height: `${Math.max((data.last_24h / max24h) * 200, data.last_24h > 0 ? 4 : 0)}px`, backgroundColor: data.color }"></div>
          <span class="text-[10px] text-gray-500 mt-2 truncate w-16 text-center">{{ name }}</span>
        </div>
      </div>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-lg font-bold text-cyan-400 mb-4">📊 Průběh překladu</h2>
      <div v-if="progress" class="space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Celkem</div><div class="text-2xl font-bold text-cyan-400">{{ progress.total }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">České</div><div class="text-2xl font-bold text-gray-400">{{ progress.czech }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Přeložené</div><div class="text-2xl font-bold text-green-400">{{ progress.translated }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Zbývá</div><div class="text-2xl font-bold text-yellow-400">{{ progress.remaining }}</div></div>
        </div>
        <div class="w-full bg-gray-700 rounded-full h-4"><div class="bg-green-500 h-4 rounded-full transition-all duration-500" :style="{ width: progress.percent_done + '%' }"></div></div>
      </div>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-lg font-bold text-cyan-400 mb-4">📊 Průběh HTML</h2>
      <div v-if="htmlProgress" class="space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Celkem</div><div class="text-2xl font-bold text-cyan-400">{{ htmlProgress.total }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Má HTML</div><div class="text-2xl font-bold text-green-400">{{ htmlProgress.with_html }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Má RSS</div><div class="text-2xl font-bold text-yellow-400">{{ htmlProgress.with_rss }}</div></div>
          <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Chybí</div><div class="text-2xl font-bold text-red-400">{{ htmlProgress.missing }}</div></div>
        </div>
        <div class="w-full bg-gray-700 rounded-full h-4"><div class="bg-green-500 h-4 rounded-full transition-all duration-500" :style="{ width: htmlProgress.percent_done + '%' }"></div></div>
      </div>
    </div>

    <div class="bg-gray-800 rounded-lg overflow-hidden">
      <div class="hidden md:block">
        <table class="w-full text-left">
          <thead class="bg-gray-700 text-gray-400 text-sm uppercase">
            <tr>
              <th class="p-3">Název</th>
              <th class="p-3">Doména</th>
              <th class="p-3">Typ</th>
              <th class="p-3">Šablona</th>
              <th class="p-3 text-center">Celkem</th>
              <th class="p-3 text-center">Za 24h</th>
              <th class="p-3 text-center">Stav</th>
              <th class="p-3 text-center">Akce</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="source in sources" :key="source.id" class="border-b border-gray-700 hover:bg-gray-750">
              <td class="p-3 font-bold"><router-link :to="`/sources/${source.id}/edit`" class="text-cyan-400 hover:text-cyan-300 hover:underline">{{ source.name }}</router-link></td>
              <td class="p-3">{{ source.domain }}</td>
              <td class="p-3">{{ source.type }}</td>
              <td class="p-3">{{ source.template || 'standard' }}</td>
              <td class="p-3 text-center text-cyan-400 font-bold">{{ stats.sources[source.name]?.total || 0 }}</td>
              <td class="p-3 text-center text-green-400 font-bold">{{ stats.sources[source.name]?.last_24h || 0 }}</td>
              <td class="p-3 text-center"><button @click="toggleSource(source)" :class="source.is_active ? 'bg-green-600 hover:bg-green-500' : 'bg-red-600 hover:bg-red-500'" class="px-3 py-1 rounded text-xs font-bold transition w-24">{{ source.is_active ? 'Aktivní' : 'Neaktivní' }}</button></td>
              <td class="p-3 text-center">
                <div class="flex items-center justify-center gap-2">
                  <button @click="openDownloadModal(source.name)" class="bg-cyan-600 hover:bg-cyan-500 px-3 py-1 rounded text-xs font-bold" title="Stáhnout">Stáhnout</button>
                  <button @click="deleteSource(source.id)" class="text-red-400 hover:text-red-300 text-lg" title="Smazat">🗑️</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      
      <!-- Mobilní karty -->
      <div class="md:hidden space-y-4 p-4">
        <div v-for="source in sources" :key="source.id" class="bg-gray-700 rounded-lg p-4 flex flex-col gap-2">
          <div class="flex justify-between items-center">
            <router-link :to="`/sources/${source.id}/edit`" class="text-cyan-400 hover:underline font-bold text-lg">{{ source.name }}</router-link>
            <button @click="deleteSource(source.id)" class="text-red-400 hover:text-red-300 text-lg">🗑️</button>
          </div>
          <div class="text-sm text-gray-400">{{ source.domain }} | {{ source.type }} | {{ source.template || 'standard' }}</div>
          <div class="flex justify-between items-center mt-2">
            <span class="text-xs text-cyan-400">Celkem: {{ stats.sources[source.name]?.total || 0 }}</span>
            <span class="text-xs text-green-400">Za 24h: {{ stats.sources[source.name]?.last_24h || 0 }}</span>
            <button @click="toggleSource(source)" :class="source.is_active ? 'bg-green-600 hover:bg-green-500' : 'bg-red-600 hover:bg-red-500'" class="px-3 py-1 rounded text-xs font-bold transition">{{ source.is_active ? 'Aktivní' : 'Neaktivní' }}</button>
          </div>
          <button @click="openDownloadModal(source.name)" class="bg-cyan-600 hover:bg-cyan-500 px-3 py-1 rounded text-xs font-bold w-full mt-2">Stáhnout</button>
        </div>
      </div>
      
      <div v-if="sources.length === 0" class="p-6 text-center text-gray-500">Žádné zdroje nenalezeny.</div>
    </div>
    
    <div v-if="downloadModal.open" class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div class="bg-gray-800 p-6 rounded-lg shadow-xl w-full max-w-md">
        <h2 class="text-xl font-bold text-cyan-400 mb-4">Stáhnout: {{ downloadModal.sourceName }}</h2>
        <input v-model.number="downloadModal.limit" type="number" min="0" class="w-full bg-gray-700 text-white p-2 rounded border border-gray-600 mb-4">
        <div class="flex gap-4">
          <button @click="confirmDownload" :disabled="isRunning" class="flex-1 bg-green-600 hover:bg-green-500 py-2 rounded font-bold disabled:opacity-50">{{ isRunning ? 'Stahuji...' : 'Spustit' }}</button>
          <button @click="downloadModal.open = false" class="flex-1 bg-gray-600 hover:bg-gray-500 py-2 rounded">Zrušit</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const sources = ref([])
const stats = ref({ total_posts: 0, top_source_24h: null, sources: {} })
const progress = ref(null)
const htmlProgress = ref(null)
const globalLimit = ref(0)
const isRunning = ref(false)
const isStartingTranslation = ref(false)

let progressInterval = null

const downloadModal = reactive({ open: false, sourceName: '', limit: 3 })

const max24h = computed(() => {
  const values = Object.values(stats.value.sources).map(s => s.last_24h || 0)
  return Math.max(...values, 1)
})

const loadData = async () => {
  try {
    const [sourcesRes, statsRes] = await Promise.all([axios.get('/api/sources'), axios.get('/api/sources/stats')])
    sources.value = sourcesRes.data
    stats.value = statsRes.data
  } catch (err) { console.error(err) }
}

const loadProgress = async () => {
  try { const res = await axios.get('/api/stats/progress'); progress.value = res.data } catch (err) { console.error(err) }
}

const loadHtmlProgress = async () => {
  try { const res = await axios.get('/api/stats/html-progress'); htmlProgress.value = res.data } catch (err) { console.error(err) }
}

const startTranslation = async () => {
  isStartingTranslation.value = true
  try { const res = await axios.post('/api/control/start-translation'); alert(res.data.message) } catch (err) { alert('Chyba: ' + (err.response?.data?.detail || err.message)) } finally { isStartingTranslation.value = false }
}

const toggleSource = async (source) => {
  try { await axios.put(`/api/sources/${source.id}`, { ...source, is_active: !source.is_active }); loadData() } catch (err) { console.error(err) }
}

const deleteSource = async (id) => {
  if (!confirm('Opravdu smazat tento zdroj?')) return
  try { await axios.delete(`/api/sources/${id}`); loadData() } catch (err) { console.error(err) }
}

const openDownloadModal = (sourceName) => {
  downloadModal.sourceName = sourceName
  downloadModal.limit = 3
  downloadModal.open = true
}

const waitForDownload = (delay = 3000, retries = 5) => {
  let attempt = 0
  const interval = setInterval(async () => { attempt++; await loadData(); if (attempt >= retries) clearInterval(interval) }, delay)
}

const confirmDownload = async () => {
  downloadModal.open = false
  isRunning.value = true
  try { const res = await axios.post(`/api/hunter/run-one?source_name=${encodeURIComponent(downloadModal.sourceName)}&limit=${downloadModal.limit}`); alert(res.data.message); waitForDownload(3000, 5) } catch (err) { alert('Chyba: ' + (err.response?.data?.detail || err.message)) } finally { isRunning.value = false }
}

const runHunterAll = async () => {
  isRunning.value = true
  try { const res = await axios.post('/api/hunter/run', { limit: globalLimit.value, only_active: true }); alert(res.data.message); waitForDownload(3000, 5) } catch (err) { alert('Chyba: ' + (err.response?.data?.detail || err.message)) } finally { isRunning.value = false }
}

onMounted(() => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  loadData()
  loadProgress()
  loadHtmlProgress()
  progressInterval = setInterval(() => { loadProgress(); loadHtmlProgress() }, 10000)
})

onUnmounted(() => { if (progressInterval) clearInterval(progressInterval) })
</script>