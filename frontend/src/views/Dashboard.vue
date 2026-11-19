<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">

    <!-- Ovládací tlačítka -->
    <div class="bg-gray-800 rounded-lg p-4 mb-8 flex flex-wrap items-center justify-between gap-4">
      <div class="flex items-center gap-2">
        <label class="text-gray-400">Počet článků na zdroj:</label>
        <input v-model.number="globalLimit" type="number" min="0" class="bg-gray-700 text-white p-1.5 rounded border border-gray-600 w-20 text-center">
        <span class="text-gray-500 text-xs">(0 = všechny)</span>
      </div>
      <div class="flex gap-4">
        <button @click="runHunterAll" :disabled="isRunning" class="bg-green-600 hover:bg-green-500 px-4 py-2 rounded font-bold disabled:opacity-50 flex items-center gap-2">
          <i class="fas fa-download"></i> {{ isRunning ? 'Stahuji...' : 'Stáhnout vše' }}
        </button>
        <button @click="startTranslation" :disabled="isStartingTranslation" class="bg-purple-600 hover:bg-purple-500 px-4 py-2 rounded font-bold disabled:opacity-50 flex items-center gap-2">
          <i class="fas fa-language"></i> {{ isStartingTranslation ? 'Spouštím...' : 'Překlad na PC' }}
        </button>
        <button @click="startAll" :disabled="isStartingAll" class="bg-indigo-600 hover:bg-indigo-500 px-4 py-2 rounded font-bold disabled:opacity-50 flex items-center gap-2">
          <i class="fas fa-play"></i> {{ isStartingAll ? 'Spouštím...' : 'Spustit vše' }}
        </button>
      </div>
    </div>

    <!-- Průběh obsahu -->
    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-xl font-bold text-cyan-400 mb-4">📊 Průběh obsahu</h2>
      
      <div v-if="progress" class="space-y-6">
        <!-- Překlad -->
        <div>
          <h3 class="text-lg font-bold text-cyan-300 mb-2">Překlad</h3>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-2">
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Celkem</div><div class="text-2xl font-bold text-cyan-400">{{ progress.total }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">České</div><div class="text-2xl font-bold text-gray-400">{{ progress.czech }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Přeložené</div><div class="text-2xl font-bold text-green-400">{{ progress.translated }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Zbývá</div><div class="text-2xl font-bold text-yellow-400">{{ progress.remaining }}</div></div>
          </div>
          <div class="w-full bg-gray-700 rounded-full h-2"><div class="bg-green-500 h-2 rounded-full transition-all duration-500" :style="{ width: progress.percent_done + '%' }"></div></div>
        </div>

        <!-- HTML content -->
        <div v-if="htmlProgress">
          <h3 class="text-lg font-bold text-cyan-300 mb-2">HTML obsah</h3>
          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-2">
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Celkem</div><div class="text-2xl font-bold text-cyan-400">{{ htmlProgress.total }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Má HTML</div><div class="text-2xl font-bold text-green-400">{{ htmlProgress.with_html }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Má RSS</div><div class="text-2xl font-bold text-yellow-400">{{ htmlProgress.with_rss }}</div></div>
            <div class="bg-gray-700 p-4 rounded"><div class="text-gray-400 text-sm">Chybí</div><div class="text-2xl font-bold text-red-400">{{ htmlProgress.missing }}</div></div>
          </div>
          <div class="w-full bg-gray-700 rounded-full h-2"><div class="bg-green-500 h-2 rounded-full transition-all duration-500" :style="{ width: htmlProgress.percent_done + '%' }"></div></div>
        </div>
      </div>
      <div v-else class="text-gray-400">Načítám průběh...</div>
    </div>

    <!-- GRAF AKTIVITY ZA 24H -->
    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-xl font-bold text-cyan-400 mb-4">📊 Aktivita zdrojů za 24h</h2>
      
      <div v-if="stats && Object.keys(stats.sources).length > 0" class="flex items-end justify-around h-64 gap-2 overflow-x-auto pb-2">
        <div 
          v-for="(data, name) in stats.sources" 
          :key="name"
          class="flex flex-col items-center justify-end h-full min-w-[40px]"
          :title="`${name}: ${data.last_24h} článků za 24h`"
        >
          <span class="text-xs text-gray-400 mb-1">{{ data.last_24h }}</span>
          <div 
            class="w-full rounded-t transition-all duration-500 hover:opacity-80"
            :style="{ 
              height: `${Math.max((data.last_24h / max24h) * 200, data.last_24h > 0 ? 4 : 0)}px`, 
              backgroundColor: data.color || '#6b7280'
            }"
          ></div>
          <span class="text-[10px] text-gray-500 mt-2 truncate w-16 text-center" :title="name">{{ name }}</span>
        </div>
      </div>
      <div v-else class="text-gray-500">Žádná data k zobrazení.</div>
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const progress = ref(null)
const htmlProgress = ref(null)
const stats = ref({ total_posts: 0, top_source_24h: null, sources: {} })
const globalLimit = ref(0)
const isRunning = ref(false)
const isStartingTranslation = ref(false)
const isStartingAll = ref(false) // Nový stav pro tlačítko "Spustit vše"
let interval = null

const max24h = computed(() => {
  const values = Object.values(stats.value.sources).map(s => s.last_24h || 0)
  return Math.max(...values, 1)
})

const loadProgress = async () => {
  try {
    const [res, htmlRes] = await Promise.all([axios.get('/api/stats/progress'), axios.get('/api/stats/html-progress')])
    progress.value = res.data
    htmlProgress.value = htmlRes.data
  } catch (err) { console.error(err) }
}

const loadStats = async () => {
  try {
    const res = await axios.get('/api/sources/stats')
    stats.value = res.data
  } catch (err) { console.error(err) }
}

const runHunterAll = async () => {
  isRunning.value = true
  try {
    const res = await axios.post('/api/hunter/run', { limit: globalLimit.value, only_active: true })
    alert(res.data.message)
  } catch (err) { alert('Chyba: ' + (err.response?.data?.detail || err.message)) } finally { isRunning.value = false }
}

const startTranslation = async () => {
  isStartingTranslation.value = true
  try {
    const res = await axios.post('/api/control/start-translation')
    alert(res.data.message)
  } catch (err) { alert('Chyba: ' + (err.response?.data?.detail || err.message)) } finally { isStartingTranslation.value = false }
}

// Nová funkce pro tlačítko "Spustit vše"
const startAll = async () => {
  isStartingAll.value = true
  try {
    const res = await axios.post('/api/control/start-all')
    alert(res.data.message)
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  } finally {
    isStartingAll.value = false
  }
}

onMounted(() => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  loadProgress()
  loadStats()
  interval = setInterval(() => {
    loadProgress()
    loadStats()
  }, 10000)
})

onUnmounted(() => { if (interval) clearInterval(interval) })
</script>