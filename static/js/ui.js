export const find = (selector, root = document) => root.querySelector(selector)
export const all = (selector, root = document) => [...root.querySelectorAll(selector)]

export function icon(name) {
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  const use = document.createElementNS(ns, 'use')
  use.setAttribute('href', '/static/art/icons.svg#' + name)
  svg.append(use)
  svg.setAttribute('aria-hidden', 'true')
  return svg
}

export function template(name) {
  const node = find('template#' + name).content.firstElementChild.cloneNode(true)
  for (const slot of all('[data-icon]', node)) {
    slot.replaceChildren(icon(slot.dataset.icon))
  }
  return node
}

export function button(text, onClick) {
  const b = document.createElement('button')
  b.type = 'button'
  b.textContent = text
  b.onclick = onClick
  return b
}

export function empty(container, message) {
  const p = document.createElement('p')
  p.className = 'empty'
  p.textContent = message
  container.replaceChildren(p)
}

export function symbol(container, key) {
  const subject = ['hardware', 'algorithm', 'network', 'quality'].includes(key)
    ? key
    : 'general'
  container.dataset.theme = subject
  container.replaceChildren(icon(subject))
}

export function ring(root, value, caption) {
  const dial = find('.ring', root)
  dial.style.setProperty('--value', value + '%')
  find('b', dial).textContent = caption
}

export function plural(n, forms) {
  const tail = n % 10
  if (n % 100 >= 11 && n % 100 <= 14) return n + ' ' + forms[2]
  if (tail === 1) return n + ' ' + forms[0]
  if (tail >= 2 && tail <= 4) return n + ' ' + forms[1]
  return n + ' ' + forms[2]
}
export const points = (n) => plural(n, ['балл', 'балла', 'баллов'])
export const questions = (n) => plural(n, ['вопрос', 'вопроса', 'вопросов'])
export const attempts = (n) => plural(n, ['попытка', 'попытки', 'попыток'])
export const percent = (row) => Math.round((row.score / row.total) * 100)
export const date = (unix) =>
  new Date(unix * 1000).toLocaleString('ru-RU', {
    dateStyle: 'short',
    timeStyle: 'short',
  })
export function clock(seconds) {
  return [Math.floor(seconds / 60), seconds % 60]
    .map((n) => String(n).padStart(2, '0'))
    .join(':')
}

let delay
export function notify(message) {
  const box = find('#notice')
  box.textContent = message
  box.hidden = false
  clearTimeout(delay)
  delay = setTimeout(() => (box.hidden = true), 4500)
}

export function ask(title, message, ok, { danger = false } = {}) {
  const dialog = find('#dialog')
  if (dialog.open) return Promise.resolve(false)
  find('#dialog-title').textContent = title
  find('#message').textContent = message
  const confirm = find('#confirm')
  confirm.textContent = ok
  confirm.classList.toggle('danger', danger)
  dialog.returnValue = 'cancel'
  dialog.showModal()
  return new Promise(
    (resolve) => (dialog.onclose = () => resolve(dialog.returnValue === 'yes')),
  )
}

export async function run(action, control) {
  if (control?.disabled) return
  if (control) control.disabled = true
  try {
    await action()
  } catch (error) {
    notify(error.message)
  } finally {
    if (control) control.disabled = false
  }
}
