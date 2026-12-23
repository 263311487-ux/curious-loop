'use strict'
{
  const replay = {{REPLAY}};
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const choices = Array.from(document.querySelectorAll('[data-scenario]'))
  const steps = document.querySelectorAll('[data-step]')
  const params = new URLSearchParams(location.search)
  let zh = params.get('lang') === 'zh'
  let scenario = choices.find(el => el.dataset.scenario === params.get('scenario'))?.dataset.scenario || 'reverse'
  let step = Number(params.get('step'))
  if (!Number.isInteger(step) || step < 1 || step > steps.length) step = 1
  const t = (en, cn) => zh ? cn : en

  function state(frame) {
    if (frame.dismissed.includes('on_time')) return 'dismissed'
    const action = frame.updates[0]
    if (!action) return 'quiet'
    if (action.action === 'review') return action.verdict
    return action.reopened ? 'reopened' : 'ask'
  }

  function summary(frame) {
    switch (state(frame)) {
      case 'ask': return t('Backlog → late next job?', '有积压，下次会延迟吗？')
      case 'reopened': return t('Reopened · On time instead?', '重新追问 · 反而会准时吗？')
      case 'supported': return frame.updates[0].direction === 'same'
        ? t('Supported · On time', '新证据支持「准时」')
        : t('Supported · Late', '新证据支持「延迟」')
      case 'dismissed': return frame.updates.length
        ? t('You dismissed punctuality', '你放下了「是否准时」')
        : t('Dismissal respected', '遵照你的决定，不再追问')
      default: return t('No new question', '没有新问题')
    }
  }

  function span(name, text) {
    const node = document.createElement('span')
    node.className = name
    node.textContent = text
    return node
  }

  function timeline(frames) {
    steps.forEach(el => {
      const n = Number(el.dataset.step)
      const frame = frames[n - 1]
      const label = n > step ? t('Reveal chat', '查看这次对话') : summary(frame)
      el.classList.toggle('future', n > step)
      el.classList.toggle('past', n < step)
      if (n === step) el.setAttribute('aria-current', 'step')
      else el.removeAttribute('aria-current')
      el.setAttribute('aria-label', t(`Chat ${n}, ${label}, ${frame.seen} jobs`, `第 ${n} 次对话，${label}，${frame.seen} 次任务`))
      el.replaceChildren(span('number', n), span('event', label), span('seen', frame.seen))
    })
  }

  function count(id, hits) {
    const row = $(id)
    row.classList.toggle('winner', hits > 16)
    row.querySelector('b').textContent = hits + ' / 32'
    row.querySelector('i').style.width = (100 * hits / 32) + '%'
  }

  function explain(frame, mode) {
    const action = frame.updates[0]
    switch (mode) {
      case 'ask': return [
        t('A NEW QUESTION', 'AI 自己提出问题'),
        t('Does a backlog predict a delay on the next job?', '这次有积压，下个任务会延迟吗？'),
        t(`The agent chose punctuality on its own. It will test this prediction in a new chat using jobs ${frame.seen + 1}–${action.review_at}.`,
          `AI 自己选中了「是否准时」。下次对话，它会用第 ${frame.seen + 1}–${action.review_at} 次任务检验这个猜想。`)
      ]
      case 'reopened': return [
        t('QUESTION REOPENED', 'AI 重新提出问题'),
        t('With a backlog, will the next job now finish on time?', '这次有积压，下个任务反而会准时吗？'),
        t(`Two batches in a row now favor the opposite rule. The agent reopens the question and will check it again at job ${action.review_at}.`,
          `连续两批任务都支持相反的规律。AI 决定重新追问，用第 ${frame.seen + 1}–${action.review_at} 次任务检验新猜想。`)
      ]
      case 'supported': return [
        t('PREDICTION SUPPORTED', '预测得到支持'),
        action.direction === 'same' ? t('The new pattern held up.', '新规律经受住了检验。')
          : t('The delay prediction held up.', '关于延迟的预测经受住了检验。'),
        t(`The agent tested its prediction from job ${action.asked_at} on ${action.pairs} fresh pairs. It got ${action.hits} right and closed the question.`,
          `AI 用新一批 ${action.pairs} 对任务核对了第 ${action.asked_at} 次任务时做的预测。命中 ${action.hits} 对，这个问题有了答案。`)
      ]
      case 'dismissed': return [
        t('YOUR CHOICE', '你的决定'),
        t('“Stop asking about punctuality.”', '「别再追问任务是否准时了。」'),
        action ? t('You dismissed the topic as soon as the agent asked. It cancels the pending test.', 'AI 刚提出问题，你就明确放下了这个话题。AI 取消了原定的验证。')
          : t('The jobs are identical to the Reversal scenario. The same project history still includes your decision, so the agent stays quiet.',
            '任务记录与「规律反转」情景相同。这份项目记录中也有你的决定，AI 因此保持安静。')
      ]
      default: return [
        t('NO NEW QUESTION', 'AI 保持安静'),
        frame.same_hits > 16 ? t('One batch is too early to tell.', '只有一批任务变了，还得再看看。')
          : t('The old answer still fits.', '原来的答案依然适用。'),
        frame.same_hits > 16
          ? t('The latest pairs point in the opposite direction. The agent waits for a second batch before reconsidering its answer.',
            '最新一批任务指向了相反的结果。AI 要等另一批独立证据，再决定是否重新追问。')
          : t('The delay rule keeps working. The agent already checked it in a previous chat and skips the repeat.',
            '有积压时，下个任务依然容易延迟。AI 在之前的对话里验证过这条规律，这次就不再追问。')
      ]
    }
  }

  function draw() {
    const frames = replay[scenario]
    const frame = frames[step - 1]
    const mode = state(frame)
    $('desk').dataset.state = mode
    choices.forEach(el => el.setAttribute('aria-pressed', el.dataset.scenario === scenario))
    timeline(frames)
    const [stage, question, reason] = explain(frame, mode)
    $('stage').textContent = t(`CHAT ${step} · `, `第 ${step} 次对话 · `) + stage
    if (zh && frame.pending) {
      const [start, end] = question.split('，')
      $('question').replaceChildren(start + '，', span('outcome', end))
    } else $('question').textContent = question
    $('reason').textContent = reason
    $('counts').hidden = mode === 'dismissed'
    $('muted').hidden = mode !== 'dismissed'
    if (mode !== 'dismissed') {
      count('late', 32 - frame.same_hits)
      count('onTime', frame.same_hits)
    }
    $('next').querySelector('span').textContent = step === steps.length ? t('Replay from the start', '从头回放')
      : t('Next chat · 64 more jobs', '下次对话 · 再看 64 次任务')
  }

  function localize() {
    document.documentElement.lang = zh ? 'zh' : 'en'
    $('language').lang = zh ? 'en' : 'zh'
    $('language').textContent = t('中文', 'English')
    labels.forEach(([el, en]) => { el.textContent = t(en, el.dataset.zh) })
    document.title = 'Curious Loop · ' + document.querySelector('h1').textContent
    draw()
  }

  $('language').onclick = () => { zh = !zh; localize() }
  choices.forEach(el => { el.onclick = () => { scenario = el.dataset.scenario; draw() } })
  steps.forEach(el => { el.onclick = () => { step = Number(el.dataset.step); draw() } })
  $('reset').onclick = () => { step = 1; draw() }
  $('next').onclick = () => {
    step = step % steps.length + 1
    draw()
    if ($('controls').getBoundingClientRect().top < 0) $('desk').scrollIntoView()
  }
  localize()
  $('desk').hidden = false
}
