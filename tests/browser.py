"""Offline browser regression test on the standard GitHub Ubuntu image."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

data = json.loads(Path('data.json').read_text())
assert data['sources']['Shortregister']['rows'] or (data['sources']['Shortregister'].get('fallback') and data['sources']['Shortregister']['total']==0)
assert data['sources']['Selskap']['articles']
source = Path('index.html').read_text()
checks = """
let tests=[]
function check(ok){tests.push(!!ok)}
drawDesk(data)
check($('deskStats').children.length===4)
{
 const keys=['2025Q4','2026Q1','2026Q2','2026Q3']
 const f=Object.fromEntries(keys.map((k,i)=>[k,{values:{revenue:[[167.5],[179.6,190],[193.8,192.4],[185.2,162.9]][i]}}]))
 const m=revenueModel(f,keys)
 check(m.key==='2026Q4' && m.value===172 && m.alt===190)
 check(!revenueModel({...f,'2026Q4':{}},keys))
 check(!revenueModel({...f,'2026Q1':{}},keys))
 check(revenueModel(Object.fromEntries(['2026Q1','2026Q2','2026Q3','2026Q4'].map((k,i)=>[k,f[keys[i]]])),['2026Q1','2026Q2','2026Q3','2026Q4']).key==='2027Q1')
 prepareMetrics(f,keys,keys[3])
 $('deskStats').children[1].click()
 check($('points').children.length===5 && $('drawing').querySelector('.future'))
 $('openEstimate').click()
 check($('readMetric').innerText.includes('≈172') && $('readMetric').innerText.includes('190 mill.'))
 check($('financial').scrollWidth<=$('financial').clientWidth+1)
 $('points').children[3].click()
 check($('readMetric').innerText.includes('185,2'))
 $('deskStats').children[0].click()
 drawDesk(data)
}
check($('points').children.length===4)
for(const metric of $('deskStats').children){
 metric.click()
 check(metric.getAttribute('aria-pressed')==='true' && !$('drawing').innerHTML.includes('NaN'))
 $('points').children[0].click()
 check($('readMetric').textContent.includes($('points').children[0].textContent))
}
$('deskStats').children[0].click()
$('allPages').click()
check($('sections').classList.contains('expanded'))
$('more').click()
check(!$('sections').classList.contains('expanded'))
check($('focus').innerText.includes('Investorbrief'.toUpperCase()))
check($('home').hidden===false)
$('channels').children[1].click()
check(!document.querySelector('#feedStream .indirect'))
$('channels').children[0].click()
for(const a of document.querySelectorAll('#rail nav a')){
 history.replaceState(null,'',a.hash)
 pageView()
 check(!document.querySelector(a.hash).hidden && document.querySelectorAll('.page:not([hidden])').length===1)
}
history.replaceState(null,'','#home')
pageView()
check($('desk').scrollWidth<=$('desk').clientWidth+1)
$('deskRanges').children[1].click()
check(deskPeriod===24)
$('deskRanges').children[3].click()
check(deskPeriod===720)
{
 const now=Date.now(),at=new Date(now-600000).toISOString()
 const rows=['Class 8 orders climb','Class 8 orders rebound','Kongsberg Automotive reports results'].map((title,i)=>({title,url:'https://example.org/'+i,kind:i===2?'Selskap':'Bransje',date:new Date(now-7200000).toISOString(),found:new Date(now-1000).toISOString()}))
 check(deskRows(rows,0,{at,urls:[rows[2].url]},now).length===1)
 check(deskRows(rows,24,null,now).length===2)
 check(!deskRows(rows,24,null,now+86400000).length)
}
check($('shortlist').querySelectorAll('tr').length>1)
check($('feed').children.length>1)
$('tabs').children[1].click()
check($('feed').innerText.includes('Kongsberg'))
$('search').value='zzzzzzzz';feed();check($('feed').innerText.includes('Ingen'))
$('f2').value='19.6';$('f0').value=2;$('f1').value=10;calc();check($('result').innerText.includes('0,105'))
$('f2').value=-2;calc();check($('result').innerText.includes('0,000'))
$('f3').value=101;calc();check($('result').innerText.includes('Kontroller'))
check(document.documentElement.scrollWidth<=innerWidth)
if(typeof reportView==='function'){
 const keys=Object.keys(data.financials?.reports||{}).sort()
 if(keys.length){
   const key=keys.at(-1),row=data.financials.reports[key].values
   check($('reportstatus').innerText.includes(periodName(key)))
   check($('deltas').innerText.includes(fmt(row.revenue[0])))
 }
 const vals={revenue:[195,167.5,755,712.8],ebit:[9,9.4,35.5,13.6],margin:[4.6,5.6,4.7,1.9],net:[2,2.8,18.8,0.2],debt:[100,107.9,100,107.9],ocf:[20,22.4,37.3,58.5],roce:[10,4.4,10,4.4]}
 reportView({sources:data.sources,financials:{reports:{'2026Q4':{url:'https://example.org/',values:vals,topics:{},pages:1}},attempt:data.attempt}})
 check($('reportstatus').innerText.includes('Q4 2026') && trailingEBIT===35.5 && Number($('f2').value)===18.8)
 check($('brief').innerText.includes('Q4 2026'))
}
if(typeof eventGroups==='function'){
 let t=Date.now()
 const samples=[1,26,200,730,-1].map((h,i)=>({date:new Date(t-h*3600000).toISOString(),kind:'Selskap',title:'Example',url:'https://example.org/'+i}))
 check([24,168,720].every((hours,i)=>eventGroups(samples,hours,t).length===i+1))
 for(let i of [0,2,1]){$('ranges').children[i].click();check(activityHours===[24,168,720][i])}
 const q=data.sources['Euronext MiFID II']?.quote
 if(q){
  $('resetquote').click()
  check(Number($('f0').value)===q.price && $('disclaimer').innerText.includes('Euronext'))
  $('manual').value='2,50';$('manual').dispatchEvent(new Event('input'));showQuote()
  check($('f0').value==='2,50')
  $('resetquote').click();check(Number($('f0').value)===q.price)
 }
}
if(typeof renderAwards==='function'){
 const fixture={financials:{reports:{'2026Q1':{awards:{total:77.2,dcs:6.9,fcs:70.3}},'2026Q2':{awards:{total:135,dcs:72,fcs:63}},'2026Q3':{awards:{total:142,dcs:72,fcs:70}}}}}
 renderAwards(fixture)
 check($('awardytd').innerText.includes('354,2') && $('awardytd').innerText.includes('35,5'))
 for(let [i,value] of [[1,'72,0'],[2,'70,0'],[0,'142,0']]){
  $('awardtabs').children[i].click()
  check($('awardread').innerText.includes(value+' MEUR'))
 }
 fixture.financials.reports['2026Q4']={awards:{total:900,dcs:10,fcs:20}}
 renderAwards(fixture)
 check($('awardwarn').innerText.includes('Q4 2026')&&!$('awardtable').innerText.includes('900,0'))
}
if(typeof sourceHealth==='function'){
 const t=Date.parse('2026-12-17T06:26:00Z'),at=new Date(t).toISOString()
 check(quoteAge('2026-12-16T15:25:00Z',t).includes('sist registrert'))
 check(quoteAge('2026-12-16T15:25:00Z',t+4*3600000).includes('eldre'))
 check(sourceHealth({},at,t+46*60000).issues.length===1)
 check(sourceHealth({A:{status:'ok',updated:at,fallback:true}},at,t).reserve.length===1)
 check(sourceHealth({A:{status:'error',updated:at}},at,t).failed[0]==='A')
 check(sourceHealth({A:{status:'limited',updated:at}},at,t).limited[0]==='A')
}
{
 const t=Date.parse('2027-02-01T10:00:00Z')
 activity=[]
 refreshHighlights(t)
 check($('nx').hidden)
 activity=[{kind:'Konkurrent',title:'ZF steering actuator',date:new Date(t-3600000).toISOString(),url:'https://example.org/story'}]
 refreshHighlights(t)
 check(!$('nx').hidden && $('nx').innerText.includes('ZF steering actuator') && recentBrief(t).includes('ZF steering actuator'))
 refreshHighlights(t+31*86400000)
 check($('nx').hidden && !recentBrief(t+31*86400000))
}
{
 const t=Date.now()
 activity=['Nexteer steering','KOA garanti','Sector update'].map((title,i)=>({kind:i===1?'Selskap':'Bransje',title,date:new Date(t-3600000+i).toISOString(),url:'https://example.org/'+i}))
 drawDesk(data,t)
 const cards=$('glance').children
 check(cards.length===2 && cards[0].innerText.includes('KOA garanti') && cards[1].innerText.includes('Nexteer'))
 cards[1].click()
 check(channel==='market' && $('feedStream').querySelector('.spotlight')?.textContent.includes('Nexteer'))
 cards[0].click()
 check(channel==='koa' && !$('feedStream').querySelector('.indirect'))
 activity=[]
 drawDesk(data,t)
 cards[1].click()
 check(deskPeriod===720 && !spotlight)
}
{
 const rows={'2026-12-16 16:25':[2,...Array(11).fill(10)],'2026-12-17 16:25':[2.2,11,12,10,9,8,11,11,10,9,9,10]}
 const end=relativeSeries(Object.entries(rows))[1]
 check(Math.abs(end.lines[0]-10)<1e-6 && Math.abs(end.lines[1]-10)<1e-6 && Math.abs(end.lines[2])<1e-6)
 const sample={sources:{'Euronext MiFID II':{quote:{notice:'Euronext'}}},autoEurope:{ids:basketIDs,rows}}
 comparison(sample)
 check($('relative').querySelectorAll('polyline').length===3)
 check($('relative').querySelectorAll('details a').length===11)
 const jump=$('peerLink')
 check(jump.getBoundingClientRect().height>0 && jump.getBoundingClientRect().top<innerHeight && jump.scrollWidth<=jump.clientWidth+1)
 check(jump.innerText.includes('Bransje · 11') && jump.innerText.includes('Bildeler · 5'))
 history.replaceState(null,'',jump.hash)
 pageView(true)
 check(!$('stock').hidden && $('relative').querySelector('details').open && $('relative').getBoundingClientRect().width>0)
 history.replaceState(null,'','#home')
 pageView()
 check($('relative').textContent.includes('KOA slo 7 av 11'))
 check(new Set([...suppliers,...maker,...tyres]).size===11 && !sector.includes(0))
 $('benchTabs').lastElementChild.click()
 check(spanChoice==='Alt' && $('relative').textContent.includes('OPmobility'))
 sample.autoEurope.rows['2026-12-17 16:25'][1]=null
 comparison(sample)
 check(!$('relative').querySelector('svg'))
}
{
 const now=Date.parse('2026-12-19T12:00:00Z')
 const call={kind:'Selskap',title:'KOA01 Exercise of Call Option',url:'https://example.org/2026/koa01--exercise-of-call-option/',date:'2026-12-11T00:00:00Z'}
 const duplicate={...call,kind:'Børs',url:'https://example.org/exchange',found:'2026-12-19T11:00:00Z'}
 check(!deskRows([call,duplicate],0,{at:'2026-12-19T10:00:00Z',urls:[call.url]},now).length)
 check(!useful({kind:'Medier',title:'Kongsberg Automotive Share Price (KOA.OL)'}))
 check(useful({kind:'Medier',title:'Kongsberg Automotive wins steering contract'}))
 const events=['Class 8 orders climb','Class 8 orders fall'].map((title,i)=>({kind:'Bransje',date:'2026-12-19T10:00:00Z',title,url:'https://example.org/'+i}))
 check(deskRows(events,24,null,now).length===2)
 activity=[call,...events]
 drawDesk(data,now)
 check($('dueNow').textContent.includes('22. des.') && $('dayNow').textContent.includes('2 bransje'))
 drawDesk(data,Date.parse('2026-12-30T12:00:00Z'))
 check(!$('dueNow').textContent.includes('KOA01'))
 $('dayNow').click()
 check(deskPeriod===24 && channel==='all')
}
{
 const sample={'2026-12-22 15:59':Array(12).fill(10),'2026-12-22 16:25':Array(12).fill(11)}
 const alt=Object.fromEntries(Object.keys(sample).map(d=>[d,Object.fromEntries(deIds.map(id=>[id,10]))]))
 const wide=commonSample(marketRows({rows:sample,alt}))
 check(wide.alt && wide.parts.length===7 && wide.members.length===17)
 check(Math.abs(relativeSeries(wide.rows,wide.parts,wide.members)[1].lines[2]-110/17)<.00001)
 const extra={'2026-12-23 10:14':Object.fromEntries(basketIDs.slice(0,10).map(id=>[id,12]))}
 const reduced=commonSample(marketRows({rows:sample,extra}))
 check(reduced.members.length===9 && !reduced.alt)
 check(!marketRows({extra:{'2026-12-23 10:14':{[basketIDs[0]]:10}}}).length)
 const reports=data.financials.reports
 if(reports['2026Q3']?.capital){
  workingCapital(Object.fromEntries(Object.entries(reports).filter(([k])=>k<='2026Q3')))
  check($('wcTop').textContent.includes('153,8') && $('wc').textContent.includes('+6,7') && $('wc').textContent.includes('+28,7'))
  workingCapital(reports)
 }
}
{
 const url='https://example.org/cmd.pdf'
 const d={kind:'CMD',label:'Test CMD',topics:{},found:new Date().toISOString(),digest:'abc123',signals:[{kind:'margin',value:6.5,page:3}]}
 const items=slides({...data.financials,decks:{docs:{[url]:d,[url+'?copy']:d}}})
 check(items.length===1 && items[0].kind==='Presentasjon')
 check($('slides').textContent.includes('6,5') && $('slides').innerHTML.includes('#page=3'))
 check(slides({...data.financials,decks:{docs:{[url]:{...d,found:null}}}}).length===0)
 slides(data.financials)
}
{
 const fin=data.financials,f=fin.reports
 check($('todayBrief').querySelectorAll('.fact').length>=2)
 check($('targets').textContent.includes('Ledelsens mål'))
 check($('scenarios').textContent.includes('Treffsikkerhet'))
 if(f['2026Q3']?.cashDetails && f['2026Q2']?.capital){
  const keys=['2025Q4','2026Q1','2026Q2','2026Q3']
  const d=distribution(f,keys)
  check(d.amount===0 && Math.abs(d.after+10.1)<.01 && Math.abs(d.policy-9.8)<.01)
  check(!Number.isFinite(distribution({...f,'2026Q3':{...f['2026Q3'],cashDetails:null}},keys).amount))
  check(Math.abs(capitalDays(f,'2026Q3').dso-78.96)<.01)
  check(!distribution(f,keys.slice(1)))
  if($('costInput')){
   $('costInput').value='90,2'
   $('buyInput').value='98'
   $('buyInput').oninput()
   check($('cycle').textContent.includes('Kontantsyklus')&&!$('cycle').textContent.includes('NaN'))
  }
 }
 if(fin.projections?.['2026Q4']){
  scenarioPanel({...fin,reports:{...f,'2026Q4':{values:{revenue:[180],ebit:[9]}}}},'2026Q4')
  check($('scenarios').textContent.includes('180,0') && $('scenarios').textContent.includes('+8,4'))
  scenarioPanel(fin,Object.keys(f).sort().at(-1))
 }
}
{
 const fin=data.financials, plan=fin.projections?.['2026Q4']
 if(plan?.flow){
  const rate=10.6435
  const scenarios=plan.flow.cases.map((c,i)=>cashEstimate(plan,i,c.release,50,rate))
  const [low,base,high]=scenarios
  check(low.closing===153.8 && low.covered===0)
  check(Math.abs(base.closing-142.8)<.01 && Math.abs(base.operating-24.9)<.01 && Math.abs(base.full+1.5)<.01)
  check(base.policy.toFixed(3)==='0.108' && base.covered===0 && high.covered.toFixed(3)==='0.124')
  check(cashEstimate(plan,1,30,0,rate).covered===0 && !cashEstimate(plan,1,30,50,NaN))
  const preview={...data,sources:{...data.sources,Valuta:{status:'ok',rates:{'EUR/NOK':rate},updated:data.attempt}},financials:{...fin,reports:Object.fromEntries(Object.entries(fin.reports).filter(([k])=>k<'2026Q4'))}}
  flowCard(preview)
  check($('cashPath').textContent.includes('142,8') && $('flowSwitch').children.length===3)
  $('flowSwitch').children[2].click()
  check($('flowNumbers').textContent.includes('0,124'))
  $('cashOptions').open=true
  const bank=cashRoom(base,101.8,{limit:3.75,reserve:0,countLine:true})
  check(bank.floor===32.5 && bank.limit===2.625 && Math.abs(bank.room-65.5)<.01)
  check(bank.dividend.toFixed(3)==='0.108' && Math.abs(bank.afterLiquidity-131.073)<.01)
  check(!cashRoom(base,NaN,loanState))
  check($('loanSummary').textContent.includes('0,914'))
  $('flowSwitch').children[1].click()
  check($('loanSummary').textContent.includes('0,108'))
  $('loanOptions').open=true
  $('countLine').click()
  check($('loanSummary').textContent.includes('0,376'))
  $('cashReserve').value='60'
  $('cashReserve').dispatchEvent(new Event('input'))
  check($('loanSummary').textContent.includes('0,063'))
  $('cashReserve').value='0'
  $('cashReserve').dispatchEvent(new Event('input'))
  $('countLine').click()
  $('bankStep').value='3'
  $('bankStep').dispatchEvent(new Event('change'))
  check($('loanMath').textContent.includes('2,100'))
  $('bankStep').value='3.75'
  $('bankStep').dispatchEvent(new Event('change'))
  $('flowSwitch').children[2].click()
  $('payRange').value='0'
  $('payRange').dispatchEvent(new Event('input'))
  check($('flowNumbers').textContent.includes('0,000'))
  $('releaseRange').value='-5'
  $('releaseRange').dispatchEvent(new Event('input'))
  check($('flowNumbers').textContent.includes('158,8'))
  $('resetFlow').click()
  check($('flowNumbers').textContent.includes('142,8') && $('payRange').value==='50')
  check($('cashPath').scrollWidth<=$('cashPath').clientWidth+1)
  flowCard({...preview,sources:{}})
  check(!$('releaseRange') && !$('cashPath').textContent.includes('NaN'))
  flowCard(data)
 }
}
document.title=tests.map(Number).join('')
"""
fixture = json.dumps(data).replace('<', r'\u003c')
page = source.replace('\nstart()', '\nconst data=' + fixture + ';render(data)\n' + checks)
chrome = shutil.which('google-chrome') or shutil.which('chromium')
assert chrome, 'Chrome required'
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'test.html'
    path.write_text(page)
    for width in [375, 390, 430, 1280]:
        dom = subprocess.check_output([chrome, '--headless', '--disable-gpu',
            '--disable-background-networking', '--user-data-dir='+folder+'/profile',
            f'--window-size={width},900', '--dump-dom', path.as_uri()], timeout=45, text=True)
        assert __import__('re').search(r'<title>1{8,}</title>',dom), dom[:500]
        print(width, 'OK')
