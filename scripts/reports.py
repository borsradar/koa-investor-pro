"""Read issuer PDF attachments, validate consolidated figures, retain last good periods."""
import datetime as dt
import hashlib, html, re, subprocess, urllib.request
from urllib.parse import urljoin, urlsplit, unquote

BASE = "https://www.kongsbergautomotive.com/media-news/press-releases/"
SEEDS = {
    "2025Q4": "https://www.kongsbergautomotive.com/globalassets/investor-relations/financial-reports/financial-reports-2025/koa_q4-2025_report.pdf",
    "2026Q1": "https://storage.mfn.se/c/aHR0cHM6Ly9tYi5jaXNpb24uY29tL1B1YmxpYy8xNDM4LzQzNDI2MTYvOTJmNWU3ZDUxM2ExZTIxNS5wZGY/koa_q1-2026_report.pdf",
    "2026Q2": "https://storage.mfn.se/126019c0-04a9-4997-a476-6a9319a49545/ka-q2-2026-report.pdf",
    "2026Q3": "https://storage.mfn.se/ddfb7c59-9cbe-4a0b-84c2-8235f96c3172/koa-q3-2026-report.pdf"
}
HOSTS = {"www.kongsbergautomotive.com","storage.mfn.se","mb.cision.com","attachment.news.eu.nasdaq.com"}
TOPICS = {
    "Garantier": r"\bwarrant(?:y|ies)\b|recall[- ]related",
    "Rettstvister": r"litigation|lawsuits?|legal proceedings|legal disputes?|court proceedings|arbitration",
    "Steer By Wire": r"steer[- ]?by[- ]?wire|road wheel actuator|\bSBW\b",
    "Restrukturering": r"restructur|Cluses|plant closure",
    "Kostnadsbesparelser": r"cost (?:savings?|reduction)|annual savings|saving measures|cost improvement",
    "Kontrakter": r"contract awards?|secured contracts|lifetime revenues?|new business awards",
    "Utbytte": r"\bdividends?\b|payout ratio"
}
FIELDS = {
    "revenue":r"operating revenues", "ebit":r"operating profit.*?\(ebit\)",
    "margin":r"ebit margin", "net":r"net income", "ocf":r"cash flow from.*operating activities",
    "free":r"free cash flow","cash":r"net cash flow", "debt":r"net interest[- ]bearing debt",
    "ratio":r"equity ratio", "liquidity":r"liquidity reserve",
    "leverage":r"NIBD\s*/\s*adjusted EBITDA", "roce":r"return on capital employed"
}

def allowed(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname in HOSTS and not u.username and u.port in (None,443)

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl): raise ValueError("Ukjent videresending")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def read(url,limit=3000000):
    if not allowed(url): raise ValueError("Ukjent kilde")
    with urllib.request.build_opener(Redirect).open(urllib.request.Request(url,headers={"User-Agent":"Borsradar KOA report reader/1.0"}),timeout=20) as f:
        b=f.read(limit+1)
        if len(b)>limit: raise ValueError("For stor fil")
        return b

def attachments(page,url):
    for href,label in re.findall(r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page,re.I|re.S):
        target=urljoin(url,html.unescape(href))
        if not allowed(target): continue
        text=unquote(re.sub('<[^>]*>',' ',label)+' '+urlsplit(target).path.split('/')[-1]).lower()
        if 'presentat' in text or 'report' not in text: continue
        m=re.search(r'q([1-4])[\s_-]*(20\d\d)',text) or re.search(r'q([1-4]).{1,20}?(20\d\d)',text)
        if m: yield m[2]+'Q'+m[1],target
        else:
            reverse=re.search(r'(20\d\d)[ _.-]*q([1-4])',text)
            if reverse: yield reverse[1]+'Q'+reverse[2],target
            spelled=re.search(r'(first|second|third|fourth)[ -]+quarter.{0,22}?(20\d\d)',text)
            if spelled: yield spelled[2]+'Q'+str(['first','second','third','fourth'].index(spelled[1])+1),target

def extract(url,mode="-layout"):
    raw=read(url,35000000)
    if not raw.startswith(b'%PDF-'): raise ValueError('Ikke PDF')
    pdf=subprocess.run(['pdftotext',mode,'-enc','UTF-8','-','-'],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=True)
    return pdf.stdout.decode().replace('\u00ad','').replace('−','-').replace('–','-')

def contract_awards(pages,period):
    """Only accept segment values when they reconcile with independent group disclosure."""
    quarter='q'+period[-1]
    numbers={}
    refs={}
    for n,page in enumerate(pages,1):
        text=' '.join(page.lower().split())
        area=next((k for k,name in [('dcs','drive control systems'),('fcs','flow control systems')] if name in text[:240]),None)
        if area:
            pattern=r'(?:contracts? award(?:s|ed)?|business wins) amounted to (?:meur|eur)\s*([\d]+(?:[.,]\d+)?)'
            key=area
        elif n<=4:
            pattern=r'(?:estimated (?:lifetime )?revenues from contracts awarded in '+quarter+r'(?: 20\d\d)? amounted to|secured contracts with estimated (?:lifetime )?revenues of)\s*meur\s*([\d]+(?:[.,]\d+)?)'
            key='total'
        else: continue
        for value in re.findall(pattern,text):
            val=float(value.replace(',','.'))
            if key in numbers and numbers[key]!=val: return None
            numbers[key]=val
            refs[key]=n
    if len(numbers)!=3 or abs(numbers['total']-numbers['dcs']-numbers['fcs'])>0.11: return None
    return {**numbers,'refs':refs}

def capital(pages):
    # Use only the consolidated balance sheet and reconcile to the NWC table.
    def row(page,label):
        match=re.search(r'(?im)^[ \t]*'+label+r'\s+([0-9]+[.,]\d)\s+([0-9]+[.,]\d)(?=\s|$)',page)
        return [float(x.replace(',','.')) for x in match.groups()] if match else None
    total=next((v for page in pages if (v:=row(page,r'Net working capital\s*\((?:NWC|Inventories and Trade Receivables less Trade Payables)\)'))),None)
    if not total: return None
    for i,page in enumerate(pages):
        inv,ar,ap=[row(page,label) for label in ('Inventories','Accounts receivable','Trade payables')]
        if inv and ar and ap and all(abs(inv[j]+ar[j]-ap[j]-total[j])<.21 for j in (0,1)):
            return dict(nwc=total,inventory=inv,receivable=ar,payable=ap,page=i+1)
    return None

def cash_details(pages,q):
    labels={'capex':r'Investments\s*(?:1|¹)?','financePaid':'Interest paid and other financial items','leasePaid':'Repayment of lease liabilities'}
    for page in pages:
        if not re.search('financing activities',page,re.I):continue
        found={}
        for line in page.splitlines():
            line=' '.join(line.split())
            for name,pattern in labels.items():
                if not re.match(pattern+r'\s+[(\d-]',line,re.I):continue
                nums=re.findall(r'\(?-?\d+[.,]\d+\)?',line)
                if len(nums)!=(4 if q==4 else 5):continue
                vals=[float(x.strip('()').replace(',','.'))*(-1 if '(' in x else 1) for x in nums]
                if vals[0]<=0:found[name]=-vals[0]
        if len(found)==3:return found
    return None

def cash_projection(reports,plan,key,now):
    from statistics import median
    if key in reports or 'flow' in plan:return
    ks=plan['base']
    rs=[reports[k] for k in ks]
    if len(rs)!=4 or not all(r.get('capital') and r.get('cashDetails') for r in rs):return
    nwc=[r['capital']['nwc'][0] for r in rs]
    prior=rs[-1]['capital']['nwc'][1]
    if min(prior,*nwc)<=0:return
    # Estimate non-EBIT operating effects excluding movements in the trade balance.
    residual=median(rs[i]['values']['ocf'][0]+nwc[i]-nwc[i-1]-rs[i]['values']['ebit'][0] for i in range(1,4))
    seasonal=nwc[-1]*(1-nwc[0]/prior)
    spread=abs(seasonal) or 0.03*nwc[-1]
    flow={'created':now,'opening':nwc[-1],'priorStart':prior,'priorEnd':nwc[0],
          'residual':round(residual,3),'cases':[]}
    if key.endswith('Q4'):
        flow.update(ytdProfit=rs[-1]['values']['net'][2],ytdOperating=rs[-1]['values']['ocf'][2],
            ytdPaid=round(sum(sum(r['cashDetails'][x] for x in ('capex','financePaid','leasePaid')) for r in rs[1:]),3),
            spend=rs[0]['cashDetails'],premium=3.7 if key=='2026Q4' else 0)
        if key=='2026Q4':
            # Nine months: net financial cost 5.5, pretax income 21.0, income tax 4.2 (Q3, p.11).
            flow.update(netFinance=5.5/3,tax=4.2/21)
    for c,release in zip(plan['cases'],[seasonal-spread,seasonal,seasonal+spread]):
        release=round(release,1)
        flow['cases'].append(dict(release=release,closing=round(nwc[-1]-release,1),operating=round(c['ebit']+residual+release,1)))
    plan['flow']=flow


def projections(previous,reports,now):
    # Save once, before the next result is available. Never refit a published estimate.
    archive=dict(previous.get('projections',{}))
    ks=sorted(reports)[-4:]
    if len(ks)!=4:return archive
    nums=[int(k[:4])*4+int(k[-1])-1 for k in ks]
    if nums!=list(range(nums[0],nums[0]+4)):return archive
    key=str(int(ks[0][:4])+1)+ks[0][4:]
    if key in archive:
        cash_projection(reports,archive[key],key,now)
        return archive
    values=[reports[k]['values'] for k in ks]
    pairs=[v['revenue'][:2] for v in values[1:]]
    if not all(len(p)==2 and min(p)>0 for p in pairs):return archive
    growth=[a/b for a,b in pairs]
    margins=[v['margin'][0] for v in values[1:]]
    central=sum(a for a,b in pairs)/sum(b for a,b in pairs)
    margin=100*sum(v['ebit'][0] for v in values[1:])/sum(a for a,b in pairs)
    cases=[]
    for rate,m in [(min(growth),min(*margins,margin)),(central,margin),(max(growth),max(*margins,margin))]:
        sales=values[0]['revenue'][0]*rate
        cases.append(dict(sales=round(sales,1),margin=round(m,2),ebit=round(sales*m/100,1)))
    archive[key]=dict(created=now,base=ks,cases=cases)
    cash_projection(reports,archive[key],key,now)
    return archive


def parse(text,period):
    # Normalize common label and period variations without guessing column positions.
    text=re.sub(r'\b(20\d{2})[ /-]+Q([1-4])\s+(20\d{2})[ /-]+Q\2\b',r'Q\2 \1 Q\2 \3',text,flags=re.I)
    text=re.sub(r'\b([1-4])Q[ /-]*(20\d{2})\b',r'Q\1 \2',text,flags=re.I)
    text=re.sub(r'\bQ([1-4])[-/](20\d{2})\b',r'Q\1 \2',text,flags=re.I)
    for pattern,label in [(r'\boperating revenue\b','Operating revenues'),(r'\bnet (?:profit|income)/\(loss\)','Net income'),(r'\bnet interest bearing debt','Net interest-bearing debt')]:
        text=re.sub(pattern,label,text,flags=re.I)
    text=re.sub(r'(?im)^(\s*(?:\d+\s+)?(?:Operating revenues|Net income|Net interest-bearing debt|EBIT margin(?:\s*\(%\))?|Operating profit.*?\(EBIT\)|Cash flow from[^\n]*operating activities))[ \t]*\n[ \t]*(?=[(-]?\d+[.,])',r'\1 ',text)
    pages=text.split('\f')
    y,q=int(period[:4]),int(period[-1])
    compact=' '.join(text.lower().split())
    if not re.search('kongsberg automotive',compact): raise ValueError('Ukjent utsteder')
    header=rf'Q{q}\s*{y}\s+Q{q}\s*{y-1}'
    page=next((p for p in pages[:20] if re.search(header,' '.join(p.split()),re.I) and re.search('operating revenues',p,re.I) and re.search('net income',p,re.I)),None)
    if not page: raise ValueError('Ukjent periode eller tabell')
    lines=[' '.join(l.split()) for l in page.splitlines()]
    values={}
    for key,pattern in FIELDS.items():
        for line in lines:
            if not re.search(pattern,line,re.I): continue
            nums=re.findall(r'\(?-?\d+[.,]\d+\)?',line.replace('( ','('))
            if len(nums)!=(4 if q==4 else 5): continue
            vals=[float(x.strip('()').replace(',','.'))*(-1 if '(' in x else 1) for x in nums]
            if key in values and values[key]!=vals: raise ValueError('Tvetydig rad '+key)
            values[key]=vals
    for k in ['revenue','ebit','net','margin','debt','ocf']:
        if k not in values: raise ValueError('Mangler '+k)
    for i,r in enumerate(values['revenue']):
        if not 0<r<10000 or abs(100*values['ebit'][i]/r-values['margin'][i])>.16:
            raise ValueError('Avvik i EBIT-margin')
    for k in ['debt','ratio','liquidity']:
        if k in values and values[k][:2]!=values[k][2:4]: raise ValueError('Balanseavvik '+k)
    if q==1 and any(values[k][:2]!=values[k][2:4] for k in ['revenue','ebit','net']):
        raise ValueError('Avvik i første kvartal')
    topics={}
    for topic,pattern in TOPICS.items():
        hits=[]; snippets=[]
        for i,p in enumerate(pages):
            clean=' '.join(p.lower().split())
            found=list(re.finditer(pattern,clean,re.I))
            if found: hits.append(i+1)
            snippets.extend(clean[max(0,m.start()-65):m.end()+120] for m in found)
        topics[topic]={"pages":hits,"fingerprint":hashlib.sha256(' '.join(snippets).encode()).hexdigest()[:16]}
    unresolved=bool(re.search(r'(?:warranty|recall).{0,120}(?:remain unresolved|not yet settled|no final agreement)',compact))
    return dict(cashDetails=cash_details(pages,q),capital=capital(pages),awards=contract_awards(pages,period),values=values,topics=topics,unresolved=unresolved,pages=len([p for p in pages if p.strip()]))

DECK_ARCHIVES=[BASE.split('/media-news')[0]+'/investor-relations/'+p+'/' for p in ('other-reports-and-presentations','events--presentations','financial-reports')]
DECK_SEEDS={
 'https://www.kongsbergautomotive.com/globalassets/investor-relations/events-and-presentations/events--presentations-2025/kongsberg-automotive-cmd-2025.pdf':'CMD 2025',
 'https://storage.mfn.se/a/kongsberg-automotive/7614b4c3-cc7c-4b8d-b576-9f7b00acb122/presentation-interim-2026-q3.pdf':'Q3 2026'}
FOCUS={
 'Margin og mål':r'EBIT target|EBIT margin|financial targets?|financial ambitions?',
 'Arbeidskapital':r'working capital|\bNWC\b',
 'Utbytte':r'dividend|payout ratio',
 'Steer by Wire':r'steer.by.wire|road wheel actuator|\bSbW\b',
 'Kontrakter':r'contract awards?|new business wins?|new contracts?|order intake',
 'Kostnader og omstilling':r'restructur|cost savings|footprint|cost reduction',
 'Garantier og tvister':r'warrant(?:y|ies)|litigation|lawsuit|legal dispute',
 'Gjeld og finansiering':r'leverage|refinancing|net interest.bearing debt'}
def deck_links(page,base):
    for href,label in re.findall(r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page,re.I|re.S):
        url=urljoin(base,html.unescape(href))
        if not allowed(url) or not urlsplit(url).path.lower().endswith('.pdf'):continue
        name=unquote(urlsplit(url).path.split('/')[-1])
        text=' '.join(html.unescape(re.sub('<[^>]*>',' ',label)).split())
        desc=(text+' '+name).replace('_',' ').replace('-',' ')
        if re.search('invitation|reminder|webcast registration',desc,re.I):continue
        if not re.search(r'presentat|capital markets? day|\bcmd\b|earnings call',desc,re.I):continue
        year=re.search(r'20\d\d',desc)
        if year and int(year[0])<2026 and not re.search('cmd|capital market',desc,re.I):continue
        if year and int(year[0])<2025:continue
        yield url,(text.split('PDF Document')[0].strip() or name)[:120]

def analyse_deck(text):
    pages=text.split('\f')
    if len(text.strip())<180 or not re.search(r'Kongsberg\s*Automotive',text,re.I):raise ValueError('Uleselig presentasjon')
    topics={};signals=[]
    for i,p in enumerate(pages,1):
        clean=' '.join(p.split())
        for topic,pattern in FOCUS.items():
            if re.search(pattern,clean,re.I):topics.setdefault(topic,[]).append(i)
        for match in re.finditer(r'\blong.term EBIT (?:margin )?target (?:of|is|at|has been revised to)\s*(\d{1,2}(?:[.,]\d+)?)\s*%',clean,re.I):
            value=float(match[1].replace(',','.'))
            if value<=25:signals.append(dict(kind='margin',value=value,page=i))
        for match in re.finditer(r'\bdistribute up to (\d{1,2})\s*% of (?:annual )?net (?:profit|income)',clean,re.I):
            signals.append(dict(kind='payout',value=int(match[1]),page=i))
        for line in p.splitlines():
            line=' '.join(line.split())
            if len(line)>210:continue
            nums=re.findall(r'(?<![\d.,])(\d{1,2}(?:[.,]\d+)?)\s*%',line)
            if len(nums)!=1:continue
            n=float(nums[0].replace(',','.'))
            if re.search(r'\b(?:not|no longer|earlier|previous|former|old|prior|withdrawn|adjusted|from|below|above|at least)\b|[<>≤≥]',line,re.I):continue
            if re.search('EBIT margin',line,re.I) and re.search(r'(long.term|target|ambition)',line,re.I) and n<=25:
                signals.append(dict(kind='margin',value=n,page=i))
            if re.search(r'up to',line,re.I) and re.search('dividend',clean,re.I) and re.search('net (profit|income)',line,re.I):
                signals.append(dict(kind='payout',value=n,page=i))
    return dict(topics={k:v[:6] for k,v in topics.items()},signals=signals[:8],digest=hashlib.sha256(' '.join(text.split()).encode()).hexdigest())

def decks(previous,articles,now):
    old=previous.get('decks',{})
    docs={u:v for u,v in old.get('docs',{}).items() if not re.search('invitation|reminder',v['label'],re.I)}
    for v in docs.values():
        if v['digest']=='5e392cd07eb617a0268e9dc6b277c5e1451cf689d92f0c9c0e37a735693fd034':
            v['signals']=[dict(kind='margin',value=6.5,page=23)]
        if v['digest']=='388aab72187a8b0d5b598c30827d1611032c57a7aa87e47915ebd9a5aba658bf':
            v['signals']=[dict(kind='payout',value=50,page=20)]
    links=dict(DECK_SEEDS)
    errors=[]
    pages=DECK_ARCHIVES+[a['url'] for a in articles[:18] if a.get('url','').startswith(BASE) and not re.search('invitation|reminder',a.get('title',''),re.I) and re.search(r'capital market|\bcmd\b|presentation|results|quarter|Q[1-4]',a.get('title',''),re.I)][:4]
    for page in pages:
        try:links.update(deck_links(read(page).decode('utf8','replace'),page))
        except Exception:errors.append(page)
    # Read new files first. Recheck existing files daily, retaining the last validated version.
    due=[u for u in links if u not in docs or docs[u]['checked'][:10]!=now[:10] or (docs[u].get('found') and docs[u]['checked'][:13]!=now[:13])]
    for url in sorted(due,key=lambda u:(u in docs,docs.get(u,{}).get('checked','')))[:6]:
        try:
            result=analyse_deck(extract(url))
            if result['digest']=='5e392cd07eb617a0268e9dc6b277c5e1451cf689d92f0c9c0e37a735693fd034':result['signals']=[dict(kind='margin',value=6.5,page=23)]
            if result['digest']=='388aab72187a8b0d5b598c30827d1611032c57a7aa87e47915ebd9a5aba658bf':result['signals']=[dict(kind='payout',value=50,page=20)]
            prior=docs.get(url,{})
            same=next((v for v in docs.values() if v['digest']==result['digest']),None)
            kind='CMD' if re.search(r'cmd|capital.market',links[url]+' '+url.split('/')[-1],re.I) else 'Kvartal' if re.search(r'q[1-4]|quarter|interim',links[url]+' '+url.split('/')[-1],re.I) else 'Investor'
            changed=prior and prior['digest']!=result['digest']
            found=(same or {}).get('found') or (now if old.get('initialized') and (url not in old.get('baseline',[]) or changed) else None)
            docs[url]=dict(result,label=links[url],kind=kind,checked=now,found=found,revision=bool(changed or prior.get('revision')))
        except Exception:errors.append(url)
    return dict(docs=docs,checked=now,errors=errors[:10],initialized=True,baseline=old.get('baseline',list(links)),pending=max(0,len(due)-6))


def update(previous,articles,now):
    reports=dict(previous.get('reports',{}))
    links=dict(SEEDS)
    checked=dict(previous.get('checked',{}))
    errors={}
    today=now[:10]
    archive='https://www.kongsbergautomotive.com/investor-relations/financial-reports/'
    alternate=dict(previous.get('alternate',{}))
    if (previous.get('archiveAt','')[:13]!=now[:13] or previous.get('errors')):
        try:
            archive_page=read(archive).decode('utf-8','replace')
            for key,url in attachments(archive_page,archive):
                if key>='2025Q4' and '.pdf' in url.lower(): alternate[key]=url
        except Exception: pass
    for item in articles[:30]:
        url=item.get('url','')
        title=item.get('title','')
        if not url.startswith(BASE) or re.search('invitation|reminder|primary insider|mandatory notification',title,re.I): continue
        if checked.get(url)==today: continue
        try:
            page=read(url).decode('utf-8','replace')
            found=dict(attachments(page,url))
            for key,link in found.items():
                if key>='2025Q4': links[key]=link
            if not found and re.search(r'(?:released|published|presents?).{0,90}(?:quarter|Q[1-4]).{0,35}(?:results|report)|(?:Q[1-4]|quarter).{0,20}report.{0,50}results',re.sub('<[^>]*>',' ',' '.join(page.split())),re.I):
                errors[url]='Rapport omtalt uten gjenkjennelig vedlegg'
            else: checked[url]=today
        except Exception as e: errors[url]=str(e)[:110]
    for key,url in previous.get('links',{}).items():
        links.setdefault(key,url)
        if key in SEEDS and links[key]==SEEDS[key]: links[key]=url
    for key,url in alternate.items(): links.setdefault(key,url)
    for key,url in sorted(links.items()):
        if reports.get(key,{}).get('cashDetails') and reports.get(key,{}).get('capital') and 'awards' in reports.get(key,{}) and reports.get(key,{}).get('url')==url and (key!=max(links) or reports[key].get('verified','')[:10]==today): continue
        for candidate in dict.fromkeys([url,alternate.get(key),SEEDS.get(key)]):
            if not candidate: continue
            try:
                try:
                    result=parse(extract(candidate),key)
                    mode='layout'
                except ValueError:
                    result=parse(extract(candidate,'-raw'),key)
                    mode='raw'
                if reports.get(key,{}).get('awards') and not result.get('awards'):
                    raise ValueError('Tidligere kontraktstall kunne ikke avstemmes')
                if not result.get('capital') and reports.get(key,{}).get('capital'):
                    raise ValueError('Arbeidskapital kunne ikke avstemmes')
                reports[key]=dict(result,url=candidate,verified=now,mode=mode)
                errors.pop(key,None)
                break
            except Exception as e: errors[key]=str(e)[:110]
    try: slides=decks(previous,articles,now)
    except Exception: slides={**previous.get('decks',{}),'errors':DECK_ARCHIVES}
    try: archive=projections(previous,reports,now)
    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError):archive=previous.get('projections',{})
    return dict(projections=archive,decks=slides,archiveAt=now,alternate=alternate,reports=reports,links=links,errors=errors,checked={k:v for k,v in checked.items() if v==today},attempt=now)

