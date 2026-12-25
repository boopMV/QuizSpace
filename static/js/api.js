export async function api(command, data = {}) {
  let response
  try {
    response = await fetch('/api/' + command, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
  } catch {
    throw new Error('Нет соединения. Проверьте, открыто ли окно QuizSpace.')
  }
  const result = await response.json()
  if (!response.ok) {
    if (response.status === 401 && command !== 'login') {
      window.dispatchEvent(new Event('session-ended'))
    }
    throw new Error(result.error || 'Не удалось выполнить запрос.')
  }
  return result
}
