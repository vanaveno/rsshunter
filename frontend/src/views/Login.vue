<template>
  <div class="min-h-screen flex items-center justify-center bg-gray-900 p-4">
    <div class="bg-gray-800 p-6 sm:p-8 rounded-lg shadow-xl w-full max-w-md">
      <h1 class="text-2xl font-bold text-cyan-400 mb-6 text-center">rssHunter</h1>
      <form @submit.prevent="login">
        <input 
          v-model="email" 
          type="email" 
          placeholder="E-mail" 
          class="w-full p-3 mb-4 bg-gray-700 text-white rounded border border-gray-600 focus:border-cyan-500 outline-none"
          required
        >
        <input 
          v-model="password" 
          type="password" 
          placeholder="Heslo" 
          class="w-full p-3 mb-6 bg-gray-700 text-white rounded border border-gray-600 focus:border-cyan-500 outline-none"
          required
        >
        <button 
          type="submit" 
          class="w-full bg-cyan-600 hover:bg-cyan-500 text-white font-bold py-3 rounded transition"
        >
          Přihlásit se
        </button>
      </form>
      <p v-if="error" class="text-red-400 mt-4 text-sm text-center">{{ error }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'

const email = ref('')
const password = ref('')
const error = ref('')
const router = useRouter()

const login = async () => {
  try {
    const res = await axios.post('/api/login', {
      email: email.value,
      password: password.value
    })
    localStorage.setItem('token', res.data.access_token)
    router.push('/')
  } catch (err) {
    error.value = 'Špatné přihlašovací údaje'
  }
}
</script>