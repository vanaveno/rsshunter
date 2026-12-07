import { createRouter, createWebHistory } from 'vue-router'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import Posts from '../views/Posts.vue'
import PostDetail from '../views/PostDetail.vue'
import Sources from '../views/Sources.vue'
import SourceAdd from '../views/SourceAdd.vue'
import SourceEdit from '../views/SourceEdit.vue'
import SourceDetail from '../views/SourceDetail.vue' 
import Causes from '../views/Causes.vue'
import CauseAdd from '../views/CauseAdd.vue'
import CauseEdit from '../views/CauseEdit.vue'
import CauseDetail from '../views/CauseDetail.vue'

const routes = [
  { path: '/login', component: Login, meta: { public: true } },
  { path: '/', component: Dashboard },
  { path: '/posts', component: Posts },
  { path: '/posts/:id', component: PostDetail },
  { path: '/sources', component: Sources },
  { path: '/sources/add', component: SourceAdd },
  { path: '/sources/:id/edit', component: SourceEdit },
  { path: '/sources/:id/detail', component: SourceDetail }, // <-- PŘIDÁNO
  { path: '/:pathMatch(.*)*', redirect: '/' },
  { path: '/causes', component: Causes },
  { path: '/causes/add', component: CauseAdd },
  { path: '/causes/:id/edit', component: CauseEdit },
  { path: '/causes/:id/detail', component: CauseDetail },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// Navigační guard – bez tokenu jen na /login
router.beforeEach((to, from, next) => {
  const token = localStorage.getItem('token')
  if (!to.meta.public && !token) {
    return next('/login')
  }
  if (to.path === '/login' && token) {
    return next('/')
  }
  next()
})

export default router