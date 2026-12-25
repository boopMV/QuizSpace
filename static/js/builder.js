import { api } from './api.js'
import { all, ask, button, find, notify, template } from './ui.js'

function updateOptions(section) {
  const kind = find('.kind', section).value
  const multiple = kind === 'many'
  const text = kind === 'text'
  const rows = all('.option', section)
  find('.solution', section).hidden = !text
  find('.solution input', section).disabled = !text
  find('.solution input', section).required = text
  find('.options', section).hidden = text
  find('.options p', section).textContent = multiple
    ? 'Отметьте два или больше верных ответов'
    : 'Отметьте один верный ответ'
  rows.forEach((row, i) => {
    const mark = find('.correct', row)
    mark.type = multiple ? 'checkbox' : 'radio'
    mark.setAttribute('aria-label', 'Верный вариант ' + (i + 1))
    const field = find('.option-text', row)
    field.placeholder = 'Вариант ' + (i + 1)
    field.required = !text
    field.disabled = text
    find('button', row).disabled = rows.length <= 2
  })
  find('.add-option', section).disabled = rows.length >= 8
}

function addOption(section, group) {
  const row = template('option-editor')
  find('.correct', row).name = group
  find('button', row).onclick = () => {
    row.remove()
    updateOptions(section)
  }
  find('.variants', section).append(row)
  updateOptions(section)
  return find('.option-text', row)
}

function questionEditor(index, update) {
  const section = template('question-editor')
  const group = 'answer-' + index
  addOption(section, group)
  addOption(section, group)
  find('.add-option', section).onclick = () => addOption(section, group).focus()
  find('.kind', section).onchange = () => updateOptions(section)
  find('.remove', section).onclick = () => {
    section.remove()
    update()
  }
  find('.up', section).onclick = () => {
    section.previousElementSibling.before(section)
    update()
  }
  find('.down', section).onclick = () => {
    section.nextElementSibling.after(section)
    update()
  }
  return section
}

function readQuestion(section) {
  const marked = all('.correct', section)
  return {
    prompt: find('textarea', section).value,
    kind: find('.kind', section).value,
    points: Number(find('.points', section).value),
    solution: find('.solution input', section).value,
    options: all('.option-text', section).map((input) => input.value),
    correct: marked.flatMap((box, i) => (box.checked ? [i] : [])),
  }
}

export function builder(root, data) {
  const form = template('builder')
  root.replaceChildren(form)
  const fields = form.elements
  let dirty = false
  let submitting = false
  let serial = 0
  const sections = () => all('.question-editor', form)
  for (const [key, name] of Object.entries(data.subjects)) {
    fields.theme.add(new Option(name, key))
  }

  function updateOutline(rows) {
    const outline = find('#outline', form)
    const links = rows.map((section, index) => {
      const jump = button(String(index + 1), () => find('textarea', section).focus())
      jump.setAttribute('aria-label', 'Перейти к вопросу ' + (index + 1))
      return jump
    })
    outline.replaceChildren(...links)
  }

  form.addEventListener('focusin', (event) => {
    const active = event.target.closest('.question-editor')
    if (!active) return
    const index = sections().indexOf(active)
    all('#outline button', form).forEach((item, i) =>
      item.classList.toggle('current', i === index),
    )
  })

  function update() {
    const rows = sections()
    updateOutline(rows)
    rows.forEach((section, i) => {
      find('h2', section).textContent = 'Вопрос ' + (i + 1)
      find('.remove', section).disabled = rows.length <= 1
      find('.up', section).disabled = i === 0
      find('.down', section).disabled = i === rows.length - 1
    })
    find('#total-count', form).textContent = rows.length
    find('#add', form).disabled = rows.length >= 50
    updateTotals()
  }

  function updateTotals() {
    const rows = sections()
    find('#total-points', form).textContent = rows.reduce(
      (n, q) => n + Number(find('.points', q).value),
      0,
    )
    find('#total-time', form).textContent = fields.minutes.value + ' мин'
  }

  function add() {
    const section = questionEditor(++serial, update)
    find('#questions', form).append(section)
    update()
    if (serial > 1) find('textarea', section).focus()
  }

  add()
  form.oninput = () => {
    dirty = true
    updateTotals()
  }
  find('#add', form).onclick = () => {
    dirty = true
    add()
  }
  find('#cancel', form).onclick = () => (location.hash = 'catalog')

  form.onsubmit = async (event) => {
    event.preventDefault()
    if (submitting) return
    submitting = true
    form.inert = true
    try {
      await api('create', {
        title: fields.title.value,
        minutes: Number(fields.minutes.value),
        theme: fields.theme.value,
        questions: sections().map(readQuestion),
      })
      dirty = false
      location.hash = 'catalog'
      notify('Тест опубликован для студентов.')
    } catch (error) {
      notify(error.message)
    } finally {
      submitting = false
      form.inert = false
    }
  }
  return {
    isDirty: () => dirty,
    guard: () =>
      !submitting &&
      (!dirty ||
        ask('Закрыть конструктор?', 'Неопубликованные вопросы будут потеряны.', 'Закрыть')),
  }
}
