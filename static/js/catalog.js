import { api } from './api.js'
import {
  ask,
  attempts,
  button,
  empty,
  find,
  icon,
  notify,
  percent,
  points,
  questions,
  run,
  template,
} from './ui.js'

function historyFor(data, quiz) {
  return data.results.filter((result) => result.quiz_id === quiz.id)
}

async function begin(q) {
  if (q.pending) {
    location.hash = 'attempt/' + q.pending
    return
  }
  const info = `${questions(q.count)} · ${points(q.total)}. Время на прохождение — ${q.minutes} мин. По истечении времени система проверит сохранённые ответы.`
  if (await ask(q.title, info, 'Начать тест')) {
    const attempt = await api('start', { id: q.id })
    location.hash = 'attempt/' + attempt.id
  }
}

async function archive(q, afterChange) {
  const confirm = q.active ? 'Убрать в архив' : 'Опубликовать'
  const note = q.active
    ? 'Студенты смогут завершить начатые попытки. Все результаты сохранятся.'
    : 'Студенты снова увидят этот тест.'
  if (!(await ask(q.title, note, confirm))) return
  await api('archive', { id: q.id })
  q.active = q.active ? 0 : 1
  afterChange()
  notify(q.active ? 'Тест опубликован' : 'Тест перенесён в архив')
}

async function deleteQuiz(q, data, afterChange) {
  const title = `Удалить тест «${q.title}»?`
  const note =
    'Все вопросы, ответы и результаты студентов по этому тесту будут удалены. Восстановить их не получится.'
  if (!(await ask(title, note, 'Удалить тест', { danger: true }))) return
  await api('delete', { id: q.id, title: q.title })
  data.quizzes = data.quizzes.filter((quiz) => quiz.id !== q.id)
  data.results = data.results.filter((result) => result.quiz_id !== q.id)
  afterChange()
  notify('Тест удалён')
}

let view = 'tiles'

function setupView(page) {
  const control = template('view-switch')
  const buttons = [...control.children]
  function choose(mode) {
    view = mode
    find('.list-slot', page).dataset.view = mode
    for (const item of buttons) {
      item.setAttribute('aria-pressed', String(mode === item.dataset.view))
    }
  }
  for (const item of buttons) item.onclick = () => choose(item.dataset.view)
  find('.view-slot', page).append(control)
  choose(view)
}

function artwork(q) {
  if (q.theme === 'algorithm') return q.title.includes('сортиров') ? 'sort' : 'stack'
  if (q.theme === 'quality') return q.title.includes('эквивалентности') ? 'ruler' : 'bug'
  return ['network', 'hardware'].includes(q.theme) ? q.theme : 'general'
}

function fillMeta(root, q) {
  find('.count', root).textContent = questions(q.count)
  find('.minutes', root).textContent = q.minutes + ' мин'
}

function quizLine(q, data, afterChange) {
  const line = template('quiz-line')
  const history = historyFor(data, q)
  const status = find('.status', line)
  const action = find('.row-action', line)
  line.dataset.art = artwork(q)
  find('h3', line).textContent = q.title
  find('small', line).textContent = data.subjects[q.theme] || 'Другие дисциплины'
  fillMeta(line, q)
  if (data.teacher) {
    status.textContent = attempts(history.length)
    find('span', action).textContent = 'Результаты'
    action.onclick = () => (location.hash = 'reports/' + q.id)
    find('.quiz-tools', line).hidden = false
    const toggle = find('.archive', line)
    toggle.replaceChildren(icon(q.active ? 'archive' : 'refresh'))
    toggle.title = q.active ? 'В архив' : 'Восстановить'
    toggle.setAttribute('aria-label', toggle.title + ' — ' + q.title)
    toggle.onclick = () => run(() => archive(q, afterChange), toggle)
    const remove = find('.delete-quiz', line)
    remove.setAttribute('aria-label', remove.title + ' — ' + q.title)
    remove.onclick = () => run(() => deleteQuiz(q, data, afterChange), remove)
  } else {
    action.onclick = () => run(() => begin(q), action)
    if (q.pending) {
      status.classList.add('pending')
      status.textContent = 'В процессе'
      find('span', action).textContent = 'Продолжить'
    } else if (history.length) {
      status.classList.add('passed')
      status.textContent = 'Лучший ' + Math.max(...history.map(percent)) + '%'
      find('span', action).textContent = 'Повторить'
    } else {
      status.hidden = true
      find('span', action).textContent = 'Начать'
    }
  }
  action.setAttribute('aria-label', find('span', action).textContent + ' — ' + q.title)
  return line
}

function showList(target, quizzes, data, refresh, message) {
  if (!quizzes.length) return empty(target, message)
  target.replaceChildren(...quizzes.map((quiz) => quizLine(quiz, data, refresh)))
}

function summary(root, data, quizzes) {
  if (data.teacher) {
    root.hidden = true
    return
  }
  const count = quizzes.length
  const completed = quizzes.filter((q) => historyFor(data, q).length > 0).length
  find('strong', root).textContent = `${completed} из ${count}`
  const bar = find('progress', root)
  bar.max = count || 1
  bar.value = completed
}

function feature(root, q, data) {
  const action = find('button', root)
  if (data.teacher) {
    const results = data.results.filter((row) => row.active)
    const total = results.reduce((sum, r) => sum + r.score / r.total, 0)
    const average = results.length
      ? Math.round((total * 100) / results.length) + '%'
      : '—'
    find('.kicker span', root).textContent = 'По текущим тестам'
    find('h2', root).textContent = 'Результаты группы'
    find('.meta', root).textContent =
      attempts(results.length) + '  ·  Средний результат ' + average
    find('span', action).textContent = 'Открыть аналитику'
    action.onclick = () => (location.hash = 'reports')
    return
  }
  if (!q) {
    root.hidden = true
    return
  }
  const subject = data.subjects[q.theme] || 'Другие дисциплины'
  const done = historyFor(data, q).length > 0
  const label = q.pending ? 'В процессе' : done ? 'Для повторения' : 'Следующий тест'
  find('.kicker span', root).textContent = label + '  ·  ' + subject
  find('h2', root).textContent = q.title
  find('h2', root).classList.toggle('long', q.title.length > 24)
  fillMeta(root, q)
  find('.points', root).textContent = points(q.total)
  find('span', action).textContent = q.pending
    ? 'Продолжить'
    : done
      ? 'Пройти ещё раз'
      : 'Начать тест'
  action.onclick = () => run(() => begin(q), action)
}

function greetingName(name) {
  if (name === 'Михайлов Сергей') return 'Сергей'
  return name.split(' ')[0]
}

export function overview(root, data) {
  const page = template('overview')
  root.replaceChildren(page)
  const active = data.quizzes.filter((q) => q.active || q.pending)
  const first =
    active.find((q) => q.pending) ||
    active.find((q) => !historyFor(data, q).length) ||
    active[0]
  find('h1', root).textContent = data.teacher
    ? 'Кабинет преподавателя'
    : 'Привет, ' + greetingName(data.user.name) + '!'
  find('.create', root).hidden = !data.teacher
  feature(find('.feature', root), first, data)
  summary(find('.progress-link', root), data, active)
  find('.see-all', root).hidden = active.length <= 6
  setupView(page)
  find('#list-title', root).textContent = data.teacher
    ? 'Опубликованные тесты'
    : 'Доступные тесты'
  showList(
    find('.list-slot', root),
    active.slice(0, 6),
    data,
    () => overview(root, data),
    'Нет опубликованных тестов.',
  )
}

export function catalog(root, data, subject, archived = false) {
  const page = template('catalog')
  root.replaceChildren(page)
  setupView(page)
  find('h1', page).textContent = archived
    ? 'Архив тестов'
    : data.subjects[subject] || (data.teacher ? 'Мои тесты' : 'Все тесты')
  find('.create', page).hidden = !data.teacher || archived
  const search = find('input', page)
  const tabs = find('.tabs', page)
  const filters = data.teacher
    ? ['Все', 'С попытками', 'Без попыток']
    : ['Все', 'Не начаты', 'В процессе', 'Пройдены']
  let selected = 0
  function display() {
    const term = search.value.toLowerCase().trim()
    const rows = data.quizzes.filter((q) => {
      if (archived ? q.active : !q.active && !q.pending) return false
      if (subject && (data.subjects[q.theme] ? q.theme : 'general') !== subject)
        return false
      const text = q.title + ' ' + (data.subjects[q.theme] || 'Другие дисциплины')
      if (!text.toLowerCase().includes(term)) return false
      const done = historyFor(data, q).length > 0
      if (data.teacher) return [true, done, !done][selected]
      return [true, !done && !q.pending, Boolean(q.pending), done][selected]
    })
    for (const [i, tab] of [...tabs.children].entries()) {
      tab.setAttribute('aria-pressed', String(i === selected))
    }
    showList(
      find('.list-slot', page),
      rows,
      data,
      display,
      'Тестов по этим условиям нет.',
    )
  }
  filters.forEach((label, i) =>
    tabs.append(
      button(label, () => {
        selected = i
        display()
      }),
    ),
  )
  search.oninput = display
  display()
}
