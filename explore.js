'use strict'
{
  const $ = id => document.getElementById(id)
  const records = JSON.parse($('data').content.textContent)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const repo = 'https://github.com/263311487-ux/curious-loop/'
  const docs = repo + 'blob/main/docs/'
  const base = location.protocol === 'file:' ? 'https://263311487-ux.github.io/curious-loop/' : location.href
  let zh = new URLSearchParams(location.search).get('lang') === 'zh'
  let branch = 'same'
  let index = 0

  const t = (en, cn) => zh ? cn : en
  function route(path) {
    const url = new URL(path, base)
    if (zh) url.searchParams.set('lang', 'zh')
    return url.href
  }

  function localize() {
    document.documentElement.lang = zh ? 'zh' : 'en'
    document.title = t('Curious Loop · One folder, one discovery at a time', 'Curious Loop · 给它一个文件夹，它会先查什么？')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
    $('language').textContent = t('中文', 'English')
    $('home').href = $('notes').href = route('index.html')
    $('scripts').href = docs + 'field-notes.md' + t('', '#中文复验')
    $('paired').href = docs + 'paired.md' + t('', '#中文上手')
    $('guide').href = docs + 'explore.md' + t('', '#中文上手')
    $('feedback').href = repo + 'issues/new?template=' + t('feedback.yml', 'feedback-zh.yml')
    $('download').href = new URL('downloads.html#explore', base).href
  }

  function line(label, value, style = '') {
    const row = document.createElement('div')
    row.className = 'proofline'
    const key = document.createElement('span')
    key.textContent = label
    const result = document.createElement('strong')
    result.textContent = value
    result.className = style
    row.append(key, result)
    $('proof').append(row)
  }

  const kind = event => event.receipt ? event.receipt.kind : event.action
  function draw(move = false) {
    const past = records[branch].slice(0, index + 1)
    const event = past[index]
    const receipt = event.receipt
    const state = kind(event)
    const quiet = state === 'quiet'
    const tags = {
      'missing-script': t('Missing script', '脚本缺失'),
      paired: t('Lost successes', '逐题比对'),
      recheck: t('Rechecked', '复查旧发现'),
      quiet: t('Quiet', '保持安静')
    }
    const active = quiet ? '' : state === 'paired' ? 'C' : 'AB'
    for (const key of 'ABC') {
      for (const prefix of ['file', 'line']) {
        const el = $(prefix + key)
        el.classList.toggle('active', active.includes(key))
        el.classList.toggle('run', prefix === 'line' && active.includes(key))
      }
    }
    $('pass').textContent = t('PASS ' + event.pass, '第 ' + event.pass + ' 轮')
    $('proof').replaceChildren()
    $('steps').replaceChildren()
    for (const entry of past) {
      const item = document.createElement('li')
      const number = document.createElement('b')
      number.textContent = entry.pass
      item.append(number, tags[kind(entry)])
      $('steps').append(item)
    }
    $('type').textContent = tags[state]
    $('detailLink').textContent = t('See the evidence ↗', '查看证据 ↗')
    $('cue').textContent = t('Next question', '下一问')
    if (state === 'missing-script') {
      $('decision').textContent = t('Start with a claim we can test directly. Does the package define the command in its own guide?', '先查一个能当场验证的问题。指南里提到的命令，在这个项目的脚本清单里找得到吗？')
      $('hubText').textContent = t('Compare', '核对')
      $('title').textContent = t('The guide says “check”. The script is missing.', '指南写着 check，脚本清单里却没有。')
      $('explanation').textContent = t('In clean-css 5.3.3, the README names a command that none of the four declared scripts match.', 'clean-css 5.3.3 的 README 提到了一条命令，清单里的四个脚本都对不上。')
      line(receipt.source, 'npm run ' + receipt.script, 'lost')
      line('package.json', 'browserify · bench · lint · test')
      $('ask').textContent = t('Would lint check the same files?', '换成 lint，检查的还是同一批文件吗？')
      $('detailLink').href = route('scripts.html?mode=trace')
    } else if (state === 'paired') {
      const c = receipt.comparison
      $('hubText').textContent = t('Pair tasks', '逐题比对')
      $('decision').textContent = t('The document check is in memory. Match the two published runs by task ID and look for wins that disappeared.', '文档核对结果已经记下。接着按题号对齐两轮公开评测，寻找先前答对、后来没答对的题。')
      $('title').textContent = t('Up ' + c.net + ' overall. Which ' + c.lost + ' wins disappeared?', '总分涨了 ' + c.net + '，却丢了 ' + c.lost + ' 道曾经答对的题。')
      $('explanation').textContent = t('The two runs solved different tasks. Even pytest stayed at 14 of 19 while two results swapped.', '两轮答对的题目变了。即使是两次都答对 14/19 的 pytest，也有一得一失。')
      line('SWE-bench Verified', c.before + '/' + c.total + ' → ' + c.after + '/' + c.total)
      line(t('Gained / lost', '新增 / 丢失'), '+' + c.gained + ' / −' + c.lost, 'lost')
      $('ask').textContent = t('Would pytest #6197 and #5787 switch again under matched conditions?', '相同条件下复测，pytest 的 6197 和 5787 还会发生变化吗？')
      $('detailLink').href = route('paired.html')
    } else if (state === 'recheck') {
      $('hubText').textContent = t('Recheck', '复查')
      $('decision').textContent = t('The example changed in our copy. Recheck the earlier finding before looking for anything new.', '示例副本里有个词变了。先回头复查之前的发现，再找新线索。')
      $('title').textContent = t('The new name matches. Is the coverage the same?', '改过的名称对上了，检查范围也一样吗？')
      $('explanation').textContent = t('Only our sample changed. The declaration exists, but a name match cannot tell us what lint checks.', '这次只改了演示副本。清单里确实有 lint，单凭名称无法确认它具体检查哪些文件。')
      line(t('Original example', '原始示例'), 'npm run check', 'lost')
      line(t('Edited copy', '修改后的副本'), 'npm run lint', 'gain')
      $('ask').textContent = t('What changed when the project added lint?', '项目当初加入 lint 时，还改了什么？')
      $('detailLink').href = route('scripts.html?mode=trace')
    } else {
      $('hubText').textContent = t('Stop', '停止')
      $('decision').textContent = t('The supported checks found nothing new. Keep the earlier questions on record and stop here.', '在支持的检查范围内，没有新的发现。保留之前的问题，这一轮到此为止。')
      $('title').textContent = t('Nothing new. No repeat alert.', '没有新发现，这一轮不打扰你。')
      $('explanation').textContent = t('The CLI stays silent on this pass by default. The saved questions still need evidence.', '命令行默认不会在这一轮输出消息。之前留下的问题仍需要证据才能回答。')
      line(t('Saved findings', '已记录的发现'), past.filter(e => e.receipt).length)
      line(t('New alerts', '本轮新提醒'), 0, 'gain')
      $('cue').textContent = t('Try again', '再试一次')
      $('ask').textContent = branch === 'same' ? t('Restart and change check to lint on the first pass.', '重新开始，在第一轮就把 check 换成 lint。') : t('Restart and leave the files unchanged this time.', '重新开始，这一次保持文件原样。')
      $('detailLink').textContent = t('How it decides ↗', '查看判断规则 ↗')
      $('detailLink').href = $('guide').href
    }

    $('advance').textContent = quiet ? t('Try your own folder', '试试自己的目录') : t('Keep exploring', '继续探索')
    $('edit').hidden = quiet || branch !== 'same'
    $('desk').hidden = false
    if (move) {
      $('title').focus({ preventScroll: true })
      const target = $('desk').offsetHeight > innerHeight ? $('type') : $('desk')
      target.scrollIntoView({ block: 'nearest' })
      if ($('advance').getBoundingClientRect().bottom > innerHeight) {
        target.scrollIntoView({ block: 'start' })
      }
    }
  }

  $('advance').onclick = () => {
    if (index + 1 === records[branch].length) {
      $('install').open = true
      $('install').querySelector('summary').focus()
      $('install').scrollIntoView({ block: 'nearest' })
      return
    }
    index++
    draw(true)
  }
  $('edit').onclick = () => {
    branch = index === 0 ? 'early' : 'later'
    index++
    draw(true)
  }
  $('reset').onclick = () => {
    branch = 'same'
    index = 0
    $('install').open = false
    draw(true)
  }
  $('language').onclick = () => {
    zh = !zh
    localize()
    draw()
  }
  localize()
  draw()
}
