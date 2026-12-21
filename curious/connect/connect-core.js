// Browser counterpart of wander.compare. Tests pin this vocabulary to data/signals.json.
(() => {
  'use strict'
  const words = {
  "cues": "increase increases increased increasing decrease decreases decreased decreasing reduce reduces reduced reducing raise raises raised raising lower lowers lowered lowering higher larger smaller less more shorten shortens shortened shortening shorter longer slower faster wider narrower double doubles doubled doubling halve halves halved halving vary varies varying changes changed changing adjust adjusted adjusting cuts cutting add adding added extend extending extended boost boosts boosted improve improves decline declines drops dropped grow grows shrink shrinks slows speeds rises rising fell falls jumped tighten loosen extra fewer frequent colder warmer deeper shallower scaled scaling alter altering expanded expand tightening longest largest greater high low thicker thinner narrow falling thin thick tall closer expanding shifted shifting lengthening lengthened slowed shrank accelerated intensified triples tripled fast slow half twice measured measuring measure altered broaden split tune tuning try tried different comparing compare tested testing cut change",
  "han": "增加 提高 增大 增长 上升 提升 升高 加大 加长 增多 变多 延长 降低 减少 缩小 缩短 减小 降到 减半 下调 下降 减慢 减低 变少 改变 调整 调节 改动 翻倍 加倍 加快 放大 变大 变小 变长 变短 变快 变慢 放慢 加速 减速 增强 减弱 升至 降至 提前 推迟 放宽 收紧 调高 调低 越多 越少 越快 越慢 越长 越短 更快 更慢 更长 更短 更低 更高 过高 过低 加入 去掉 拉大 拉长 拉高 加宽 加厚 加重 拉低 放小 压缩 放缓 缩减 减轻 变高 变低 越高 越低 越大 越小 越宽 越窄 太大 太小 太长 太短 太高 太低 太快 太慢 太宽 太窄 高于 低于 大于 小于 变宽 变窄 加深 变浅 变厚 变薄 变强 变弱 多大 多远 多久 多长 多高 多低 多少 多厚 多宽 多深 调到 调成 换成 缩到 加到 增至 减到 设为 设置 测量 测试 试试 对比 比较 试了 分别 几种 几次 几秒 几分 不同",
  "plain": "monday tuesday wednesday thursday friday saturday sunday morning afternoon evening yesterday today tomorrow january february march april june july august september october november december month year days week weekend hours minutes seconds shared both common using because before after when then only which about their where there under from through with will must have could should every some needs need reports report update updated meeting page link example note notes file people team teams work draft general information overview standard template dashboard documentation status review results effect impact affects affect caused causes lead leads make makes than around while until your our the and for was were had too its into out did has that what now all changes",
  "calendar": "周一 周二 周三 周四 周五 周六 周日 本周 下周 上周 周末 星期一 星期二 星期三 星期四 星期五 星期六 星期日 今天 昨天 明天 下午 上午 早上 晚上 报告 更新 文档 团队 任务 记录 进度 时候 情况 影响 样例 方案 模板 标准 说明",
  "hanBreak": "的在了会是也让与和着有要用将后前从把越可就而则被到比",
  "legacy": "about after also another before between both could each every example first from have into just like more most must need only other over same should some such than that their them then there these they this those time under very were what when where which while will with would your todo note notes test tests using data here much without does make results result across open question different through longer agent agents system model models file files text example project change 这个 那个 这些 那些 可能 需要 可以 我们 他们 还是 一个 没有 已经 如何 是否 如果 但是 以及 所以 然后 发现 问题 结果 变化 测试 数据 系统 时间 记录 因为 通过 之间 使用 时候 现在 什么 这里 不同 需要一个 我们可以",
  "separate": "the two for any how you its had are has may was and our you can too few an or on at it if we by to of so as up do in my is me no be us go he she",
  "measure": "(?<![a-z0-9])\\d{1,12}(?:\\.\\d{1,12})?\\s*(?:%|°[cf]?|(?:ms|s|m|mm|cm|kg|hz|px|kb|mb|fps|rpm|ml|g|h|hours?|minutes?|seconds?|inches|feet|metres?|meters?)\\b)|(?:\\d{1,12}(?:\\.\\d{1,12})?|[零一二两三四五六七八九十百千万半]{1,10})(?:毫秒|秒|分钟|小时|厘米|毫米|次|倍|个|件|度|米|克|档|种|级|组|张|秒钟|毫升)|\\bhow (?:much|many|long|short|far|high|low|often|big|small|wide|deep)\\b",
  "hanNouns": "时间 时长 长度 距离 宽度 大小 速度 频率 比例 时差 密度 精度"
}
  const set = s => new Set(s.split(' '))
  const stop = set(words.legacy)
  const plain = set(words.plain+' '+words.calendar+' '+words.cues)
  const split = set(words.plain+' '+words.calendar+' '+words.cues+' '+words.separate)
  const hanBreak = new RegExp(words.han.split(' ').join('|')+'|['+words.hanBreak+']')
  const cue = new RegExp('\\b(?:'+words.cues.split(' ').join('|')+')\\b|'+words.han.split(' ').join('|'),'i')
  const measures = new RegExp(words.measure,'ig')
  const calendar = words.calendar.split(' ')
  const han = /[\u3400-\u9fff]/
  const marked = /\x60([\p{L}\p{N}_-][\p{L}\p{N}_ -]{0,46}[\p{L}\p{N}_-])\x60/gu
  const skip = /^\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s+)?(?:\[[xX]\]|\[[^\[\]]+\]:)/
  const nav = /<[^<>]*>|(?:https?:\/\/|www\.)\S+|!?\[[^\[\]]*\](?:\([^)]*\)|\[[^\[\]]*\])/gi

  function sentences(note) {
    const parts = []
    let fence = ''
    note.replace(/^\uFEFF/,'').split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/).forEach((raw,i)=>{
      const opening = raw.match(/^ {0,3}(\x60{3,}|~{3,})/)
      if(fence) {
        if(opening && opening[1].startsWith(fence) && !raw.slice(opening[0].length).trim()) fence=''
        return
      }
      if(opening) { fence=opening[1]; return }
      if(/^ {0,3}#{1,6}[ \t]+.+/.test(raw) || skip.test(raw)) return
      const blank = match => ' '.repeat(match.length)
      const line = raw.replace(nav,blank)
      const text = line.replace(/(?<![\p{L}\p{N}_])[#＃][\p{L}\p{N}_-]+/gu,blank)
      let start = 0
      for(const end of text.matchAll(/(?<=[。！？])|(?<=[.!?])\s+|$/g)) {
        const s = text.slice(start,end.index)
        if(s.trim()) parts.push({s,line,start,number:i+1})
        start=end.index+end[0].length
      }
    })
    return parts
  }

  function informative(term) {
    if(plain.has(term) || cue.test(term)) return false
    if(han.test(term)) return !hanBreak.test(term) && !calendar.some(w=>term.includes(w))
    return term.split(' ').some(t=>!split.has(t))
  }

  function vocabulary(parts) {
    const sizes = new Map()
    for(const {s} of parts) for(const m of s.matchAll(marked)) {
      const t=m[1].toLowerCase()
      if(stop.has(t) || !/\p{L}/u.test(t)) continue
      if(!sizes.has(t.length)) sizes.set(t.length,new Set())
      sizes.get(t.length).add(t)
    }
    return sizes
  }

  function index(parts,phrases) {
    const hits = new Map()
    for(const {s,line,start,number} of parts) {
      const signature = s.replace(/[^\p{L}\p{N}]+/gu,'').toLowerCase()
      const positions = [...s.matchAll(new RegExp(cue,'gi')),...s.matchAll(measures)].map(m=>m.index)
      function add(term, pos, mark=false) {
        const change=positions.some(p=>p>=pos-36 && p<pos+term.length+36)
        const prev=hits.get(term)
        const rank=2*Number(mark)+Number(change)
        if(prev && prev.rank>=rank) return
        hits.set(term,{line,number,signature,pos:start+pos,mark,change,rank})
      }
      if(phrases.size) for(const m of s.matchAll(/(?<![\w-])(?=[\w-])|(?=[\u3400-\u9fff])/g)) {
        const i=m.index
        for(const [size,terms] of phrases) {
          const end=i+size
          const t=s.slice(i,end).toLowerCase()
          if(!terms.has(t) || (/[\x00-\x7f]$/.test(t) && /[\w-]/.test(s[end]||''))) continue
          add(t,i,s[i-1]==='\x60' && s[end]==='\x60')
        }
      }
      for(const m of s.matchAll(/[a-zA-Z][\w.-]*/g)) {
        const word=m[0].toLowerCase().replace(/[.-]+$/,'')
        if(word.length>=4 && word.length<=48 && !stop.has(word) && !word.includes('.')) add(word,m.index)
      }
      const runs = [...s.matchAll(/[\u3400-\u9fff]+/g)]
      for(const m of runs) for(let i=0;i<m[0].length-1;i++) {
        for(let n=4;n>=2;n--) {
          if(i+n>m[0].length) continue
          const t=m[0].slice(i,i+n)
          if(!stop.has(t) && !'的在了会是也让与和着时有要'.includes(t[0]) && !'的在了会是也让与和着时有要'.includes(t[n-1])) add(t,m.index+i)
        }
      }
      for(const m of s.matchAll(new RegExp(words.hanNouns.split(' ').join('|'),'g'))) add(m[0],m.index)
      let last=[]
      for(const m of s.matchAll(/[a-zA-Z][a-zA-Z0-9_-]{1,47}/g)) {
        if(split.has(m[0].toLowerCase())) { last=[]; continue }
        const prev=last[last.length-1]
        if(prev && s.slice(prev.index+prev[0].length,m.index)!==' ') last=[]
        last.push(m)
        if(last.length>3) last.shift()
        for(let n=2;n<=last.length;n++) {
          const i=last[last.length-n].index
          const term=s.slice(i,m.index+m[0].length).toLowerCase()
          if(term.length<=48) add(term,i)
        }
      }
      for(const m of runs) for(let i=0;i<m[0].length-4;i++) {
        for(let n=5;n<=7 && i+n<=m[0].length;n++) {
          const t=m[0].slice(i,i+n)
          if(!hanBreak.test(t)) add(t,m.index+i)
        }
      }
    }
    return hits
  }

  function excerpt(hit) {
    const {line,number,pos}=hit
    const start=Math.max(0,pos-46),end=Math.min(pos+90,line.length)
    const text=(start?'…':'')+line.slice(start,end).trim()+(end<line.length?'…':'')
    return {line:number,text}
  }

  function compare(left,right,{loose=false}={}) {
    for(const input of [left,right]) {
      if(typeof input!=='string' || new TextEncoder().encode(input).length>8192) throw Error('Expected text of at most 8192 UTF-8 bytes.')
    }
    const parts=[sentences(left),sentences(right)]
    const phrases=vocabulary(parts.flat())
    const [a,b]=parts.map(entries=>index(entries,phrases))
    let result={term:null,reason:'none',passages:[],open:false}
    let best=-1
    for(const [term,x] of a) {
      const y=b.get(term)
      if(!y || x.signature===y.signature) continue
      const marks=Number(x.mark)+Number(y.mark)
      const supported=x.change && y.change && informative(term)
      const score=marks*400+Number(supported)*200+term.length*(/[^\x00-\x7f]/.test(term)?2:1)
      if(score<=best) continue
      best=score
      const reason=marks?'marked':supported?'change':'weak'
      result={term,reason,passages:[excerpt(x),excerpt(y)],open:loose || reason!=='weak'}
    }
    return result
  }

  globalThis.CuriousConnect = {compare}
})()
