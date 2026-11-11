<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex flex-col sm:flex-row justify-between items-center mb-8 gap-4">
      <h1 class="text-2xl font-bold text-cyan-400">Dashboard</h1>
      <div class="flex flex-wrap justify-center gap-2">
        <router-link to="/posts" class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded text-sm">Články</router-link>
        <router-link to="/sources" class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded text-sm">Zdroje</router-link>
        <button @click="logout" class="bg-red-600 hover:bg-red-500 px-4 py-2 rounded text-sm">Odhlásit</button>
      </div>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 sm:p-6 mb-6">
      <h2 class="text-xl font-bold text-cyan-400 mb-4">📊 Průběh překladu</h2>
      
      <div v-if="progress" class="space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="bg-gray-700 p-4 rounded">
            <div class="text-gray-400 text-sm">Celkem článků</div>
            <div class="text-2xl font-bold text-cyan-400">{{ progress.total }}</div>
          </div>
          <div class="bg-gray-700 p-4 rounded">
            <div class="text-gray-400 text-sm">České (nepřekládají se)</div>
            <div class="text-2xl font-bold text-gray-400">{{ progress.czech }}</div>
          </div>
          <div class="bg-gray-700 p-4 rounded">
            <div class="text-gray-400 text-sm">Přeložené</div>
            <div class="text-2xl font-bold text-green-400">{{ progress.translated }}</div>
          </div>
          <div class="bg-gray-700 p-4 rounded">
            <div class="text-gray-400 text-sm">Zbývá přeložit</div>
            <div class="text-2xl font-bold text-yellow-400">{{ progress.remaining }}</div>
          </div>
        </div>

        <div>
          <div class="flex justify-between text-sm text-gray-400 mb-1">
            <span>Průběh</span>
            <span>{{ progress.percent_done }}%</span>
          </div>
          <div class="w-full bg-gray-700 rounded-full h-4">
            <div class="bg-green-500 h-4 rounded-full transition-all duration-500" :style="{ width: progress.percent_done + '%' }"></div>
          </div>
        </div>

        <div class="text-gray-400 text-sm">
          <span v-if="progress.remaining > 0">⏱️ Odhad: {{ progress.estimated_minutes }} minut ({{ progress.estimated_hours }} hodin)</span>
          <span v-else class="text-green-400">✅ Vše přeloženo!</span>
        </div>

        <button @click="loadProgress" class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded text-sm">🔄 Obnovit</button>
      </div>
      <div v-else class="text-gray-400">Načítám průběh...</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const progress = ref(null)
let interval = null

const loadProgress = async () => {
  try {
    const res = await axios.get('/api/stats/progress')
    progress.value = res.data
  } catch (err) {
    console.error('Chyba při načítání průběhu:', err)
  }
}

const logout = () => {
  localStorage.removeItem('token')
  router.push('/login')
}

onMounted(() => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  loadProgress()
  interval = setInterval(loadProgress, 10000)
})

onUnmounted(() => {
  if (interval) clearInterval(interval)
})
</script>