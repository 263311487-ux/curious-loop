'use strict'
{
  const replay = {{REPLAY}};
  const $ = id => document.getElementById(id)
  const text = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const histories = document.querySelectorAll('[data-history]')
  const steps = document.querySelectorAll('[data-step]')
  const params = new URLSearchParams(location.search)
  let path = params.get('history') === 'familiar' ? 'familiar' : 'shift'
  let zh = params.get('lang') === 'zh'
  let step = [1, 2, 3].includes(Number(params.get('step'))) ? Number(params.get('step')) : 1
  const cost = $('cost')
  const initial = Math.round(100 * Number(params.get('cost')))
  if (initial >= 1 && initial <= replay[path].length) cost.value = initial / 100
  const t = (en, cn) => zh ? cn : en
  const clues = {
    cache_warm: {target: 'fast', name: ['Warm cache → Speed', '缓存预热 → 运行快慢'],
      question: ['Does a warm cache predict a fast next job?', '这次缓存已预热，下个任务就会快吗？']},
    backlog: {target: 'on_time', name: ['Backlog → Punctuality', '任务积压 → 是否准时'],
      question: ['Does a backlog predict a delay on the next job?', '这次有积压，下个任务会延迟吗？']},
    remote: {target: 'retry', name: ['Remote run → Retry', '远程运行 → 是否重试'],
      question: ['Does a remote run predict a retry on the next job?', '这次远程运行，下个任务会重试吗？']}
  }
  const example = result => Object.entries(clues).map(([source, {target}]) =>
    result.profile.find(p => p.source === source && p.target === target))
  const maxError = Math.max(...Object.values(replay).flatMap(series =>
    series[0].flatMap(result => example(result).flatMap(p => [p.old_brier, p.brier]))))
  const ceiling = Math.ceil(maxError * 10) / 10
  $('maximum').textContent = ceiling.toFixed(2)

  function element(parent, tag, className, content) {
    const node = document.createElement(tag)
    if (className) node.className = className
    if (content !== undefined) node.textContent = content
    parent.append(node)
    return node
  }

  function chart(rows) {
    const start = (step - 1) * 64 + 1
    const period = i => `${start + 64 * i}–${start + 64 * i + 63}`
    $('window').replaceChildren()
    for (const [i, label] of [t('Older', '旧预测'), t('Newer', '新预测'), t('Test', '检验')].entries()) {
      if (i) $('window').append(' · ')
      element($('window'), 'span', '', `${label} ${period(i)}`)
    }
    const plot = $('chart')
    plot.replaceChildren()
    const position = value => (value * 100 / ceiling) + '%'
    for (const p of rows) {
      const row = element(plot, 'div', 'row')
      row.dataset.source = p.source
      row.dataset.reason = p.reason
      if (p.reason === 'selected') row.dataset.selected = ''
      const line = element(row, 'div', 'line')
      element(line, 'h3', '', t(...clues[p.source].name))
      const values = element(line, 'div', 'values', p.old_brier.toFixed(3))
      element(values, 'span', '', '→')
      values.append(p.brier.toFixed(3))
      const track = element(row, 'div', 'track')
      track.setAttribute('aria-hidden', 'true')
      const link = element(track, 'div', 'link')
      link.style.left = position(Math.min(p.old_brier, p.brier))
      link.style.width = position(Math.abs(p.old_brier - p.brier))
      element(track, 'i', 'dot').style.left = position(p.old_brier)
      element(track, 'i', 'dot new').style.left = position(p.brier)
    }
  }

  function evidence(p, minimum) {
    $('evidence').hidden = !p
    if (!p) return
    $('comparison').textContent = t('Error reduction', '预测误差降幅') + ' · ' + t(...clues[p.source].name)
    for (const id of ['progress', 'gain']) {
      const value = p[id]
      $(id).textContent = (value > 0 ? '+' : '') + value.toFixed(3)
      $(id).dataset.pass = value >= minimum
    }
  }

  function outcome(review) {
    $('review').hidden = !review
    $('review').dataset.verdict = review?.verdict || ''
    if (!review) return
    $('previous').textContent = t(...clues[review.source].name)
    $('verdict').textContent = {
      supported: t('Supported', '得到支持'),
      rejected: t('Rejected', '未通过'),
      inconclusive: t('Inconclusive', '证据不足')
    }[review.verdict]
    $('reviewText').textContent = t(
      `The forecasts frozen at job ${review.asked_at} still show a ${review.progress.toFixed(3)} drop in error. The rule got ${review.hits} of ${review.pairs} fresh pairs right.`,
      `用第 ${review.asked_at} 次任务时固定的两份预测复核，误差仍降低了 ${review.progress.toFixed(3)}。新一批 ${review.pairs} 对里命中 ${review.hits} 对。`)
  }

  function draw() {
    const minimum = cost.valueAsNumber
    const result = replay[path][Math.round(minimum * 100) - 1][step - 1]
    const rows = example(result)
    const fresh = result.updates.filter(u => u.at === result.seen)
    const review = fresh.find(u => u.action === 'review')
    const ask = fresh.find(u => u.action === 'ask')
    const selected = rows.find(p => p.reason === 'selected')
    const best = selected || rows.filter(p => p.reason === 'below_cost' && p.score >= Number(cost.min))
      .sort((a, b) => b.score - a.score)[0]
    const known = step === 1 && path === 'familiar'
    histories.forEach(el => el.setAttribute('aria-pressed', el.dataset.history === path))
    $('desk').dataset.state = ask ? (review ? 'switch' : 'ask') : review?.verdict || 'quiet'
    steps.forEach(el => {
      if (Number(el.dataset.step) === step) el.setAttribute('aria-current', 'step')
      else el.removeAttribute('aria-current')
    })
    cost.style.setProperty('--pos', ((minimum - 0.01) / 0.29 * 100) + '%')
    $('minimum').value = minimum.toFixed(2)
    chart(rows)
    evidence(known ? rows.find(p => p.source === 'backlog') : best, minimum)
    outcome(review)
    $('next').querySelector('span').textContent = step === 3 ? t('Replay from the start', '从头回放')
      : t('Reveal the next 64 jobs', '查看接下来的 64 次任务')
    if (ask) {
      $('stage').textContent = review ? t('THE AGENT CHANGES FOCUS', 'AI 转向了新线索') : t('THE AGENT PICKS A QUESTION', 'AI 自己提出问题')
      const question = t(...clues[ask.source].question)
      $('question').replaceChildren()
      if (zh) {
        const [first, last] = question.split('，')
        $('question').append(first + '，')
        element($('question'), 'span', '', last)
      } else $('question').textContent = question
      $('reason').textContent = step === 1
        ? t('The cache rule already works. The retry forecast got worse. Only the backlog prediction improved enough to test on fresh jobs.',
          '缓存规律已经掌握。对重试的预测变差了。只有积压这条线索带来足够的进步，值得用新任务再验证。')
        : t('The retry forecast improved this time. The agent will check whether that improvement lasts for another 32 pairs.',
          '这次，对重试的预测有了进步。AI 想看看，这种改善在接下来的 32 对任务里能否持续。')
    } else if (known) {
      $('stage').textContent = t('THE AGENT STAYS QUIET', 'AI 保持安静')
      $('question').textContent = t('This clue is familiar.', '这条规律已经学会了。')
      $('reason').textContent = t(
        'Jobs 65–192 are identical in both histories. Here the agent already learned the backlog pattern in jobs 1–64. The newer forecast barely improves, so the agent lets the question go.',
        '两种情景的第 65–192 次任务完全相同。这次，AI 在前 64 次就学会了积压规律。新预测只比旧预测好一点，AI 决定不再追问。')
    } else {
      $('stage').textContent = review ? t('THE AGENT CHECKS ITS FORECAST', 'AI 核对之前的预测') : t('THE AGENT STAYS QUIET', 'AI 保持安静')
      $('question').textContent = review?.verdict === 'supported' ? t('The improvement held up.', '新一批预测也有进步。')
        : t('No new question.', '还没有值得追问的新问题。')
      $('reason').textContent = best
        ? t(`Both improvements must reach ${minimum.toFixed(2)}. Try lowering the threshold to ${(Math.floor(best.score * 100) / 100).toFixed(2)} to see what the agent asks.`,
          `两项误差降幅都要达到 ${minimum.toFixed(2)}。把门槛调到 ${(Math.floor(best.score * 100) / 100).toFixed(2)}，看看 AI 会提出什么问题。`)
        : t('No fresh clue passed the checks. The agent skips questions it has already tested, even when the answers are predictable.',
          '没有新线索通过筛选。已验证过的问题，即使仍能预测准确，AI 也不会重复追问。')
    }
  }

  function localize() {
    document.documentElement.lang = zh ? 'zh' : 'en'
    $('language').lang = zh ? 'en' : 'zh'
    $('language').textContent = t('中文', 'English')
    text.forEach(([el, en]) => { el.textContent = t(en, el.dataset.zh) })
    document.title = 'Curious Loop · ' + document.querySelector('h1').textContent
    draw()
  }

  $('language').onclick = () => { zh = !zh; localize() }
  histories.forEach(el => { el.onclick = () => { path = el.dataset.history; draw() } })
  steps.forEach(el => { el.onclick = () => { step = Number(el.dataset.step); draw() } })
  $('next').onclick = () => {
    step = step % 3 + 1
    draw()
    if ($('controls').getBoundingClientRect().top < 0) $('desk').scrollIntoView()
  }
  cost.oninput = draw
  localize()
  $('desk').hidden = false
}
