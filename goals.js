'use strict'
{
  const replay = {{REPLAY}};
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const choices = document.querySelectorAll('[data-scenario]')
  const steps = document.querySelectorAll('[data-step]')
  const params = new URLSearchParams(location.search)
  let zh = params.get('lang') === 'zh'
  let scenario = Array.from(choices).find(el => el.dataset.scenario === params.get('scenario'))?.dataset.scenario || 'switch'
  let step = [1, 2, 3].includes(Number(params.get('step'))) ? Number(params.get('step')) : 1
  const t = (en, cn) => zh ? cn : en
  const fields = {
    cache_warm: ['Warm cache', '缓存预热'],
    fast: ['Speed', '运行快慢'],
    backlog: ['Backlog', '任务积压'],
    on_time: ['Punctuality', '是否准时']
  }
  const names = Object.keys(fields)
  const label = name => t(...fields[name])

  function diagram(active, old) {
    const svg = $('diagram').querySelector('svg')
    svg.replaceChildren()
    $('diagram').replaceChildren(svg)
    const lines = []
    names.forEach((field, i) => {
      for (const side of ['from', 'to']) {
        const node = document.createElement('span')
        const key = side === 'from' ? 'source' : 'target'
        node.className = side
        if (field === old?.[key]) node.classList.add('old')
        if (field === active?.[key]) node.classList.add('active')
        node.textContent = label(field)
        node.style.gridRow = i + 1
        node.style.gridColumn = side === 'from' ? 1 : 3
        $('diagram').append(node)
      }
      names.forEach((target, j) => {
        if (i === j) return
        const path = document.createElementNS(svg.namespaceURI, 'path')
        const start = i * 50 + 25
        const end = j * 50 + 25
        path.setAttribute('d', `M0 ${start} C106 ${start} 114 ${end} 220 ${end}`)
        if (field === active?.source && target === active.target) path.classList.add('active')
        else if (field === old?.source && target === old.target) path.classList.add('old')
        if (path.classList.length) lines.push(path)
        else svg.append(path)
      })
    })
    svg.append(...lines)
  }

  function matches(rule) {
    $('meter').hidden = !rule
    $('count').textContent = rule ? rule.hits + ' / ' + rule.pairs : ''
    if (!rule) {
      $('measure').textContent = t('No new link selected', '本批没有选出新线索')
      $('rule').textContent = t('Each line is a possible prediction across two jobs.', '每条线代表一个跨任务的预测方向。')
      return
    }
    $('measure').textContent = rule.action === 'ask' ? t('Matches in this batch', '本批符合规律的任务对')
      : t('Correct on fresh pairs', '新一批预测命中的任务对')
    $('rule').textContent = rule.source === 'cache_warm' ? t('Warm cache → fast · Cold cache → slow', '缓存已预热 → 快 · 缓存未预热 → 慢')
      : t('Backlog → late · No backlog → on time', '有积压 → 延迟 · 无积压 → 准时')
    $('meter').replaceChildren()
    for (let i = 0; i < rule.pairs; i++) {
      const bar = document.createElement('i')
      if (i < rule.hits) bar.className = 'match'
      $('meter').append(bar)
    }
  }

  function score(review) {
    $('review').hidden = !review
    $('review').dataset.verdict = review?.verdict || ''
    if (!review) return
    $('previous').textContent = review.source === 'backlog' ? t('Backlog → Late', '有积压 → 延迟') : t('Warm cache → Fast', '缓存已预热 → 快')
    $('verdict').textContent = {
      supported: t('Supported', '得到支持'),
      rejected: t('Rejected', '未通过'),
      inconclusive: t('Inconclusive', '证据不足')
    }[review.verdict]
    const loss = review.brier.toFixed(3)
    const base = review.baseline_brier.toFixed(3)
    $('scoreLabel').textContent = t(
      `Brier score ${loss} vs. ${base} for the baseline. Lower is better.`,
      `Brier 分数为 ${loss}，基准为 ${base}。分数越低越好。`)
  }

  function draw() {
    const {seen, updates} = replay[scenario][step - 1]
    const fresh = updates.filter(u => u.at === seen)
    const ask = fresh.find(u => u.action === 'ask')
    const review = fresh.find(u => u.action === 'review')
    const state = ask ? (review ? 'switch' : 'ask') : review?.verdict || 'quiet'
    $('desk').dataset.state = state
    choices.forEach(el => el.setAttribute('aria-pressed', el.dataset.scenario === scenario))
    steps.forEach(el => {
      if (Number(el.dataset.step) === step) el.setAttribute('aria-current', 'step')
      else el.removeAttribute('aria-current')
    })
    diagram(ask || review, ask && review)
    matches(ask || review)
    score(review)
    $('test').hidden = !ask || !!review
    $('next').querySelector('span').textContent = step === 3 ? t('Replay from the start', '从头回放')
      : t('Reveal the next 64 jobs', '查看接下来的 64 次任务')
    if (ask) {
      $('stage').textContent = review ? t('THE AGENT CHANGES DIRECTION', 'AI 改变了探索方向') : t('THE AGENT PICKS A QUESTION', 'AI 自己提出问题')
      const cache = ask.source === 'cache_warm'
      const outcome = document.createElement('span')
      outcome.textContent = cache ? t('will the next job run fast?', '下个任务会快吗？')
        : t('a delay on the next job?', '下个任务会延迟吗？')
      $('question').replaceChildren(cache ? t('If the cache is warm, ', '这次缓存已预热，')
        : t('Can a backlog predict ', '这次有积压，'), outcome)
      $('reason').textContent = review
        ? t(`The cache rule got only ${review.hits} of ${review.pairs} new pairs right. The agent drops it and tests punctuality next.`,
          `缓存规律在新一批 ${review.pairs} 对任务里只命中 ${review.hits} 对。AI 放下这个猜想，转而预测任务能否准时完成。`)
        : t('The agent chose speed as its first target. It will test this prediction on the next 32 pairs.',
          'AI 决定预测任务的快慢。它会用接下来的 32 对任务检验这个猜想。')
      $('threshold').textContent = t(
        `At least ${ask.threshold} correct and a Brier score at least ${ask.min_gain} lower than predicting from the current job’s speed alone.`,
        `至少命中 ${ask.threshold} 对，且 Brier 分数比只看当前任务快慢的预测低至少 ${ask.min_gain}。`)
    } else if (review) {
      $('stage').textContent = t('THE AGENT CHECKS ITS FORECAST', 'AI 核对之前的预测')
      $('question').textContent = review.verdict === 'supported' ? t('The pattern held up.', '这条规律经受住了检验。')
        : t('The evidence fell short.', '这批证据没有支持预测。')
      $('reason').textContent = t(
        `The rule predicted ${review.hits} of ${review.pairs} new pairs correctly. The agent closes this question and finds no new one to ask.`,
        `这条规律在新一批 ${review.pairs} 对任务里命中 ${review.hits} 对。AI 结束了这次验证，暂时没有新问题。`)
    } else {
      $('stage').textContent = t('THE AGENT STAYS QUIET', 'AI 保持安静')
      $('question').textContent = updates.length ? t('One answer was enough.', '这个问题已经验证过了。')
        : t('No question yet.', '还没有值得追问的线索。')
      $('reason').textContent = updates.length
        ? t('The cache rule already passed its test. The agent skips that repeat and finds no other lead strong enough to pursue.',
          '缓存规律已经通过检验。AI 跳过这条旧线索，也没有发现值得继续验证的新规律。')
        : t('In these 32 pairs, no link between different signals passed the checks. Try a different pattern to compare.',
          '这 32 对任务里，不同信号间没有通过筛选的规律。换个情景，看看结果有什么不同。')
    }
  }

  function localize() {
    document.documentElement.lang = zh ? 'zh' : 'en'
    $('language').lang = zh ? 'en' : 'zh'
    $('language').textContent = t('中文', 'English')
    labels.forEach(([el, en]) => { el.textContent = t(en, el.dataset.zh) })
    document.title = 'Curious Loop · ' + document.querySelector('h1').textContent
    const rule = replay.switch[0].updates[0]
    $('criteria').textContent = t(
      `The agent freezes the forecast before seeing the next batch. In that batch, both the current predictor and the next outcome need at least ${rule.min_per_value} true and ${rule.min_per_value} false values each. Support takes at least ${rule.threshold} correct predictions, a conditional test with p ≤ ${rule.max_review_p} and a drop of at least ${rule.min_gain} in mean squared probability error (Brier score) compared with using only the target’s current value.`,
      `AI 在看到下一批记录前固定预测。验证时，当前的预测信号和下一次的目标信号都要满足同一要求，真、假各出现至少 ${rule.min_per_value} 次。要得到支持，预测需命中至少 ${rule.threshold} 对，条件检验的 p 值需 ≤ ${rule.max_review_p}，且概率均方误差（Brier 分数）比只参考目标当前值的基准降低至少 ${rule.min_gain}。`)
    draw()
  }

  $('language').onclick = () => { zh = !zh; localize() }
  choices.forEach(el => { el.onclick = () => { scenario = el.dataset.scenario; draw() } })
  steps.forEach(el => { el.onclick = () => { step = Number(el.dataset.step); draw() } })
  $('next').onclick = () => {
    step = step % 3 + 1
    draw()
    if ($('diagram').getBoundingClientRect().top < 0) $('panels').scrollIntoView()
  }
  localize()
  $('desk').hidden = false
}
