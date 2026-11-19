<template>
  <nav class="bg-gray-800 border-b border-gray-700 px-4 py-3 flex flex-col sm:flex-row items-center justify-between gap-4">
    <router-link to="/" class="text-xl font-bold text-cyan-400">rssHunter</router-link>
    
    <div class="flex flex-wrap items-center justify-center gap-4 text-sm font-bold">
      <router-link to="/" class="text-gray-300 hover:text-white transition flex items-center gap-1 opacity-70 hover:opacity-100">
        <i class="fas fa-home text-xs"></i> Dashboard
      </router-link>
      <router-link to="/posts" class="text-gray-300 hover:text-white transition flex items-center gap-1 opacity-70 hover:opacity-100">
        <i class="fas fa-newspaper text-xs"></i> Články
      </router-link>
      <router-link to="/causes" class="text-gray-300 hover:text-white transition flex items-center gap-1 opacity-70 hover:opacity-100">
        <i class="fas fa-folder-open text-xs"></i> Kauzy
      </router-link>
      <router-link to="/sources" class="text-gray-300 hover:text-white transition flex items-center gap-1 opacity-70 hover:opacity-100">
        <i class="fas fa-rss text-xs"></i> Zdroje
      </router-link>
      <button @click="logout" class="text-gray-400 hover:text-red-400 transition flex items-center gap-1 text-sm opacity-70 hover:opacity-100">
        <i class="fas fa-sign-out-alt text-xs"></i> Odhlásit
      </button>
    </div>
  </nav>
</template>

<script setup>
import { useRouter } from 'vue-router'
const router = useRouter()
const logout = () => {
  localStorage.removeItem('token')
  router.push('/login')
}
</script>