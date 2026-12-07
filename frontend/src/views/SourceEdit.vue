<template>
  <div class="min-h-screen bg-gray-900 text-white p-4 sm:p-8">
    <div class="flex flex-col sm:flex-row justify-between items-center mb-8 gap-4">
      <h1 class="text-2xl font-bold text-cyan-400">Editovat zdroj</h1>
      <router-link to="/sources" class="bg-gray-700 hover:bg-gray-600 px-4 py-2 rounded text-sm">Zpět</router-link>
    </div>

    <div class="bg-gray-800 rounded-lg p-4 sm:p-6">
      <form @submit.prevent="saveSource" class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div><label class="block text-gray-400 mb-1">Název *</label><input v-model="form.name" type="text" required class="w-full bg-gray-700 p-2 rounded border border-gray-600"></div>
        <div><label class="block text-gray-400 mb-1">Doména *</label><input v-model="form.domain" type="text" required class="w-full bg-gray-700 p-2 rounded border border-gray-600"></div>
        <div><label class="block text-gray-400 mb-1">URL feedu (RSS)</label><input v-model="form.feed_xml" type="text" class="w-full bg-gray-700 p-2 rounded border border-gray-600"></div>
        <div><label class="block text-gray-400 mb-1">Base URL</label><input v-model="form.base_url" type="text" class="w-full bg-gray-700 p-2 rounded border border-gray-600"></div>
        <div><label class="block text-gray-400 mb-1">Jazyk (kód, např. cs, en, no)</label><input v-model="form.language" type="text" placeholder="cs-CZ" class="w-full bg-gray-700 p-2 rounded border border-gray-600"></div>
        <div><label class="block text-gray-400 mb-1">Typ</label><select v-model="form.type" class="w-full bg-gray-700 p-2 rounded border border-gray-600"><option value="news">Zprávy</option><option value="shop">E-shop</option><option value="blog">Blog</option><option value="review">Recenze-blog</option></select></div>
        <div><label class="block text-gray-400 mb-1">Šablona</label><select v-model="form.template" class="w-full bg-gray-700 p-2 rounded border border-gray-600"><option value="standard">Standardní</option><option value="szn">SZN</option></select></div>
        <div><label class="block text-gray-400 mb-1">Barva zdroje</label><div class="flex items-center gap-2"><input v-model="form.brand_color" type="color" class="w-12 h-10 bg-gray-700 rounded border border-gray-600 cursor-pointer"><input v-model="form.brand_color" type="text" placeholder="#06b6d4" class="flex-1 bg-gray-700 p-2 rounded border border-gray-600"></div></div>
        <div class="flex items-center"><input v-model="form.is_active" type="checkbox" id="is_active" class="mr-2"><label for="is_active" class="text-gray-400">Aktivní</label></div>
        <div class="md:col-span-2 flex flex-col sm:flex-row gap-4 mt-4">
          <button type="submit" class="bg-cyan-600 hover:bg-cyan-500 px-6 py-2 rounded font-bold w-full sm:w-auto">Uložit změny</button>
          <router-link to="/sources" class="bg-gray-600 hover:bg-gray-500 px-6 py-2 rounded text-center w-full sm:w-auto">Zrušit</router-link>
        </div>
      </form>
      <p v-if="error" class="text-red-400 mt-4">{{ error }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import axios from 'axios'

const router = useRouter()
const route = useRoute()
const error = ref('')

const form = ref({ name: '', domain: '', feed_xml: '', base_url: '', language: 'cs-CZ', type: 'news', template: 'standard', brand_color: '#06b6d4', is_active: true })

onMounted(async () => {
  axios.defaults.headers.common['Authorization'] = `Bearer ${localStorage.getItem('token')}`
  try {
    const res = await axios.get(`/api/sources/${route.params.id}`)
    const d = res.data
    form.value = { name: d.name ?? '', domain: d.domain ?? '', feed_xml: d.feed_xml ?? '', base_url: d.base_url ?? '', language: d.language ?? 'cs-CZ', type: d.type ?? 'news', template: d.template ?? 'standard', brand_color: d.brand_color || '#06b6d4', is_active: d.is_active ?? true }
  } catch (err) {
    error.value = 'Nepodařilo se načíst zdroj.'
  }
})

const saveSource = async () => {
  try {
    await axios.put(`/api/sources/${route.params.id}`, form.value)
    router.push('/sources')
  } catch (err) {
    error.value = 'Chyba: ' + (err.response?.data?.detail || err.message)
  }
}
</script>