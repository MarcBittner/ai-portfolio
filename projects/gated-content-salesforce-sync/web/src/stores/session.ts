import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api } from '../api'
import type { Session } from '../types'

export const useSession = defineStore('session', () => {
  const user = ref<Session['user']>(null)
  const options = ref<Session['options']>({ org_types: [], states: [], job_functions: [] })
  const staff = computed(() => user.value?.role === 'staff')

  async function call(path: string, method = 'GET', body?: unknown) {
    const session = await api<Session>(path, method, body)
    user.value = session.user
    options.value = session.options
  }

  return {
    user,
    options,
    staff,
    load: () => call('session'),
    register: (form: object) => call('register', 'POST', form),
    login: (form: object) => call('login', 'POST', form),
    demoStaff: () => call('login/demo-staff', 'POST'),
    logout: () => call('logout', 'POST'),
  }
})
