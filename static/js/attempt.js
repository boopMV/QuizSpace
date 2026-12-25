import { api } from './api.js'
import { ask, button, clock, find, all, notify, points, template } from './ui.js'

function answered(value) {
  return typeof value === 'string' ? Boolean(value.trim()) : Boolean(value?.length)
}

function renderAnswers(box, question, value, onChange) {
  box.replaceChildren()
  if (question.kind === 'text') {
    const field = template('free-text')
    field.value = value || ''
    field.oninput = () => onChange(field.value)
    box.append(field)
    return
  }
  question.options.forEach((text, index) => {
    const row = template('variant')
    find('b', row).textContent = 'АБВГДЕЖЗ'[index]
    const input = find('input', row)
    input.type = question.kind === 'one' ? 'radio' : 'checkbox'
    input.checked = value?.includes(index) || false
    input.value = index
    find('span', row).textContent = text
    input.onchange = () =>
      onChange(all('input:checked', box).map((node) => Number(node.value)))
    box.append(row)
  })
}

export function attempt(root, data, onComplete) {
  const page = template('attempt')
  root.replaceChildren(page)
  const { id, questions, answers } = data
  find('h1', page).textContent = data.title
  const status = find('#save-status', page)
  const total = questions.length
  const completed = () => questions.filter((q) => answered(answers[q.id])).length
  let current = Math.max(
    0,
    questions.findIndex((q) => !answered(answers[q.id])),
  )
  let stopAt = performance.now() + data.remaining * 1000
  let pending = Promise.resolve()
  let revision = 0
  let finished = false
  let busy = false
  let retryAt = 0

  function finish(result) {
    if (finished) return
    finished = true
    clearInterval(timer)
    if (find('#dialog').open) find('#dialog').close('cancel')
    onComplete(result)
  }

  function save() {
    const number = ++revision
    status.textContent = 'Сохранение…'
    pending = pending.then(async () => {
      if (finished || number !== revision) return
      try {
        const result = await api('save', { id, answers })
        if (result.finished) {
          finish(result)
          return
        }
        stopAt = Math.min(stopAt, performance.now() + result.remaining * 1000)
        if (number === revision) status.textContent = 'Ответы сохранены'
      } catch {
        status.textContent = 'Ответы не сохранены. Проверьте соединение.'
      }
    })
  }

  function progress() {
    const count = completed()
    find('#counter', page).textContent = `Отвечено: ${count} из ${total}`
    const bar = find('progress', page)
    bar.max = total
    bar.value = count
    all('#numbers button', page).forEach((item, i) => {
      const done = answered(answers[questions[i].id])
      item.classList.toggle('answered', done)
      item.title = done ? 'Есть ответ' : 'Без ответа'
      item.setAttribute('aria-current', String(current === i))
    })
  }

  function display(index) {
    current = index
    const numbers = find('#numbers', page)
    const target = numbers.children[index]
    if (
      target.offsetTop < numbers.scrollTop ||
      target.offsetTop + target.offsetHeight > numbers.scrollTop + numbers.clientHeight
    ) {
      numbers.scrollTop = target.offsetTop
    }
    const q = questions[current]
    find('.kicker', page).textContent = `Вопрос ${current + 1} из ${total}`
    find('.reward', page).textContent = points(q.points)
    find('h2', page).textContent = q.prompt
    const help = {
      one: 'Выберите один вариант',
      many: 'Выберите все верные варианты',
      text: 'Введите короткий ответ',
    }
    find('#help', page).textContent = help[q.kind]
    renderAnswers(find('#response', page), q, answers[q.id], (value) => {
      answers[q.id] = value
      progress()
      save()
    })
    find('#previous', page).disabled = current === 0
    find('#finish', page).hidden = current === total - 1
    find('#next span', page).textContent = current === total - 1 ? 'Завершить' : 'Далее'
    progress()
    if (page.getBoundingClientRect().top < 0) page.scrollIntoView()
  }

  async function submit(expired = false) {
    if (busy || finished) return
    busy = true
    page.inert = true
    try {
      await pending
      if (!finished) finish(await api('finish', { id, answers: expired ? {} : answers }))
    } catch (error) {
      notify(error.message)
      retryAt = performance.now() + 4000
    } finally {
      busy = false
      if (!finished) page.inert = false
    }
  }

  async function confirmSubmit() {
    const missed = total - completed()
    const message = missed
      ? `Пропущено вопросов: ${missed}. За них начисляется 0 баллов.`
      : 'После проверки изменить ответы уже нельзя.'
    if (await ask('Завершить тест?', message, 'Завершить')) submit()
  }

  function tick() {
    const seconds = Math.max(0, Math.ceil((stopAt - performance.now()) / 1000))
    find('.timer b', page).textContent = clock(seconds)
    find('.timer', page).classList.toggle('urgent', seconds <= 60)
    if (!seconds && performance.now() >= retryAt) submit(true)
  }

  questions.forEach((_, i) => {
    const jump = button(String(i + 1), () => display(i))
    jump.setAttribute('aria-label', 'Вопрос ' + (i + 1))
    find('#numbers', page).append(jump)
  })
  find('#previous', page).onclick = () => display(current - 1)
  find('#next', page).onclick = () =>
    current === total - 1 ? confirmSubmit() : display(current + 1)
  find('#finish', page).onclick = confirmSubmit
  find('.leave', page).onclick = () => (location.hash = 'catalog')
  display(current)
  const timer = setInterval(tick, 250)
  tick()

  return {
    async guard() {
      if (finished) return true
      if (
        busy ||
        !(await ask(
          'Выйти из теста?',
          'Таймер продолжит отсчёт. Можно вернуться через список тестов.',
          'Выйти',
        ))
      )
        return false
      await pending
      if (!finished) {
        const result = await api('save', { id, answers })
        if (result.finished) {
          finish(result)
          return false
        }
      }
      return true
    },
    dispose() {
      finished = true
      clearInterval(timer)
    },
  }
}
