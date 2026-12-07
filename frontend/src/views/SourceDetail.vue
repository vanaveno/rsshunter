<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex flex-col sm:flex-row justify-between items-center mb-8 gap-4">
      <h1 class="text-2xl font-bold text-cyan-400">
        Detail zdroje: {{ sourceName }}
      </h1>
      <router-link to="/sources" class="bg-gray-700 hover:bg-gray-600 px-4 py-2 rounded text-sm">Zpět na zdroje</router-link>
    </div>

    <!-- Tlačítka -->
    <div class="flex gap-4 mb-6 flex-wrap">
      <div class="flex items-center justify-center gap-1">
        <button @click="createAnalysis(24)" :disabled="isCreating" class="bg-purple-600 hover:bg-purple-500 px-2 py-1 rounded text-xs font-bold disabled:opacity-50 flex items-center gap-1">
          <i v-if="isCreating" class="fas fa-spinner fa-spin"></i>
          <span v-else>24h</span>
        </button>
        <button @click="createAnalysis(168)" :disabled="isCreating" class="bg-purple-600 hover:bg-purple-500 px-2 py-1 rounded text-xs font-bold disabled:opacity-50 flex items-center gap-1">
          <i v-if="isCreating" class="fas fa-spinner fa-spin"></i>
          <span v-else>7d</span>
        </button>
        <button @click="createAnalysis(720)" :disabled="isCreating" class="bg-purple-600 hover:bg-purple-500 px-2 py-1 rounded text-xs font-bold disabled:opacity-50 flex items-center gap-1">
          <i v-if="isCreating" class="fas fa-spinner fa-spin"></i>
          <span v-else>30d</span>
        </button>
        <button @click="createAnalysis(8760)" :disabled="isCreating" class="bg-purple-600 hover:bg-purple-500 px-2 py-1 rounded text-xs font-bold disabled:opacity-50 flex items-center gap-1">
          <i v-if="isCreating" class="fas fa-spinner fa-spin"></i>
          <span v-else>1r</span>
        </button>
      </div>

      <router-link :to="`/sources/${sourceId}/edit`" class="bg-cyan-600 hover:bg-cyan-500 px-6 py-3 rounded font-bold flex items-center gap-2">
        <i class="fas fa-edit"></i> Editovat zdroj
      </router-link>
      <button @click="deleteSource" class="bg-red-600 hover:bg-red-500 px-6 py-3 rounded font-bold flex items-center gap-2">
        <i class="fas fa-trash"></i> Smazat zdroj
      </button>
    </div>

    <!-- Historie analýz -->
    <div v-if="summaries.length > 0" class="mb-8">
      <h2 class="text-xl font-bold text-cyan-400 mb-4">Historie analýz</h2>
      <div class="space-y-4">
        <div v-for="s in summaries" :key="s.id" class="bg-gray-800 rounded-lg p-4">
          <div class="flex justify-between items-start">
            <div class="text-sm text-gray-400">
              {{ formatDate(s.created_at) }} | {{ s.article_count }} článků | 
              <span class="text-cyan-300 font-bold">{{ formatPeriod(s.period_hours) }}</span>
            </div>
            <div class="flex gap-2">
              <button @click="toggleSummary(s.id)" class="text-cyan-400 hover:text-cyan-300">
                {{ expandedSummary === s.id ? 'Skrýt' : 'Zobrazit' }}
              </button>
              <button @click="editSummary(s)" class="text-yellow-400 hover:text-yellow-300" title="Editovat">
                <i class="fas fa-edit"></i>
              </button>
              <button @click="deleteSummary(s.id)" class="text-red-400 hover:text-red-300" title="Smazat">
                <i class="fas fa-trash"></i>
              </button>
            </div>
          </div>

          <div v-if="expandedSummary === s.id || editingSummaryId === s.id" class="mt-4">
            <div v-if="editingSummaryId === s.id">
              <textarea v-model="editingSummaryText" class="w-full bg-gray-700 text-white p-2 rounded border border-gray-600" rows="15"></textarea>
              <div class="flex gap-2 mt-2">
                <button @click="saveSummary(s.id)" class="bg-green-600 hover:bg-green-500 px-4 py-2 rounded">Uložit</button>
                <button @click="cancelEdit" class="bg-gray-600 hover:bg-gray-500 px-4 py-2 rounded">Zrušit</button>
              </div>
            </div>
            <div v-else v-html="formatSummary(s.summary, s.id)" class="text-gray-300 leading-relaxed space-y-2"></div>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="text-gray-400 text-center py-10">
      Zatím žádná analýza. Klikněte na "Vytvořit analýzu 24h".
    </div>

    <!-- Strategie (mimo chat) -->
    <div v-if="strategyResult" class="mt-6 bg-gray-800 rounded-lg p-4 sm:p-6">
      <h2 class="text-xl font-bold text-cyan-400 mb-4">Navržená strategie</h2>
      <div v-html="formatText(strategyResult)" class="text-gray-300 whitespace-pre-wrap leading-relaxed"></div>
    </div>

    <!-- PLOVOUCÍ CHAT -->
    <div class="fixed bottom-6 right-6 z-50">
      <button v-if="!chatOpen" @click="chatOpen = true" class="bg-cyan-600 hover:bg-cyan-500 text-white rounded-full p-4 shadow-lg flex items-center justify-center">
        <i class="fas fa-comment text-2xl"></i>
      </button>
      
      <div v-if="chatOpen" class="bg-gray-800 rounded-lg shadow-2xl w-96 h-[600px] flex flex-col">
        <div class="p-4 border-b border-gray-700 flex justify-between items-center">
          <h3 class="font-bold text-cyan-400">Chat o zdroji</h3>
          <button @click="chatOpen = false" class="text-gray-400 hover:text-white">
            <i class="fas fa-times"></i>
          </button>
        </div>
        
        <div class="flex-1 p-4 overflow-y-auto space-y-2" ref="chatContainer">
          <div v-for="(msg, i) in chatMessages" :key="i" :class="msg.role === 'user' ? 'text-right' : 'text-left'">
            <div class="inline-block p-3 rounded-lg max-w-[80%]" :class="msg.role === 'user' ? 'bg-cyan-700' : 'bg-gray-700'">
              <div v-html="formatText(msg.text)"></div>
            </div>
          </div>
          <div v-if="isChatLoading" class="text-left">
            <div class="inline-block p-3 rounded-lg bg-gray-700">
              <i class="fas fa-spinner fa-spin"></i> Přemýšlím...
            </div>
          </div>
        </div>
        
        <div class="p-4 border-t border-gray-700 flex gap-2">
          <input v-model="chatInput" @keyup.enter="sendMessage" type="text" placeholder="Napište dotaz..." class="flex-1 bg-gray-700 text-white p-2 rounded border border-gray-600">
          <button @click="sendMessage" :disabled="isChatLoading" class="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded font-bold disabled:opacity-50">Odeslat</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive } from 'vue'
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import axios from 'axios'

// Struktura: feedbackState[summaryId][pointIndex] = 1 | -1 | 0
const feedbackState = reactive({})

const route = useRoute()
const sourceId = route.params.id
const sourceName = ref('')
const summaries = ref([])
const expandedSummary = ref(null)
const isCreating = ref(false)

// Editace analýzy
const editingSummaryId = ref(null)
const editingSummaryText = ref('')

// Chat (plovoucí)
const chatOpen = ref(false)
const chatMessages = ref([])
const chatInput = ref('')
const isChatLoading = ref(false)
const chatContainer = ref(null)

// Strategie
const isGeneratingStrategy = ref(false)
const strategyResult = ref('')

// Články pro chat (pro nahrazení [LINK_X])
const articles = ref([])

const loadData = async () => {
  try {
    const [sourceRes, summariesRes] = await Promise.all([
      axios.get(`/api/sources/${sourceId}`),
      axios.get(`/api/sources/${sourceId}/summaries`)
    ])
    sourceName.value = sourceRes.data.name
    summaries.value = summariesRes.data
  } catch (err) {
    console.error(err)
  }
}

const loadArticles = async () => {
  try {
    const res = await axios.get(`/api/sources/${sourceId}/articles?limit=15`)
    articles.value = res.data
  } catch (err) {
    console.error('Chyba načítání článků:', err)
  }
}

const loadChatHistory = async () => {
  try {
    const res = await axios.get(`/api/sources/${sourceId}/chat/history`)
    chatMessages.value = res.data.map(m => ({ role: m.role, text: m.message }))
  } catch (err) {
    console.error('Chyba načítání historie:', err)
  }
}

const createAnalysis = async (hours) => {
  isCreating.value = true
  try {
    await axios.post(`/api/sources/${sourceId}/analyze`, { hours })
    
    await loadData()
    expandedSummary.value = null
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  } finally {
    isCreating.value = false
  }
}

const formatPeriod = (hours) => {
  if (!hours || hours === 24) return '24 hodin'
  if (hours === 168) return '7 dní'
  if (hours === 720) return '30 dní'
  if (hours === 8760) return '1 rok'
  return `${hours} hodin`
}

const toggleSummary = (id) => {
  expandedSummary.value = expandedSummary.value === id ? null : id
}

const formatDate = (iso) => {
  const d = new Date(iso)
  return d.toLocaleDateString('cs-CZ') + ' ' + d.toLocaleTimeString('cs-CZ', { hour: '2-digit', minute: '2-digit' })
}

// Formátování analýzy: * text -> 1) text, **text** -> <strong>text</strong>
const formatSummary = (text, summaryId) => {
  if (!text) return ''

  let formatted = text.replace(/\*\*(.*?)\*\*/g, '<strong class="text-purple-400">$1</strong>')
  formatted = formatted.replace(
    /(https?:\/\/[^\s<]+)/g,
    '<a href="$1" target="_blank" rel="noopener noreferrer" class="text-xs text-gray-400 hover:text-cyan-400 underline break-all">$1</a>'
  )

  let lines = formatted.split('\n')
  let counter = 1
  let result = []

  for (let line of lines) {
    line = line.trim()
    if (!line) continue

    if (line.startsWith('* ')) {
      const lineText = line.substring(2)
      const escapedText = lineText.replace(/\\/g, '\\\\').replace(/'/g, "\\'").replace(/"/g, '&quot;')

      // Získáme aktuální stav hlasu pro tento bod (výchozí 0)
      const currentVote = feedbackState[summaryId]?.[counter] || 0

      // Třídy pro aktivní tlačítka
      const upClass = currentVote === 1 ? 'text-green-500' : 'text-gray-400 hover:text-green-400'
      const downClass = currentVote === -1 ? 'text-red-500' : 'text-gray-400 hover:text-red-400'

      result.push(`
        <div class="bg-gray-800 rounded-lg p-3 mb-2 border border-gray-600 flex justify-between items-start">
          <div class="flex-1">
            <span class="font-bold text-cyan-300 mr-1">${counter})</span> ${lineText}
          </div>
          <div class="flex gap-1 ml-2">
            <button onclick="window.sendFeedback(${summaryId}, ${counter}, 1, '${escapedText}')" class="${upClass}" title="Zajímá mě">
              <i class="fas fa-thumbs-up"></i>
            </button>
            <button onclick="window.sendFeedback(${summaryId}, ${counter}, -1, '${escapedText}')" class="${downClass}" title="Nezajímá mě">
              <i class="fas fa-thumbs-down"></i>
            </button>
          </div>
        </div>
      `)
      counter++
    } else {
      result.push(`
        <div class="bg-gray-800 rounded-lg p-3 mb-2 border border-gray-600">
          ${line}
        </div>
      `)
    }
  }
  return result.join('')
}

// Formátování chatových zpráv (jen **text** -> strong, URL -> odkazy)
const formatText = (text) => {
  if (!text) return ''
  
  let formatted = text.replace(/\[LINK_(\d+)\]/g, (match, num) => {
    const index = parseInt(num) - 1
    if (articles.value[index]) {
      const article = articles.value[index]
      const title = article.tx_title || article.title || 'Odkaz na článek'
      return `<a href="${article.link}" target="_blank" rel="noopener noreferrer" class="text-cyan-400 hover:underline">${title}</a>`
    }
    return match
  })
  
  formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong class="text-purple-400">$1</strong>')
  
  formatted = formatted.replace(
    /(https?:\/\/[^\s<]+)/g,
    '<a href="$1" target="_blank" rel="noopener noreferrer" class="text-cyan-400 hover:underline">$1</a>'
  )
  
  return formatted
}

// Editace analýzy
const editSummary = (s) => {
  editingSummaryId.value = s.id
  editingSummaryText.value = s.summary
  expandedSummary.value = s.id
}

const cancelEdit = () => {
  editingSummaryId.value = null
  editingSummaryText.value = ''
}

const saveSummary = async (id) => {
  try {
    await axios.put(`/api/sources/${sourceId}/summaries/${id}`, { summary: editingSummaryText.value })
    await loadData()
    editingSummaryId.value = null
    editingSummaryText.value = ''
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  }
}

const deleteSummary = async (id) => {
  if (!confirm('Opravdu smazat tuto analýzu?')) return
  try {
    await axios.delete(`/api/sources/${sourceId}/summaries/${id}`)
    await loadData()
    if (expandedSummary.value === id) expandedSummary.value = null
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  }
}

// Chat
const sendMessage = async () => {
  if (!chatInput.value.trim()) return
  const userMsg = chatInput.value
  chatMessages.value.push({ role: 'user', text: userMsg })
  chatInput.value = ''
  isChatLoading.value = true
  
  await nextTick()
  if (chatContainer.value) chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  
  try {
    const res = await axios.post(`/api/sources/${sourceId}/chat`, { message: userMsg })
    chatMessages.value.push({ role: 'ai', text: res.data.answer })
  } catch (err) {
    chatMessages.value.push({ role: 'ai', text: 'Chyba: ' + (err.response?.data?.detail || err.message) })
  } finally {
    isChatLoading.value = false
    await nextTick()
    if (chatContainer.value) chatContainer.value.scrollTop = chatContainer.value.scrollHeight
  }
}

const clearChatHistory = async () => {
  if (!confirm('Opravdu smazat celou historii chatu?')) return
  try {
    await axios.delete(`/api/sources/${sourceId}/chat/history`)
    chatMessages.value = []
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  }
}

// Strategie
const generateStrategy = async () => {
  isGeneratingStrategy.value = true
  strategyResult.value = ''
  try {
    const res = await axios.post(`/api/sources/${sourceId}/suggest-strategy`, { instruction: '' })
    strategyResult.value = res.data.strategy
    await loadData()
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  } finally {
    isGeneratingStrategy.value = false
  }
}

const deleteSource = async () => {
  if (!confirm('Opravdu smazat tento zdroj a všechny jeho články? Tato akce je nevratná.')) return
  try {
    await axios.delete(`/api/sources/${sourceId}`)
    window.location.href = '/sources'
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  }
}

// Feedback pro body analýzy
window.sendFeedback = async (summaryId, pointIndex, feedback, pointText) => {
  try {
    // 1. Uložíme na backend
    await axios.post(`/api/sources/${sourceId}/summaries/${summaryId}/feedback`, {
      point_index: pointIndex,
      feedback: feedback,
      point_text: pointText
    })

    // 2. Aktualizujeme lokální stav – toggle logika
    if (!feedbackState[summaryId]) feedbackState[summaryId] = {}
    
    // Pokud kliknu na to samé tlačítko, zruším hlas (0), jinak nastavím nový
    if (feedbackState[summaryId][pointIndex] === feedback) {
      feedbackState[summaryId][pointIndex] = 0
    } else {
      feedbackState[summaryId][pointIndex] = feedback
    }

    // 3. Vynutíme překreslení – stačí změnit expandedSummary na jinou hodnotu a zpět
    const current = expandedSummary.value
    expandedSummary.value = null
    await nextTick()
    expandedSummary.value = current

    // Volitelně: pokud chcete alert, nechte ho. Ale otravuje to.
    // alert('Hodnocení uloženo!')
    
  } catch (err) {
    alert('Chyba: ' + (err.response?.data?.detail || err.message))
  }
}

onMounted(() => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  loadData()
  loadArticles()
  loadChatHistory()
})
</script>