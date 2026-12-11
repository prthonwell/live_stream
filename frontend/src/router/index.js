// 前端路由与登录/管理员守卫。
import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'), meta: { guest: true } },
  { path: '/streams', name: 'streams', component: () => import('../views/StreamPlazaView.vue'), meta: { requiresAuth: true } },
  {
    path: '/streams/:id/play',
    name: 'stream-play',
    component: () => import('../views/StreamPlayView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/users',
    name: 'users',
    component: () => import('../views/UserManageView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/rooms',
    name: 'admin-rooms',
    component: () => import('../views/AdminRoomsView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/publish',
    name: 'publish-streams',
    component: () => import('../views/PublishStreamsView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/admin/media',
    redirect: '/publish',
  },
  {
    path: '/help',
    name: 'help',
    component: () => import('../views/HelpDocsView.vue'),
    meta: { requiresAuth: true },
  },
  { path: '/', redirect: '/streams' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  const user = useUserStore()
  if (to.meta.requiresAuth && !user.isLoggedIn) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.meta.requiresAdmin && !user.isAdmin) {
    return { path: '/streams' }
  }
  if (to.meta.guest && user.isLoggedIn) {
    return { path: '/streams' }
  }
  return true
})

export default router
