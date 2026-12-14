export function requestForReply(messages, reply) {
  if (reply.role !== 'assistant') return null
  if (reply.reply_to_id != null) return messages.find((message) => message.id === reply.reply_to_id) ?? null
  return messages.slice(0, messages.indexOf(reply)).findLast((message) => message.role === 'user') ?? null
}

export function checksForMessage(messages, checks, messageId) {
  const index = messages.findIndex((message) => message.id === messageId)
  if (index < 0 || messages[index].role !== 'assistant') return []
  const reply = messages[index]
  const previousUser = requestForReply(messages, reply)
  if (!previousUser) return []
  if (previousUser.analysis_trace || reply.reply_to_id != null) {
    return checks.filter((run) => run.id === previousUser.analysis_trace?.check_run_id)
  }

  // Older chats only have timestamps. Use the user's turn as the time window.
  const nextUser = messages.slice(index + 1).find((message) => message.role === 'user')
  const from = new Date(previousUser.created_at).getTime()
  const until = nextUser ? new Date(nextUser.created_at).getTime() : Infinity
  const linkedRuns = new Set(messages.map((message) => message.analysis_trace?.check_run_id))
  return checks.filter((run) => {
    const time = new Date(run.created_at).getTime()
    return !linkedRuns.has(run.id) && time >= from && time < until
  })
}

export function messagePreview(content) {
  return content.replace(/```[\s\S]*?```/g, ' [Фрагмент кода] ')
    .replace(/^\s{0,3}#{1,6}\s+/gm, '').replace(/[*_`>]/g, '')
    .replace(/\s+/g, ' ').trim().slice(0, 240)
}
