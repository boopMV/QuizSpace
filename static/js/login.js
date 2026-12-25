import { api } from './api.js'
import { template, find, all, icon } from './ui.js'

const demoAccounts = {
  teacher: { login: 'teacher', password: 'space2026' },
  student: { login: 'student', password: 'quiz2026' },
}

export function showLogin(onLogin) {
  const page = template('login')
  const form = find('form', page)
  const eye = find('#eye', page)
  document.title = 'Вход · QuizSpace'
  find('#app').replaceChildren(page)

  eye.onclick = () => {
    const input = form.elements.password
    const reveal = input.type === 'password'
    input.type = reveal ? 'text' : 'password'
    eye.setAttribute('aria-label', reveal ? 'Скрыть пароль' : 'Показать пароль')
    find('i', eye).replaceChildren(icon(reveal ? 'hide' : 'eye'))
    input.focus()
  }

  async function enter(data) {
    const buttons = all('button', page)
    find('.error', page).textContent = ''
    buttons.forEach((b) => (b.disabled = true))
    try {
      const dashboard = await api('login', data)
      onLogin(dashboard)
    } catch (error) {
      find('.error', page).textContent = error.message
    } finally {
      buttons.forEach((b) => (b.disabled = false))
    }
  }

  form.onsubmit = (event) => {
    event.preventDefault()
    enter(Object.fromEntries(new FormData(form)))
  }
  for (const button of all('[data-role]', page)) {
    button.onclick = () => enter(demoAccounts[button.dataset.role])
  }
}
