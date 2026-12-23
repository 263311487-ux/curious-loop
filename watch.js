'use strict'
{
  const replay = {{REPLAY}}
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const timeline = $('timeline')
  const total = Number(timeline.max)
  const block = 16
  let zh = new URLSearchParams(location.search).get('lang') === 'zh'
  const t = (en, cn) => zh ? cn : en

  function localize() {
    document.documentElement.lang = t('en', 'zh')
    document.title = 'Curious Loop · ' + t('When will it speak up?', 'AI 什么时候会主动提问？')
    $('language').lang = t('zh', 'en')
    $('language').textContent = t('中文', 'English')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
    $('back').setAttribute('aria-label', t('Previous build', '上一次构建'))
    $('forward').setAttribute('aria-label', t('Next build', '下一次构建'))
    timeline.setAttribute('aria-label', t('Build number', '构建序号'))
  }

  function jump(at) {
    timeline.value = at
    draw()
  }

  // Each row is a jump to the end of a batch, even before its evidence arrives.
  const batches = Array.from({length: total / block}, (_, i) => {
    const start = i * block
    const end = start + block
    const row = document.createElement('button')
    row.className = 'batch'
    row.dataset.at = end
    row.onclick = () => jump(end)
    row.append((start + 1) + '–' + end)
    const dots = document.createElement('span')
    dots.className = 'dots'
    dots.setAttribute('aria-hidden', 'true')
    const marks = Array.from({length: block}, () => dots.appendChild(document.createElement('i')))
    const count = document.createElement('strong')
    row.append(dots, count)
    $('stages').appendChild(row)
    return {row, marks, count, start, end}
  })

  function ratio(rows) {
    return rows.length ? rows.filter(Boolean).length + '/' + rows.length : '—'
  }

  function chart(seen) {
    const at = seen.length
    for (const {row, marks, count, start, end} of batches) {
      const rows = seen.slice(start, end)
      marks.forEach((mark, i) => {
        mark.className = i >= rows.length ? 'mark unseen' : rows[i] ? 'mark' : 'mark miss'
      })
      count.textContent = ratio(rows)
      row.setAttribute('aria-current', at > start && at <= end)
      const span = (start + 1) + '–' + end
      const summary = rows.length ? t(ratio(rows) + ' matches', '一致 ' + ratio(rows)) : t('Unseen', '尚未看到')
      row.setAttribute('aria-label', t('Builds ', '构建 ') + span + '. ' + summary + t('. Jump to ', '。跳到第 ') + end + t('', ' 次'))
    }
    $('back').disabled = at === 1
    $('forward').disabled = at === total
    $('position').value = at + ' / ' + total
    timeline.setAttribute('aria-valuetext', t('Build ' + at + ' of ' + total, '第 ' + at + ' 次，共 ' + total + ' 次'))
  }

  function message(state, phase, title, detail) {
    $('response').dataset.state = state
    $('stage').textContent = phase
    $('question').textContent = title
    $('detail').textContent = detail
  }

  function metrics(left, before, right, current) {
    $('beforeLabel').textContent = left
    $('before').textContent = ratio(before)
    $('currentLabel').textContent = right
    $('current').textContent = ratio(current)
  }

  function advance(label, action) {
    $('next').textContent = label
    $('advance').onclick = action
  }

  function draw() {
    const scenario = document.querySelector('input[name=scenario]:checked').value
    const at = Number(timeline.value)
    const stream = replay[scenario]
    const seen = stream.matches.slice(0, at)
    const updates = stream.updates.filter(event => event.at <= at)
    const ask = updates.find(event => event.action === 'ask')
    const review = updates.find(event => event.action === 'review')
    const learning = seen.slice(0, 32)
    const reference = seen.slice(32, 64)
    const latest = seen.slice(Math.floor((at - 1) / block) * block)
    chart(seen)

    const next = [32, 64, 80, 96, total].find(n => n > at)
    if (next) {
      advance(t('Continue to build ' + next, '继续到第 ' + next + ' 次'), () => jump(next))
    } else {
      advance(t('Replay from the start', '从头回放'), () => jump(1))
    }

    if (review && ask) {
      const recent = seen.slice(ask.at - block, ask.at)
      const fresh = seen.slice(ask.at, review.at)
      metrics(t('Prior matches', '提问前一致'), recent, t('New matches', '复核时一致'), fresh)
      const phase = t('REVIEW · BUILD ', '独立复核 · 第 ') + review.at + t('', ' 次')
      if (review.verdict === 'persisted') {
        message(review.verdict, phase,
          t('The change lasted. The AI keeps its prediction.', '变化持续，AI 保留了判断。'),
          t('The new batch also had at most 8 matches. We still don’t know why the two signals diverged.',
            '新一批的一致次数仍不超过 8 次。频繁不一致的现象再次出现，原因仍然未知。'))
      } else if (review.verdict === 'not_repeated') {
        message(review.verdict, phase,
          t('It was a brief disruption. The AI withdraws its prediction.', '只是短暂失常，AI 收回了判断。'),
          t('The new batch had at least 12 matches. The two signals are back in step.',
            '新一批至少有 12 次一致。缓存命中和快速完成又像以前那样，几乎总是同时出现或同时不出现。'))
      } else {
        message(review.verdict, phase, t('The result is inconclusive.', '证据还不够。'),
          t('The new batch falls between the two cutoffs.', '新一批的一致次数介于两条判定线之间。'))
      }
      const other = scenario === 'shift' ? 'burst' : 'shift'
      const name = $(other).nextElementSibling.textContent
      advance(t('Compare with ' + name, '对比' + name), () => {
        $(other).checked = true
        draw()
      })
    } else if (ask) {
      const until = ask.review_at
      const remaining = until - at
      const limit = block - ask.predicted_exceptions_at_least
      const recent = seen.slice(ask.at - block, ask.at)
      metrics(t('Reference matches', '参照期一致'), reference, t('Recent matches', '提问前一致'), recent)
      message('ask', t('AI ASKS · BUILD ', 'AI 主动提问 · 第 ') + ask.at + t('', ' 次'),
        t('Cache hits and fast builds almost always went together. Will they still disagree often in the next 16 builds?',
          '缓存命中和快速完成以前几乎总是一致，接下来 16 次仍会频繁不一致吗？'),
        t('The AI predicts at most ' + limit + ' matches in 16 new builds.',
          'AI 预测，接下来 16 次构建中，两项一致的次数不超过 ' + limit + ' 次。'))
      advance(t(remaining === 1 ? 'Check the last build' : 'Check the next ' + remaining + ' builds',
        '查看接下来 ' + remaining + ' 次构建'), () => jump(until))
    } else if (at <= 32) {
      metrics(t('First 16', '前 16 次一致'), learning.slice(0, block), t('Next 16', '后 16 次一致'), learning.slice(block))
      message('learning', t('LEARNING · BUILDS 1–32', '学习 · 第 1–32 次'),
        at < 32 ? t('Looking for a pattern.', 'AI 正在寻找规律。') :
          t('Cache hits and fast builds usually go together.', '命中缓存和快速完成几乎总是一致。'),
        t('The AI looks for pairs of flags that agree in at least 29 of the first 32 builds.',
          'AI 在前 32 次构建中寻找至少有 29 次一致的信号。'))
    } else if (at <= 64) {
      metrics(t('First 32', '学习期一致'), learning, t('Reference matches', '参照期一致'), reference)
      message('reference', t('REFERENCE · BUILDS 33–64', '建立参照 · 第 33–64 次'),
        at < 64 ? t('Checking the pattern.', '正在核对这条规律。') :
          t('The pattern holds up.', '这条规律依然成立。'),
        t('The AI checks the same pair on 32 more builds. Their match rate becomes the reference.',
          'AI 用接下来 32 次构建核对这两个信号。此后每一批都和这里的一致率比较。'))
    } else {
      metrics(t('Reference matches', '参照期一致'), reference, t('Latest matches', '本批一致'), latest)
      message('quiet', t('WATCHING · BUILD ', '观察中 · 第 ') + at + t('', ' 次'),
        t('No question yet.', 'AI 还没有提问。'),
        latest.length < block ?
          t('The AI waits for all 16 builds before comparing this batch with the reference.',
            'AI 等满 16 条记录，才会将这一批与参照期比较。') :
          t('A few mismatches are normal. This batch still looks like the reference.',
            '偶尔不一致很常见。这一批与参照期的表现相近。'))
    }
  }

  $('scenarios').onchange = draw
  $('back').onclick = () => jump(Number(timeline.value) - 1)
  $('forward').onclick = () => jump(Number(timeline.value) + 1)
  timeline.oninput = draw
  $('language').onclick = () => { zh = !zh; localize(); draw() }
  localize()
  draw()
  $('desk').hidden = false
}
