<template>
  <div class="p-6 max-w-3xl">
    <h1 class="text-2xl font-bold mb-4">Nová kauza</h1>

    <form @submit.prevent="save" class="grid gap-3">
      <label>Název
        <input v-model="form.name" required class="input" />
      </label>

      <label>Popis / strategie
        <textarea v-model="form.cont" rows="3" class="input"></textarea>
      </label>

      <label>Klíčová slova (čárkou)
        <input v-model="form.keywords" class="input"  />
      </label>

      <label>Blacklist
        <input v-model="form.blacklist" class="input" placeholder="reklama, inzerce" />
      </label>

      <div class="grid grid-cols-2 gap-3">
        <label>Doména (site_filter)
          <input v-model="form.site_filter" class="input" placeholder="domena.cz" />
        </label>
        <label>Vyloučit domény
          <input v-model="form.site_exclude" class="input" placeholder="facebook.com" />
        </label>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <label>Typ
          <select v-model="form.type" class="input">
            <option value="unassigned">neurčeno</option>
            <option value="post">článek</option>
            <option value="shop">produkt</option>
          </select>
        </label>
        <label>Jazyk
          <input v-model="form.language" class="input" />
        </label>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <label>Min cena
          <input type="number" step="0.01" v-model.number="form.min_price" class="input" />
        </label>
        <label>Max cena
          <input type="number" step="0.01" v-model.number="form.max_price" class="input" />
        </label>
      </div>

      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="form.use_tor" />
        Použít Tor proxy
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="form.exclude_social" />
        Vyloučit sociální sítě
      </label>
      <label class="flex items-center gap-2">
        <input type="checkbox" v-model="form.exclude_catalogs" />
        Vyloučit katalogy
      </label>

      <div class="flex gap-2 mt-4">
        <button type="submit" class="bg-cyan-600 text-white px-4 py-2 rounded">
          Vytvořit
        </button>
        <router-link to="/causes" class="px-4 py-2 border rounded">Zpět</router-link>
      </div>
    </form>
  </div>
</template>

<script setup>
import { reactive } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()
const token = localStorage.getItem('token')

const form = reactive({
  name: '',
  cont: '',
  type: 'shop',
  language: 'cs-CZ',
  ai_strategy: '',
  keywords: '',
  blacklist: '',
  site_filter: '',
  site_exclude: '',
  custom_date: '',
  since_year: 0,
  min_price: 0,
  max_price: 0,
  models: '',
  use_tor: true,
  exclude_social: true,
  exclude_catalogs: false,
})

async function save() {
  const r = await fetch('/api/causes', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`
    },
    body: JSON.stringify(form)
  })
  if (r.ok) router.push('/causes')
  else alert('Chyba: ' + await r.text())
}
</script>

<style scoped>
@reference "tailwindcss";

.input {
  @apply border rounded px-2 py-1 w-full;
}
</style>