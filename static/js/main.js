import { api } from './api.js'
import { all, empty, find, notify, run, template } from './ui.js'
import { showLogin } from './login.js'
import { overview, catalog } from './catalog.js'
import { builder } from './builder.js'
import { attempt } from './attempt.js'
import { reports, review } from './reports.js'

let activeRoute = ''
let page = {}
let navigationNumber = 0
let ignoreGuard = false

function reset() {
  navigationNumber++
  page.dispose?.()
  page = {}
  activeRoute = ''
  history.replaceState(null, '', location.pathname)
  showLogin((userData) => run(() => navigate('overview', userData)))
}

async function canLeave() {
  if (!page.guard || ignoreGuard) return true
  return page.guard()
}

async function logout() {
  if (!(await canLeave())) return
  await api('logout')
  reset()
}

function layout(data, title, selected) {
  const shell = template('layout')
  const user = data.user
  find('#app').replaceChildren(shell)
  document.title = title + ' · QuizSpace'
  find('#name').textContent = user.name
  find('#initials').title = user.name
  find('#initials').textContent = user.name
    .split(' ')
    .map((s) => s[0])
    .join('')
  find('#role').textContent = data.teacher ? 'Преподаватель' : 'Студент'
  find('#logout').onclick = () => run(logout)
  if (data.teacher) {
    find('#catalog-label').textContent = 'Мои тесты'
    find('#reports-label').textContent = 'Аналитика'
    find('a[href="#archive"]').hidden = false
  }

  for (const item of all('nav a')) {
    if (item.hash === '#' + selected) item.setAttribute('aria-current', 'page')
  }
  return find('#page')
}

async function navigate(route, provided, force = false) {
  if (!provided && !force && !(await canLeave())) {
    history.replaceState(null, '', '#' + activeRoute)
    return
  }
  const sequence = ++navigationNumber
  const data = provided || (await api('home'))
  if (sequence !== navigationNumber) return
  data.teacher = data.user.role === 'teacher'
  const [name, param] = route.split('/')
  const names = {
    overview: 'Обзор',
    catalog: data.subjects[param] || (data.teacher ? 'Мои тесты' : 'Все тесты'),
    archive: 'Архив',
    reports: data.teacher ? 'Аналитика' : 'Мои результаты',
    builder: 'Новый тест',
    attempt: 'Прохождение теста',
    review: 'Разбор ответов',
  }
  if (
    !Object.hasOwn(names, name) ||
    (!data.teacher && ['builder', 'archive'].includes(name))
  ) {
    return navigate('overview', data, true)
  }

  page.dispose?.()
  page = {}
  ignoreGuard = false
  activeRoute = route
  if (location.hash !== '#' + route) history.replaceState(null, '', '#' + route)
  const selected =
    { builder: 'catalog', review: 'reports', attempt: 'catalog' }[name] || name
  const root = layout(data, names[name], selected)
  window.scrollTo(0, 0)
  switch (name) {
    case 'overview':
      return overview(root, data)
    case 'catalog':
      return catalog(root, data, param)
    case 'archive':
      return catalog(root, data, null, true)
    case 'builder':
      page = builder(root, data)
      return
    case 'reports':
      return reports(root, data, param)
    case 'attempt':
    case 'review': {
      const result = await api('detail', { id: Number(param) })
      if (sequence !== navigationNumber) return
      if (result.finished) {
        return review(root, result)
      }
      page = attempt(root, result, (finished) => {
        if (sequence !== navigationNumber) return
        ignoreGuard = true
        history.replaceState(null, '', '#review/' + finished.id)
        run(() => navigate('review/' + finished.id, null, true))
      })
    }
  }
}

function render() {
  const route = location.hash.slice(1) || 'overview'
  navigate(route).catch((error) => {
    if (!find('#page')) return
    if (activeRoute !== route) {
      history.replaceState(null, '', '#' + activeRoute)
      notify(error.message)
    } else {
      empty(find('#page'), error.message)
    }
  })
}

window.addEventListener('hashchange', render)
window.addEventListener('session-ended', reset)
window.addEventListener('beforeunload', (event) => {
  if (page.isDirty?.()) {
    event.preventDefault()
    event.returnValue = true
  }
})
api('home')
  .then((data) => navigate(location.hash.slice(1) || 'overview', data))
  .catch((error) => {
    if (!find('#credentials')) {
      reset()
      notify(error.message)
    }
  })
