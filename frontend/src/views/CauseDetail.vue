<template>
  <div class="p-6">
    <router-link to="/causes" class="text-sm text-cyan-600">← Zpět na kauzy</router-link>
    <h1 class="text-2xl font-bold mt-2">{{ cause?.name }}</h1>
    <p class="text-gray-500 mb-4">{{ cause?.keywords }}</p>

    <div class="flex gap-2 mb-4">
      <button @click="runSearch" :disabled="running"
        class="bg-green-600 text-white px-4 py-2 rounded disabled:opacity-50">
        {{ running ? 'Hledám…' : 'Spustit vyhledávání' }}
      </button>
    </div>

    <h2 class="text-xl font-semibold mt-6 mb-2">Produkty a vývoj cen</h2>

    <div v-if="loadingPrices" class="text-gray-500">Načítám ceny…</div>

    <div v-for="p in priceGroups" :key="p.product_key"
      class="border rounded p-4 mb-4">
      <div class="flex justify-between items-start">
        <div>
          <div class="font-semibold">{{ p.product_key }}</div>
          <a :href="p.product_url" target="_blank"
            class="text-sm text-cyan-600 underline">{{ p.product_url }}</a>
        </div>
        <div class="text-right">
          <div class="text-2xl font-bold">
            {{ lastPrice(p) }} {{ p.currency }}
          </div>
          <div class="text-xs text-gray-500">poslední měření</div>
        </div>
      </div>

      <!-- Jednoduchý SVG graf -->
      <svg :viewBox="`0 0 ${chartW} ${chartH}`" class="w-full h-32 mt-3">
        <polyline
          :points="polyline(p.points)"
          fill="none" stroke="#06b6d4" stroke-width="2" />
        <circle v-for="(pt, i) in p.points" :key="i"
          :cx="x(i, p.points.length)" :cy="y(pt.price, p.points)"
          r="3" fill="#06b6d4" />
      </svg>
      <div class="text-xs text-gray-500 flex justify-between">
        <span>{{ p.points[0]?.measured_at.slice(0,10) }}</span>
        <span>{{ p.points[p.points.length-1]?.measured_at.slice(0,10) }}</span>
      </div>
    </div>

    <div v-if="!priceGroups.length && !loadingPrices" class="text-gray-500">
      Zatím žádná naměřená cena. Spusťte vyhledávání.
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRoute } from 'vue-router'

const route = useRoute()
const token = localStorage.getItem('token')
const cause = ref(null)
const priceGroups = ref([])
const loadingPrices = ref(true)
const running = ref(false)

const chartW = 600
const chartH = 100

function x(i, n) { return n <= 1 ? chartW/2 : (i/(n-1))*chartW }
function y(price, points) {
  const ps = points.map(p => p.price)
  const min = Math.min(...ps), max = Math.max(...ps)
  if (max === min) return chartH/2
  return chartH - ((price-min)/(max-min))*(chartH-10) - 5
}
function polyline(points) {
  return points.map((p,i) => `${x(i, points.length)},${y(p.price, points)}`).join(' ')
}
function lastPrice(g) {
  return g.points[g.points.length-1]?.price.toFixed(2) ?? '-'
}

async function loadCause() {
  const r = await fetch(`/api/causes/${route.params.id}`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  cause.value = r.ok ? await r.json() : null
}

async function loadPrices() {
  loadingPrices.value = true
  const r = await fetch(`/api/causes/${route.params.id}/price-history?days=365`, {
    headers: { Authorization: `Bearer ${token}` }
  })
  priceGroups.value = r.ok ? await r.json() : []
  loadingPrices.value = false
}

async function runSearch() {
  running.value = true
  try {
    await fetch(`/xng/cause/${route.params.id}/sync`, {
      headers: { Authorization: `Bearer ${token}` }
    })
  } finally {
    running.value = false
    loadPrices()
  }
}

onMounted(() => {
  loadCause()
  loadPrices()
})
</script>