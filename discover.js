'use strict'
{
  const replay = {{REPLAY}};
  const $ = id => document.getElementById(id)
  const params = new URLSearchParams(location.search)
  let zh = params.get('lang') === 'zh'
  let budget = params.get('budget') || '2'
  let answers = params.get('answers') || ''
  if (!/^[012]$/.test(budget)) budget = '2'
  if (!Object.hasOwn(replay, budget + ':' + answers)) answers = ''
  const t = (en, cn) => zh ? cn : en
  const pct = value => Math.round(value * 1000) / 10 + '%'
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const limits = document.querySelectorAll('button[data-budget]')

  function matrix(frame) {
    const board = $('matrix')
    board.replaceChildren()
    function add(text, name) {
      const el = document.createElement('span')
      el.textContent = text
      el.className = name
      board.append(el)
      return el
    }
    function setting(label, count) {
      const size = document.createElement('span')
      size.className = 'size'
      size.textContent = ' · ' + count
      add(label, 'setting').append(size)
    }
    setting(t('Cache only', '只开缓存'), 8)
    setting(t('Batch only', '只开批处理'), 4)
    const summary = [t('Eight cache-only jobs and four batch-only jobs.', '8 次只开缓存，4 次只开批处理。')]
    for (const target of ['fast', 'retry']) {
      add(target === 'fast' ? t('Fast?', '快吗？') : t('Retry?', '重试？'), 'field')
      for (let n = 25; n <= 36; n++) {
        if (n === 33) add('', 'space')
        const id = 'job_' + n
        const known = frame.trace.find(r => r.target === target && r.id === id)
        if (known) {
          add(known.value ? '✓' : '×', known.value ? 'cell yes' : 'cell no')
          summary.push(known.value ? t(`Job ${n} was fast.`, `任务 ${n} 快。`) : t(`Job ${n} was slow.`, `任务 ${n} 慢。`))
        } else if (frame.target === target && frame.id === id) {
          add('?', 'cell active')
          summary.push(t(`The agent chose speed on job ${n}.`, `AI 选中任务 ${n} 的速度。`))
        } else add('?', 'cell')
      }
    }
    summary.push(t('All other results are hidden.', '其他结果未知。'))
    board.setAttribute('aria-label', summary.join(' '))
    const hidden = 24 - frame.trace.length
    $('count').textContent = t(`${hidden} hidden results`, `还有 ${hidden} 个未知结果`)
    for (const key of ['cache', 'batch', 'retry']) {
      const value = pct(frame[key])
      $(key).textContent = value
      $(key).parentNode.querySelector('i').style.width = value
    }
  }

  function ask(frame) {
    const n = frame.id.slice(4)
    $('stage').textContent = t(`AI PICK · CHECK ${answers.length + 1} OF ${budget}`, `AI 自主选择 · 第 ${answers.length + 1} 次核验，共 ${budget} 次`)
    if (!answers) {
      $('question').textContent = t(`Was job ${n} fast with caching alone?`, `任务 ${n} 只开了缓存，\n完成得快吗？`)
      $('reason').textContent = t('Speed and retry both start at 50%. A speed check can teach the agent about seven more jobs with the same setup. A retry tells it little about the others.',
        '快速完成和需要重试的概率都是 50%。查一次速度，有助于判断另外 7 次同样设置的任务能否快速完成。查一次重试，对其他任务帮助很小。')
    } else {
      $('question').textContent = t(`Was job ${n} fast with batching alone?`, `任务 ${n} 只开了批处理，\n完成得快吗？`)
      const fast = frame.trace[0].value
      $('reason').textContent = t(`Job 25 was ${fast ? 'fast' : 'slow'}. For the other seven cache-only jobs, the chance of a fast finish went from 50% to ${pct(frame.cache)}. Batching alone is still uncertain.`,
        `任务 25 完成得${fast ? '快' : '慢'}。另外 7 次只开缓存的任务，快速完成的概率从 50% ${fast ? '升到' : '降到'} ${pct(frame.cache)}。只开批处理的效果还不确定。`)
    }
    $('gain').textContent = frame.gain.toFixed(3)
    $('noise').textContent = frame.noise_gain.toFixed(3)
  }

  function stop(frame) {
    $('stage').textContent = t('STOP · NO CHECKS LEFT', '停止探索 · 剩余 0 次核验')
    $('again').textContent = t('Try different answers', '换个结果试试')
    if (!answers) {
      $('question').textContent = t('No checks allowed.', '这次不核验。')
      $('reason').textContent = t('The first 24 jobs were fast with both settings on and slow with both off. Which setting mattered is still unclear.',
        '前 24 次任务里，两个设置都开就快，都关就慢。究竟哪个设置更有用，仍然无法判断。')
      $('result').textContent = t('All 24 results stay hidden.', '24 个结果全部保留为未知。')
      $('takeaway').textContent = t('Allow one check to see which question the agent chooses first.', '允许核验一次，看看 AI 会先问什么。')
      $('again').textContent = t('Allow one check', '允许核验一次')
      return
    }
    if (answers.length === 1) {
      const fast = frame.trace[0].value
      $('question').textContent = t('One answer changed the forecasts.', '一个答案改变了其他任务的预测。')
      $('reason').textContent = t(`Job 25 was ${fast ? 'fast' : 'slow'}. The chance of a fast finish for another cache-only job moved from 50% to ${pct(frame.cache)}. The retry forecast stayed at 50%.`,
        `任务 25 ${fast ? '快' : '慢'}。其他只开缓存的任务，快速完成的概率从 50% 变为 ${pct(frame.cache)}。重试的预测仍为 50%。`)
      $('result').textContent = t('What about batching alone?', '只开批处理，又会怎样？')
      $('takeaway').textContent = t('The agent stops here. Try a limit of two to check the other setting.', 'AI 遵守次数限制，停在这里。试试把上限改为两次，再核验另一种设置。')
    } else {
      const [heading, title] = {
        '00': ['Both settings may be needed.', '两个设置可能要一起开。'],
        '01': ['Batching looks more promising.', '批处理可能更有用。'],
        '10': ['Caching looks more promising.', '缓存可能更有用。'],
        '11': ['Either setting may be enough.', '两种设置可能单独开就够了。']
      }[answers]
      $('question').textContent = t(heading, title)
      const a = frame.trace[0].value
      const b = frame.trace[1].value
      $('reason').textContent = t(`Job 25 was ${a ? 'fast' : 'slow'} with caching alone. Job 33 was ${b ? 'fast' : 'slow'} with batching alone. Two results can shift a forecast, but they cannot establish a cause.`,
        `任务 25 只开缓存，完成得${a ? '快' : '慢'}。任务 33 只开批处理，完成得${b ? '快' : '慢'}。两次结果能改变预测，还不足以证明因果关系。`)
      $('result').textContent = t('Why leave retries unchecked?', '为什么一次重试都没查？')
      $('takeaway').textContent = t('Retries were equally common with both settings on or off. Knowing one retry would barely change the odds for other jobs.',
        '两个设置都开或都关时，重试各占一半。知道一次任务有没有重试，几乎不能改善其他任务的预测。')
    }
  }

  function draw() {
    const frame = replay[budget + ':' + answers]
    const done = frame.action === 'stop'
    $('desk').dataset.state = frame.action
    $('desk').dataset.limit = budget
    $('desk').dataset.answers = answers
    limits.forEach(el => el.setAttribute('aria-pressed', el.dataset.budget === budget))
    matrix(frame)
    $('comparison').hidden = done
    $('outcome').hidden = !done
    $('fast').hidden = $('slow').hidden = done
    $('again').hidden = !done
    if (done) stop(frame)
    else ask(frame)
  }

  function localize() {
    document.documentElement.lang = zh ? 'zh' : 'en'
    $('language').lang = zh ? 'en' : 'zh'
    $('language').textContent = t('中文', 'English')
    labels.forEach(([el, en]) => { el.textContent = t(en, el.dataset.zh) })
    document.title = 'Curious Loop · ' + document.querySelector('h1').textContent
    draw()
  }

  function change(sequence) {
    answers = sequence
    draw()
    const desk = $('desk').getBoundingClientRect()
    if (desk.top < 0 || desk.bottom > innerHeight) {
      if (desk.height <= innerHeight) $('desk').scrollIntoView({ block: 'nearest' })
      else $('decision').scrollIntoView({ block: 'end' })
    }
    $('question').focus({ preventScroll: true })
  }

  $('language').onclick = () => { zh = !zh; localize() }
  limits.forEach(el => {
    el.onclick = () => {
      if (budget === el.dataset.budget) return
      budget = el.dataset.budget
      answers = ''
      draw()
    }
  })
  $('reset').onclick = () => { answers = ''; draw() }
  $('fast').onclick = () => change(answers + '1')
  $('slow').onclick = () => change(answers + '0')
  $('again').onclick = () => {
    if (budget === '0') budget = '1'
    change('')
  }
  localize()
  $('desk').hidden = false
}
