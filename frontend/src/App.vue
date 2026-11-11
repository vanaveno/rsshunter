<template>
  <div class="min-h-screen bg-gray-900 text-white">
    <Navbar v-if="$route.path !== '/login'" />
    <router-view />
  </div>
</template>

<script setup>
import Navbar from './components/Navbar.vue'
</script>