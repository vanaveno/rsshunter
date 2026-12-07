<template>
  <div class="p-6">
    <div class="flex justify-between items-center mb-4">
      <h1 class="text-2xl font-bold">Kauzy</h1>
      <router-link to="/causes/add"
        class="bg-cyan-600 text-white px-4 py-2 rounded hover:bg-cyan-700">
        + Přidat kauzu
      </router-link>
    </div>

    <div v-if="loading" class="text-gray-500">Načítám…</div>

    <div v-else class="grid gap-3">
      <div v-for="c in causes" :key="c.id"
        class="border rounded p-4 flex justify-between items-center hover:bg-gray-50">
        <div>
          <div class="font-semibold text-lg">{{ c.name }}</div>
          <div class="text-sm text-gray-500">
            {{ c.type }} · {{ c.language }} · {{ c.total_count }} článků
            ({{ c.ono_count }} ✓)
          </div>
        </div>
        <div class="flex gap-2">
          <router-link :to="`/causes/${c.id}/detail`"
            class="px-3 py-1 bg-blue-500 text-white rounded text-sm">Detail</router-link>
          <router-link :to="`/causes/${c.id}/edit`"
            class="px-3 py-1 bg-gray-500 text-white rounded text-sm">Upravit</router-link>
          <button @click="remove(c.id)"
            class="px-3 py-1 bg-red-500 text-white rounded text-sm">Smazat</button>
        </div>
      </div>

      <div v-if="!causes.length" class="text-gray-500 text-center py-8">
        Zatím žádné kauzy. Vytvořte první!
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'

const causes = ref([])
const loading = ref(true)
const router = useRouter()
const token = localStorage.getItem('token')

async function load() {
  loading.value = true
  const r = await fetch('/api/causes', {
    headers: { Authorization: `Bearer ${token}` }
  })
  causes.value = r.ok ? await r.json() : []
  loading.value = false
}

async function remove(id) {
  if (!confirm('Smazat kauzu?')) return
  await fetch(`/api/causes/${id}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` }
  })
  load()
}

onMounted(load)
</script>