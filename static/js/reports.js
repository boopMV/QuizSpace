import { api } from './api.js'
import { clock, date, empty, find, percent, ring, run, symbol, template } from './ui.js'

function summary(root, rows, teacher) {
  const mean = (read) => rows.reduce((sum, row) => sum + read(row), 0) / rows.length
  find('#attempts', root).textContent = rows.length
  find('#extra-label', root).textContent = teacher ? 'Студентов' : 'Лучший результат'
  find('#extra', root).textContent = teacher
    ? new Set(rows.map((row) => row.student_id)).size
    : rows.length
      ? Math.max(...rows.map(percent)) + '%'
      : '—'
  find('#average', root).textContent = rows.length
    ? Math.round(mean((r) => (100 * r.score) / r.total)) + '%'
    : '—'
  find('#score', root).textContent = rows.length
    ? 'Средний балл: ' +
      mean((r) => r.score).toLocaleString('ru-RU', { maximumFractionDigits: 2 })
    : ''
  const chart = find('#buckets', root)
  chart.replaceChildren()
  const labels = ['0–24%', '25–49%', '50–74%', '75–100%']
  labels.forEach((label, i) => {
    const count = rows.filter((r) => Math.min(3, Math.floor(percent(r) / 25)) === i).length
    const line = template('bucket')
    find('span', line).textContent = label
    find('b', line).textContent = count
    const bar = find('progress', line)
    bar.max = rows.length || 1
    bar.value = count
    chart.append(line)
  })
}

function resultLine(row, data) {
  const item = template('result-line')
  symbol(find('.symbol', item), row.theme)
  find('.summary-label b', item).textContent = row.title
  const subject = data.subjects[row.theme] || 'Другие дисциплины'
  find('small', item).textContent =
    (data.teacher ? row.name : subject) + (row.active ? '' : ' · Архив')
  find('time', item).textContent = date(row.finished)
  find('.score', item).textContent = `${row.score} / ${row.total}`
  find('.percent', item).textContent = percent(row) + '%'
  find('progress', item).value = percent(row)
  item.dataset.level = percent(row) >= 75 ? 'high' : percent(row) < 50 ? 'low' : 'mid'
  item.onclick = () => (location.hash = 'review/' + row.id)
  return item
}

export function reports(root, data, quiz = 'active', student = '', order = 'recent') {
  const page = template('reports')
  root.replaceChildren(page)
  find('h1', page).textContent = data.teacher ? 'Аналитика' : 'Мои результаты'
  const tests = find('#by-quiz', page)
  const students = find('#by-student', page)
  const sort = find('#sort', page)
  sort.value = order
  const print = find('.print', page)
  const history = find('#history', page)
  const source = data.teacher ? data.quizzes : data.results
  const names = new Map(
    source.map((r) => [
      data.teacher ? r.id : r.quiz_id,
      r.title + (r.active ? '' : ' · Архив'),
    ]),
  )
  for (const [id, title] of names) tests.add(new Option(title, id))
  if (data.teacher) {
    const people = new Map(data.results.map((r) => [r.student_id, r.name]))
    for (const [id, name] of people) students.add(new Option(name, id))
  } else students.hidden = true
  if (quiz === '' || names.has(Number(quiz))) tests.value = quiz
  students.value = student

  function render() {
    const rows = data.results.filter(
      (row) =>
        (!tests.value ||
          (tests.value === 'active' ? row.active : row.quiz_id === Number(tests.value))) &&
        (!students.value || row.student_id === Number(students.value)),
    )
    print.disabled = !rows.length
    find('.print-filter', page).textContent = [
      tests.selectedOptions[0]?.text,
      data.teacher ? students.selectedOptions[0]?.text : data.user.name,
    ].join(' · ')
    if (sort.value !== 'recent') {
      const direction = sort.value === 'best' ? -1 : 1
      rows.sort((a, b) => direction * (a.score / a.total - b.score / b.total))
    }
    summary(page, rows, data.teacher)
    history.replaceChildren(...rows.map((row) => resultLine(row, data)))
    if (!rows.length) empty(history, 'Завершённых попыток по выбранным условиям нет.')
  }
  tests.onchange = students.onchange = sort.onchange = render
  print.onclick = () => window.print()
  find('.refresh', page).onclick = () =>
    run(async () => {
      const fresh = await api('home')
      fresh.teacher = data.teacher
      reports(root, fresh, tests.value, students.value, sort.value)
    })
  render()
}

function formatAnswer(question, value) {
  if (question.kind === 'text') return value?.trim() || 'Без ответа'
  return value?.length ? value.map((i) => question.options[i]).join(' · ') : 'Без ответа'
}

export function review(root, data) {
  const page = template('review')
  root.replaceChildren(page)
  const total = data.questions.reduce((n, q) => n + q.points, 0)
  const correct = data.questions.filter((q) => data.earned[q.id] > 0).length
  const score = Math.round((data.score / total) * 100)
  ring(page, score, score + '%')
  const filter = find('.only-errors input', page)
  find('.only-errors', page).hidden = correct === data.questions.length
  filter.onchange = () => page.classList.toggle('errors-only', filter.checked)
  find('.total h2', page).textContent = data.title
  find('.total p', page).textContent = data.name + ' · ' + date(data.finished)
  find('.total strong', page).textContent =
    `Баллы: ${data.score} из ${total}  ·  Верно: ${correct} из ${data.questions.length}`
  find('.total small', page).textContent =
    data.finished === data.deadline
      ? 'Время истекло. Учтены сохранённые ответы.'
      : 'Время прохождения: ' + clock(Math.round(data.finished - data.started))
  find('.print', page).onclick = () => window.print()
  data.questions.forEach((q, i) => {
    const item = template('review-item')
    const earned = data.earned[q.id] || 0
    item.classList.add(earned ? 'correct' : 'mistake')
    find('strong', item).textContent = earned ? 'Верно' : 'Неверно'
    find('b', item).textContent = `${earned} / ${q.points}`
    find('h3', item).textContent = i + 1 + '. ' + q.prompt
    find('.answer', item).textContent =
      'Ответ студента: ' + formatAnswer(q, data.answers[q.id])
    if (!earned)
      find('.solution', item).textContent = 'Верный ответ: ' + formatAnswer(q, q.solution)
    find('#breakdown', page).append(item)
  })
}
