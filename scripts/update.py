import json, urllib.request, xml.etree.ElementTree as ET, datetime, pathlib, re, hashlib
P=pathlib.Path("data.json")
old=json.loads(P.read_text()) if P.exists() else {}
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
sources={"Bransjenyheter":"https://news.google.com/rss/search?q=automotive+supplier+steer+by+wire&hl=en&gl=GB&ceid=GB:en","Garantier og rettstvister":"https://news.google.com/rss/search?q=%22Kongsberg+Automotive%22+(warranty+OR+lawsuit+OR+litigation)&hl=en&gl=GB&ceid=GB:en","Børsmeldinger":"https://live.euronext.com/en/listview/company-press-release/59247","Investor Relations":"https://www.kongsbergautomotive.com/investor-relations/","Nyheter":"https://news.google.com/rss/search?q=%22Kongsberg+Automotive%22&hl=en&gl=GB&ceid=GB:en","Shortregister":"https://ssr.finanstilsynet.no/Home/Details/NO0003033102","Steer By Wire":"https://www.kongsbergautomotive.com/products-services/commercial-vehicles/steer-by-wire/road-wheel-actuator-5000/","Valuta":"https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"}
import html, urllib.parse
sources["Selskap"]="https://www.kongsbergautomotive.com/media-news/press-releases/"

from urllib.parse import urlencode
market_queries = {
    "Lastebilmarked": '("Class 8" OR "Daimler Truck" OR "Volvo Trucks" OR TRATON) (orders OR production OR deliveries OR demand) when:45d',
    "Styring": '(Nexteer OR Schaeffler OR ZF OR Bosch) ("Class 8" OR "Class 7" OR "steer by wire" OR "redundant steering" OR "heavy equipment" OR "autonomous truck") when:32d',
    "Leverandører": '(Nexteer OR Schaeffler OR "Knorr-Bremse" OR "ZF Friedrichshafen" OR "Bosch Mobility") (steering OR "by-wire" OR "commercial vehicles" OR results) when:90d',
}
for name, query in market_queries.items():
    sources[name]="https://news.google.com/rss/search?"+urlencode(dict(q=query,hl="en-US",gl="US",ceid="US:en"))

def parse_short(page):
    plain=html.unescape(re.sub(r"<[^>]+>", " ", page))
    m=re.search(r"Acc\.\s*Short\s*%\s*([0-9]+[.,][0-9]+)\s*%",plain,re.I)
    if not m or 'NO0003033102' not in page:
        raise ValueError("Mangler shortsum eller ISIN")
    rows=[]
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>",page,re.I|re.S):
        cells=[" ".join(html.unescape(re.sub("<[^>]+>"," ",v)).split()) for v in re.findall(r"<td\b[^>]*>(.*?)</td>",tr,re.I|re.S)]
        if len(cells)==4 and '%' in cells[2] and re.fullmatch(r"\d\d\.\d\d\.\d{4}",cells[3]):
            rows.append(cells)
    if not rows: raise ValueError("Mangler historikk")
    return float(m[1].replace(',','.')),rows[:60]

SHORT_API='https://ssr.finanstilsynet.no/api/v2/instruments'

def api_short(payload):
    instrument,=[x for x in payload if x.get('isin')=='NO0003033102']
    if 'kongsberg automotive' not in instrument['issuerName'].lower(): raise ValueError('Utsteder')
    latest=max(instrument['events'],key=lambda x:x['date'])
    day=datetime.date.fromisoformat(latest['date'][:10])
    if day>clock.date(): raise ValueError('Dato')
    total=float(latest['shortPercent'])
    active=latest['activePositions']
    if not 0<=total<=100 or bool(total)!=bool(active): raise ValueError('Sum')
    rows=[]
    for x in active:
        pct=float(x['shortPercent'])
        at=datetime.date.fromisoformat(x['date'][:10])
        if not 0.5<=pct<=100 or at>day or int(x['shares'])<=0 or not x['positionHolder']: raise ValueError('Posisjon')
        rows.append([x['positionHolder'],format(int(x['shares']),',').replace(',',' '),('%.2f%%'%pct).replace('.',','),at.strftime('%d.%m.%Y')])
    if abs(sum(float(a['shortPercent']) for a in active)-total)>.011*max(1,len(rows)): raise ValueError('Avvik')
    return total,rows,day.isoformat()

def short_reserve(previous):
    req=urllib.request.Request(SHORT_API,headers={'User-Agent':'Borsradar KOA/1.0','Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=25) as response:
        total,rows,date=api_short(json.loads(response.read(32000000)))
    if previous.get('positionDate','')>date: raise ValueError('Eldre register')
    return dict(status='ok',updated=now,url=SHORT_API,provider='Finanstilsynet API',fallback=True,
                total=total,rows=rows,positionDate=date,note='Kun aktive posisjoner. Historikk på registersiden.')

def releases(page):
    items={}
    for href,body in re.findall(r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page,re.I|re.S):
        link=urllib.parse.urljoin(sources["Selskap"],html.unescape(href))
        if not re.match(r"https://www\.kongsbergautomotive\.com/media-news/press-releases/20\d\d/[^/?#]+",link): continue
        label=' '.join(html.unescape(re.sub('<[^>]+>',' ',body)).split())
        if len(label)>12: items[link]=label[:240]
    if not items: raise ValueError("Mangler meldingslenker")
    return [{"title":v,"url":k} for k,v in list(items.items())[:30]]

from email.utils import parsedate_to_datetime
from urllib.error import HTTPError
clock=datetime.datetime.fromisoformat(now)
feed_names=['Nyheter','Garantier og rettstvister','Styring','Lastebilmarked','Leverandører','Bransjenyheter']
import http.client, ipaddress, socket, ssl, time, urllib.robotparser
from html.parser import HTMLParser
from email.utils import format_datetime

INDUSTRY=r'\b(?:paccar|daimler truck|volvo trucks|volvo group|traton|scania|iveco|class [78]|acea|EU car|European (?:car|vehicle|truck)|heavy.truck|commercial vehicle|knorr.bremse|schaeffler|nexteer|bosch mobility|zf friedrichshafen)\b'
IMPACT=r'orders?|output|production|registration|demand|deliveries|outlook|guidance|forecast|tariff|plant closure|shut.?down|layoffs?|sales|earnings|profit warning|steering|actuator|results|restructur'
def sector(title):
    return bool(re.search(INDUSTRY,title,re.I) and re.search(IMPACT,title,re.I) and not re.search(r'stock price|price target|analyst rating|market size|stock forecast|shares of|stock market',title,re.I))

def publisher(url):
    p=urllib.parse.urlsplit(url)
    if p.scheme=='https' and re.fullmatch(r'(?:[a-z0-9-]{1,63}\.)+[a-z]{2,24}',p.netloc.lower()) and len(p.netloc)<254:
        return p.hostname

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='link' and 'alternate' in (a.get('rel') or '').lower().split() and (a.get('type') or '').lower() in ('application/rss+xml','application/atom+xml'):
            self.urls.append(a.get('href') or '')

def reader(host,deadline):
    # Pin the connection to a validated public address, preserving TLS hostname checks.
    ip=ipaddress.ip_address(socket.gethostbyname(host))
    if not ip.is_global or ip.is_multicast: raise ValueError('address')
    agent='Borsradar'
    def fetch(url):
        p=urllib.parse.urlsplit(url)
        if publisher(url)!=host or len(url)>1024 or time.monotonic()>=deadline: raise ValueError('scope')
        c=http.client.HTTPSConnection(host,timeout=4,context=ssl.create_default_context())
        c._create_connection=lambda *a,**kw: socket.create_connection((str(ip),443),4)
        try:
            c.request('GET',urllib.parse.urlunsplit(('', '',p.path or '/',p.query,'')),headers={'User-Agent':agent+'/1.0'})
            res=c.getresponse()
            if res.status==404 and p.path=='/robots.txt': return b''
            if res.status!=200: raise ValueError(res.status)
            buf=bytearray()
            while len(buf)<1500000 and time.monotonic()<deadline:
                chunk=res.read1(32768)
                if not chunk: return bytes(buf)
                buf.extend(chunk)
            raise ValueError('limit')
        finally: c.close()
    robots=urllib.robotparser.RobotFileParser()
    robots.parse(fetch('https://'+host+'/robots.txt').decode(errors='replace').splitlines())
    rate=robots.request_rate(agent)
    gap=max(robots.crawl_delay(agent) or 0,rate.seconds if rate else 0)
    last=time.monotonic()
    def read(url):
        nonlocal last
        if not robots.can_fetch(agent,url): raise ValueError('robots denied')
        wait=max(0,last+gap-time.monotonic())
        if time.monotonic()+wait+1>=deadline: raise ValueError('crawl delay')
        if wait: time.sleep(wait)
        body=fetch(url)
        last=time.monotonic()
        return body
    read.maps=[m for m in (robots.site_maps() or []) if 'news' in urllib.parse.urlsplit(m).path.lower() and publisher(m)==host and m.endswith('.xml')]
    return read

def direct_items(raw,host):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper(): raise ValueError('xml')
    root=ET.fromstring(raw)
    for node in root.iter(): node.tag=node.tag.split('}')[-1]
    if root.tag not in ('feed','rss','urlset'): raise ValueError('feed')
    if root.tag=='urlset' and not any(n.findtext('news/title') and n.findtext('news/publication_date') for n in root.findall('url')):
        raise ValueError('no news metadata')
    rows={}
    for item in (root.findall('channel/item')+root.findall('entry')+root.findall('url'))[:150]:
        title=' '.join((item.findtext('title') or item.findtext('news/title') or '').split())
        if not sector(title) and not re.search(r'\bkongsberg\s*automotive\b|\bsteer.by.wire\b|road wheel actuator|\bnexteer\b.*(?:truck|steering|actuator)',title,re.I): continue
        href=item.findtext('loc') or item.findtext('link') or next((x.get('href') for x in item.findall('link') if x.get('rel','alternate')=='alternate'),'')
        try:
            if not href or publisher(href)!=host or len(href)>1024 or re.search(r'[\s\\]',href): continue
            date=item.findtext('news/publication_date') or item.findtext('pubDate') or item.findtext('published') or item.findtext('updated') or ''
            at=datetime.datetime.fromisoformat(date) if date[:1].isdigit() else parsedate_to_datetime(date)
            if at.tzinfo and clock-datetime.timedelta(days=32)<=at<=clock:
                rows[href]=dict(title=title[:220],url=href,date=format_datetime(at))
        except (ValueError,TypeError,OverflowError): continue
    return list(rows.values())[:15]

def dated_links(page,url):
    rows={}
    for href,body in re.findall(r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page,re.I|re.S):
        link=urllib.parse.urljoin(url,html.unescape(href))
        if publisher(link)!=publisher(url) or len(link)>1024 or re.search(r'[\\\s]',link): continue
        plain=' '.join(html.unescape(re.sub(r'<[^>]*>',' ',body)).split())
        match=re.match(r'([A-Za-z]+ \d{1,2}, 20\d\d) (.+)',plain)
        if not match: continue
        try: day=datetime.datetime.strptime(match[1],'%B %d, %Y').replace(tzinfo=datetime.timezone.utc)
        except ValueError: continue
        title=re.split(r' (?:[A-Z ]{3,}, |Read More\b)',match[2])[0][:190]
        if not sector(title) and not re.search(r'kongsberg\s*automotive|nexteer|steer.by.wire|road wheel actuator',title,re.I): continue
        if clock-datetime.timedelta(days=32)<=day<=clock:
            rows[link]=dict(title=title,url=link,date=format_datetime(day),dayOnly=True)
    return list(rows.values())[:15]

def discover(previous,current):
    registry=previous.get('discovery',{})
    sites={h:v for h,v in registry.items() if publisher('https://'+h)==h and v['seen']>(clock-datetime.timedelta(days=45)).isoformat()}
    for entry in sites.values():
        if entry.get('feed','').endswith('/sitemap.xml') and not entry.get('rows'):
            entry.pop('feed')
            entry['due']=''
    for name in feed_names+['Oppfølging','Utvidet søk']:
        for a in current['sources'].get(name,{}).get('articles',[]):
            h=a.get('publisher')
            if not h or not sector(a['title']) and not re.search(r'kongsberg\s*automotive|nexteer|steer.by.wire|road wheel actuator',a['title'],re.I): continue
            if re.search(r'seasonal returns|price target|stock forecast|KOAO.ST',a['title'],re.I): continue
            candidate=sites.setdefault(h,dict(due='',rows=[]))
            candidate['seen']=now
            if publisher(a['url'])==h and len(a['url'])<=1024:
                candidate['sample']=a['url']
            if re.search(r'steer.by.wire|actuator|nexteer|truck|warranty|contract|litigation',a['title'],re.I):
                candidate['specialist']=True
    if 'Styring' in current['sources'] and 'Selskap' in current['sources']:
        sites.setdefault('www.nexteer.com',dict(due='',rows=[],specialist=True))['seen']=now
    priority=lambda h:(not bool(sites[h]['rows']),not bool(sites[h].get('feed')),not bool(sites[h]['due']),sites[h]['due'])
    # Keep working feeds and rotate failed candidates behind new publishers.
    sites={h:sites[h] for h in sorted(sites,key=lambda h:(not bool(sites[h].get('feed')),bool(sites[h].get('fails')),priority(h)))[:80]}
    deadline=time.monotonic()+26
    due=[h for h in sites if sites[h]['due']<=now]
    active=[h for h in due if sites[h].get('feed')]
    fresh=sorted([h for h in due if h not in active],key=lambda h:(bool(sites[h].get('fails')),not sites[h].get('specialist'),not re.search('auto|truck|machine|steer',h)))
    for h in (active[:2]+fresh[:2]+active[2:]+fresh[2:])[:4]:
        if time.monotonic()>=deadline: break
        entry=sites[h]
        try:
            read=reader(h,deadline)
            url=entry.get('feed')
            if entry.get('htmlPage'): url=None
            if not url:
                home='https://'+h+'/'
                parser=Links()
                if entry.get('sample') and entry.get('fails',0)%2: home=entry['sample']
                if h=='www.nexteer.com': home='https://www.nexteer.com/news-releases/'
                page=read(home).decode(errors='replace')
                parser.feed(page)
                options=[urllib.parse.urljoin(home,u) for u in parser.urls if u]
                options=[u for u in options if publisher(u)==h and 'comment' not in u.lower()]
                options+=getattr(read,'maps',[])
                rows=dated_links(page,home)
                if rows:
                    url=home
                    entry['htmlPage']=True
                elif options:
                    entry.pop('htmlPage',None)
                    url=options[entry.get('fails',0)%len(options)]
                else: raise ValueError('no feed')
            if not entry.get('htmlPage'): rows=direct_items(read(url),h)
            entry.pop('reason',None)
            entry.update(feed=url,rows=rows,checked=now,fails=0)
            hours=1 if rows else 8
        except Exception as error:
            entry['reason']=str(error)[:55] if isinstance(error,ValueError) else type(error).__name__
            entry['rows']=[]
            entry['fails']=entry.get('fails',0)+1
            entry.pop('feed',None)
            hours=min(168,6*2**min(entry['fails'],5))
        entry['due']=(clock+datetime.timedelta(hours=hours)).isoformat()
    current['discovery']=sites
    for host,e in sites.items():
        if not e['rows'] or e['checked']<(clock-datetime.timedelta(hours=24)).isoformat(): continue
        current['sources']['Direkte · '+host]=dict(status='ok',provider='Daterte nyheter' if e.get('htmlPage') else 'RSS/Atom eller nyhetskart',url=e['feed'],updated=e['checked'],articles=e['rows'])

def rss_read(url,source):
    req=urllib.request.Request(url,headers={'User-Agent':'Borsradar KOA RSS/1.1'})
    with urllib.request.urlopen(req,timeout=12) as res:
        channel=ET.fromstring(res.read(4000000)).find('channel')
    if channel is None: raise ValueError('Ugyldig RSS')
    rows=[]
    valid_item=False
    for x in channel.findall('item'):
        title=(x.findtext('title') or '').strip()
        href=x.findtext('link') or ''
        try:
            pub=parsedate_to_datetime(x.findtext('pubDate') or '')
            if not pub.tzinfo or pub>clock+datetime.timedelta(minutes=5): continue
            parts=urllib.parse.urlsplit(href)
            if parts.hostname in ('www.bing.com','bing.com'):
                href=urllib.parse.parse_qs(parts.query).get('url',[href])[0]
                parts=urllib.parse.urlsplit(href)
            if not title or parts.scheme!='https' or not parts.hostname: continue
        except (ValueError,TypeError,OverflowError): continue
        valid_item=True
        if source in feed_names[:2] and not re.search(r'kongsberg\s*automotive|\bKOA01\b',title,re.I): continue
        if source==feed_names[1] and not re.search(r'warrant(?:ies|y)|recall|lawsuit|litigation|dispute|court|garanti|rettssak|søksmål|rettstvist|tilbakekalling',title,re.I): continue
        origin=x.find('source')
        domain=publisher(origin.get('url','')) if origin is not None else None
        if not domain and parts.hostname not in ('news.google.com','www.bing.com','bing.com'): domain=publisher(href)
        rows.append(dict(publisher=domain,title=title[:320],url=href,date=x.findtext('pubDate')))
        if len(rows)>=40: break
    if not rows and source not in ('Oppfølging','Utvidet søk') and source!=feed_names[1]:
        raise ValueError('Ingen relevante RSS-treff')
    if not rows and channel.findall('item') and not valid_item: raise ValueError('Uleselige RSS-poster')
    if not rows and not (channel.findtext('title') or '').strip(): raise ValueError('Tom kanal')
    return rows

def pause_until(error,failures):
    minutes=min(360,30*2**min(failures-1,4))
    end=clock+datetime.timedelta(minutes=minutes)
    retry=(getattr(error,'headers',None) or {}).get('Retry-After','')
    if retry:
        try:
            until=clock+datetime.timedelta(seconds=int(retry)) if retry.isdigit() else parsedate_to_datetime(retry)
            end=max(end,until)
        except (ValueError,TypeError,OverflowError): pass
    return end.isoformat()

def news_sources(prior):
    state=dict(prior.get('feedState',{}))
    result={}
    def due(n):
        v=prior.get('sources',{}).get(n,{})
        if v.get('nextCheck'): return v['nextCheck']
        if v.get('status')=='ok' and v.get('updated'):
            return (datetime.datetime.fromisoformat(v['updated'])+datetime.timedelta(minutes=15 if n=='Nyheter' else 60)).isoformat()
        return ''
    for name in sorted(feed_names,key=due):
        olditem=prior.get('sources',{}).get(name,{})
        if due(name)>now and olditem.get('status')=='ok':
            result[name]=olditem
            continue
        term=urllib.parse.parse_qs(urllib.parse.urlsplit(sources[name]).query)['q'][0]
        term=re.sub(r' when:\d+d','',term)
        term={'Styring':'Nexteer steer by wire','Lastebilmarked':'Class 8 truck orders','Leverandører':'automotive suppliers steering Nexteer OR Schaeffler OR Bosch'}.get(name,term)
        backup='https://www.bing.com/news/search?'+urlencode({'q':term,'format':'rss','setlang':'en-US'})
        notes=[]
        for provider,url in [('Google News',sources[name]),('Bing News',backup)]:
            meta=state.get(provider,{})
            if meta.get('retry','')>now:
                notes.append(provider+' i pause')
                continue
            try:
                rows=rss_read(url,name)
                state[provider]={}
                delay=15 if name=='Nyheter' else 60
                result[name]=dict(url=url,status='ok',updated=now,articles=rows,provider=provider,
                    nextCheck=(clock+datetime.timedelta(minutes=delay)).isoformat(),
                    fallback=provider!='Google News',note=' · '.join(notes))
                if rows: break
                notes.append(provider+' uten relevante treff')
            except Exception as exc:
                code=getattr(exc,'code',None)
                reason=str(exc) if type(exc) is ValueError and str(exc) in ('Tom kanal','Ugyldig RSS','Uleselige RSS-poster','Ingen relevante RSS-treff') else 'utilgjengelig'
                notes.append(provider+' '+str(code or reason))
                if code in (403,429,503):
                    failures=meta.get('failures',0)+1
                    state[provider]=dict(retry=pause_until(exc,failures),failures=failures,code=code)
        if name in result and not result[name]['articles']:
            result[name]['note']=' · '.join(notes)
        if name not in result:
            result[name]=dict(url=sources[name],status='error',error=' · '.join(notes),updated=olditem.get('updated'),articles=[])
    return result,state

# Rotate follow-up searches. Only controlled keywords are sent to search providers.
TRACKS={
    'Styring og tungtransport':(r'nexteer|steer.by.wire|road wheel actuator|redundant steering','(Nexteer OR Bosch OR ZF OR Schaeffler) ("steer by wire" OR "steering actuator" OR "Class 8" OR "heavy equipment")'),
    'Garantier og tvister':(r'warrant(?:y|ies)|recall|lawsuit|litigation|court|garanti|søksmål|rettssak','(recall OR litigation OR settlement OR warranty OR lawsuit OR garantisak OR søksmål)'),
    'Kontrakter':(r'contract|award|kontrakt|business win|order intake','(contract OR awarded OR kontrakt OR "business wins" OR "order intake")'),
    'Omstilling':(r'closur|restructur|savings|cluses|besparels|nedbemann','(restructuring OR Cluses OR savings OR closure OR kostnadskutt)'),
    'Steer By Wire':(r'steer.by.wire|road wheel actuator|\bsbw\b','("steer by wire" OR "road wheel actuator" OR SBW)'),
    'Finansiering og utbytte':(r'dividend|refinanc|buyback|utbytte|bond|KOA01','(dividend OR utbytte OR refinancing OR KOA01 OR bond)')
}
def follow(previous,current):
    log=dict(previous.get('searchLog',{}))
    current['searchLog']=log
    prior=previous.get('sources',{}).get('Oppfølging',{})
    if prior.get('nextCheck','')>now:
        current['sources']['Oppfølging']=prior
        return
    recent=[x for x in previous.get('events',[]) if x['date']>=(clock-datetime.timedelta(days=7)).isoformat()]
    def rank(topic):
        pattern=TRACKS[topic][0]
        hits=[x for x in recent if re.search(pattern,x['title'],re.I) and (topic=='Styring og tungtransport' or x['kind'] in ('Selskap','Medier'))]
        last=log.get(topic,{}).get('at','')
        fresh=any(x['date']>last for x in hits)
        overdue=last and last<(clock-datetime.timedelta(hours=8)).isoformat()
        return (0 if overdue else 1 if fresh else 2 if not last else 3 if not hits else 4,last)
    topic=min(TRACKS,key=rank)
    pattern,terms=TRACKS[topic]
    competitor=topic=='Styring og tungtransport'
    if not competitor: terms='"Kongsberg Automotive" '+terms
    urls={'Google News':'https://news.google.com/rss/search?'+urlencode(dict(q=terms+' when:30d',hl='en-US',gl='US',ceid='US:en')),
          'Bing News':'https://www.bing.com/news/search?'+urlencode(dict(q=terms,format='rss',setlang='en-US'))}
    note=topic
    for provider,url in urls.items():
        state=current['feedState']
        if state.get(provider,{}).get('retry','')>now: continue
        try:
            rows=[]
            for a in rss_read(url,'Oppfølging'):
                if not re.search(pattern,a['title'],re.I): continue
                if not re.search(r'\b(nexteer|bosch|zf|schaeffler)\b' if competitor else r'kongsberg\s*automotive|\bKOA01\b',a['title'],re.I): continue
                if parsedate_to_datetime(a['date'])>=clock-datetime.timedelta(days=30): rows.append(a)
            state[provider]={}
            log[topic]=dict(at=now,count=len(rows))
            current['sources']['Oppfølging']=dict(url=url,status='ok',updated=now,articles=rows,provider=provider,note=note,nextCheck=(clock+datetime.timedelta(minutes=60)).isoformat())
            return
        except Exception as exc:
            code=getattr(exc,'code',None)
            if code in (403,429,503):
                n=state.get(provider,{}).get('failures',0)+1
                state[provider]=dict(retry=pause_until(exc,n),failures=n,code=code)
    current['sources']['Oppfølging']=dict(status='error',url=urls['Google News'],articles=[],updated=prior.get('updated'),error=topic+' · søk i pause',nextCheck=(clock+datetime.timedelta(minutes=30)).isoformat())

SCANS=[
    ('Europeisk bilproduksjon','(ACEA OR "European car" OR "commercial vehicle") (registrations OR production OR demand OR tariffs)','en','GB'),
    ('Norske medier','"Kongsberg Automotive" (kontrakt OR utbytte OR resultat OR fabrikk OR nedbemanning OR refinansiering)','no','NO'),
    ('Lastebilprodusenter','(Scania OR PACCAR OR Iveco OR TRATON OR "Volvo Group") (orders OR deliveries OR production OR guidance)','en','US'),
    ('Frankrike','"Kongsberg Automotive" (Cluses OR fermeture OR grève OR emplois OR usine)','fr','FR'),
    ('Polen','"Kongsberg Automotive" (produkcja OR fabryka OR zwolnienia OR zakład)','pl','PL'),
    ('Tyskland','"Kongsberg Automotive" (Werk OR Stellenabbau OR Lenkung OR Auftrag)','de','DE'),
    ('Leverandørkjeden','("Knorr-Bremse" OR "ZF Friedrichshafen" OR Schaeffler OR Nexteer) (forecast OR steering OR restructuring OR layoffs)','en','GB')]
def expand(prior,current):
    scan=dict(prior.get('scan',{}))
    current['scan']=scan
    previous=prior.get('sources',{}).get('Utvidet søk',{})
    if previous.get('nextCheck','')>now:
        current['sources']['Utvidet søk']=previous
        return
    topic,query,lang,region=min(SCANS,key=lambda x:scan.get(x[0],{}).get('at',''))
    choices={'Google News':'https://news.google.com/rss/search?'+urlencode(dict(q=query+' when:30d',hl=lang,gl=region,ceid=region+':'+lang)),
             'Bing News':'https://www.bing.com/news/search?'+urlencode(dict(q=query,format='rss',setlang=lang))}
    state=current['feedState']
    empty=None
    for provider,url in choices.items():
        if state.get(provider,{}).get('retry','')>now: continue
        try:
            rows=[a for a in rss_read(url,'Utvidet søk') if parsedate_to_datetime(a['date'])>=clock-datetime.timedelta(days=30) and (sector(a['title']) or re.search(r'kongsberg\s*automotive',a['title'],re.I))]
            result=dict(status='ok',updated=now,provider=provider,url=url,note=topic,articles=rows,nextCheck=(clock+datetime.timedelta(minutes=30)).isoformat())
            state[provider]={}
            empty=result
            if rows: break
        except Exception as e:
            code=getattr(e,'code',None)
            if code in (429,503,403):
                n=state.get(provider,{}).get('failures',0)+1
                state[provider]=dict(retry=pause_until(e,n),failures=n,code=code)
    if empty is not None:
        scan[topic]=dict(at=now,count=len(empty['articles']))
    current['sources']['Utvidet søk']=empty or dict(url=choices['Google News'],status='error',articles=[],error=topic+' · søket er midlertidig utilgjengelig',nextCheck=(clock+datetime.timedelta(minutes=30)).isoformat())

def cross_check(previous,current):
    active=current['sources']
    patterns={'Lastebilmarked':r'class [78]|daimler truck|volvo trucks|volvo group|traton|scania|paccar|iveco|heavy.truck',
              'Styring':r'steer.by.wire|steering actuator|road wheel actuator|redundant steering|nexteer',
              'Leverandører':r'nexteer|schaeffler|knorr.bremse|\bzf\b|bosch mobility',
              'Bransjenyheter':r'steer.by.wire|automotive supplier|steering actuator'}
    pool=[(a,v['updated']) for k,v in active.items() if k!='Selskap' and v.get('status')=='ok' and v.get('updated') for a in v.get('articles',[])]
    for name,pattern in patterns.items():
        source=active.get(name,{})
        if source.get('status')!='error':continue
        rows={}
        for a,check in pool:
            try:
                if not re.search(pattern,a['title'],re.I) or not a['url'].startswith('https://'): continue
                date=parsedate_to_datetime(a['date'])
                if clock-datetime.timedelta(days=30)<=date<=clock: rows[a['url']]=(a,date,check)
            except (KeyError,TypeError,ValueError,OverflowError):continue
        if rows:
            source.update(status='limited',provider='Andre temasøk og nyhetsstrømmer',updated=max(t[2] for t in rows.values()),
                          articles=[t[0] for t in sorted(rows.values(),key=lambda t:t[1],reverse=True)[:20]])
        else:
            saved=[a for a in previous.get('events',[]) if a.get('kind') in ('Bransje','Konkurrent') and re.search(pattern,a['title'],re.I) and a['date']>=(clock-datetime.timedelta(days=30)).isoformat()]
            if saved:
                source.update(status='limited',provider='Kun tidligere registrerte saker',articles=[dict(title=a['title'],url=a['url'],date=format_datetime(datetime.datetime.fromisoformat(a['date']))) for a in saved[:12]])

def local_backup(data):
    src=data['sources']
    company=src.get('Selskap',{})
    if src['Nyheter']['status']=='error' and company.get('status')=='ok' and company.get('articles'):
        src['Nyheter'].update(status='limited',provider='KOA-meldinger',updated=company['updated'],url=company['url'],fallback=True)
    fin=data.get('financials',{})
    if src[feed_names[1]]['status']=='error' and fin.get('reports'):
        p=max(fin['reports'])
        r=fin['reports'][p]
        src[feed_names[1]].update(status='limited',provider='Rapportnoter '+p,updated=r['verified'],url=r['url'],fallback=True)

out={"attempt":now,"sources":{}}
feeds,out["feedState"]=news_sources(old)
out["sources"].update(feeds)
from zoneinfo import ZoneInfo
OSLO=ZoneInfo("Europe/Oslo")
UTC=datetime.timezone.utc
def exchange_notices(raw):
    """Extract dated KOA rows. Reject other issuers and non-Euronext links."""
    page=raw.decode('utf8','replace')
    alerts=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',page,re.I|re.S):
        cells=re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.I|re.S)
        labels=[' '.join(html.unescape(re.sub(r'<[^>]+>',' ',x)).split()) for x in cells]
        if len(labels)<3 or 'KONGSBERG AUTOMOTIVE' not in [v.upper().removesuffix(' ASA') for v in labels]: continue
        m=re.search(r'(\d\d? [A-Za-z]{3} 20\d\d) (\d\d:\d\d) (CEST|CET)',labels[0])
        if not m: continue
        try: dt=datetime.datetime.strptime(m[1]+' '+m[2],'%d %b %Y %H:%M').replace(tzinfo=OSLO)
        except ValueError: continue
        if dt.tzname()!=m[3]: continue
        idx=next(i for i,v in enumerate(labels) if v.upper().removesuffix(' ASA')=='KONGSBERG AUTOMOTIVE')+1
        if idx>=len(labels) or not labels[idx]: continue
        u=sources['Børsmeldinger']+'#'+dt.strftime('%Y%m%d%H%M')+'-'+hashlib.sha256(labels[idx].encode()).hexdigest()[:10]
        for href in re.findall(r'href=["\x27]([^"\x27]+)',cells[idx],re.I):
            url=urllib.parse.urljoin(sources['Børsmeldinger'],html.unescape(href))
            if url.startswith(('https://live.euronext.com/en/products/','https://live.euronext.com/en/product/','https://newsweb.oslobors.no/message/')):
                u=url
                break
        alerts.append(dict(title=labels[idx][:240],url=u,date=dt.astimezone(UTC).isoformat()))
    return alerts

for name,url in sources.items():
    if name in feed_names: continue
    prev=old.get("sources",{}).get(name,{})
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Borsradar research dashboard/1.0"})
        with urllib.request.urlopen(req,timeout=25) as r: raw=r.read(4000000)
        item={"url":url,"status":"ok","updated":now}
        if name=="Shortregister":
            item["total"],item["rows"]=parse_short(raw.decode("utf8"))
            if not 0<=item["total"]<=100: raise ValueError('Ugyldig shortandel')
            item['positionDate']=max(datetime.datetime.strptime(x[3],'%d.%m.%Y').date().isoformat() for x in item['rows'])
            if item['positionDate']<prev.get('positionDate',''): raise ValueError('Eldre register')
        elif name=="Selskap":
            item["articles"]=releases(raw.decode("utf8"))
        elif name=="Valuta":
            root=ET.fromstring(raw)
            rates={x.attrib["currency"]:float(x.attrib["rate"]) for x in root.iter() if "currency" in x.attrib and "rate" in x.attrib}
            item["rates"]={"EUR/NOK":rates["NOK"],"USD/NOK":rates["NOK"]/rates["USD"],"PLN/NOK":rates["NOK"]/rates["PLN"]}
            item["date"]=next((x.attrib["time"] for x in root.iter() if "time" in x.attrib),None)
        else:
            if name=='Børsmeldinger':
                notices=exchange_notices(raw)
                if notices:
                    item['articles']=notices
                else:
                    item.update(status='limited',provider='Kun sidekontroll',note='Kunne ikke lese daterte meldinger')
            clean=re.sub(rb"<(script|style)\b[^>]*>.*?</\1>",b"",raw,flags=re.S|re.I)
            clean=re.sub(rb"<[^>]+>",b" ",clean)
            clean=b" ".join(clean.split())
            digest=hashlib.sha256(clean).hexdigest()
            item["fingerprint"]=digest
            item["changed"]=bool(prev.get("fingerprint") and prev["fingerprint"]!=digest)
            item["last_change"]=now if item["changed"] else prev.get("last_change")
            item["changes"]=(prev.get("changes",[])+([now] if item["changed"] else []))[-100:]
        out["sources"][name]=item
    except Exception as e:
        out["sources"][name]={**prev,"url":url,"status":"error","error":str(e)[:300]}
        if name=='Shortregister':
            try: out['sources'][name]=short_reserve(prev)
            except Exception as err: out['sources'][name]['error']+=' · API: '+str(err)[:90]
register=out['sources']['Shortregister']
if register.get('status')=='ok' and not register.get('fallback'):
    probe=old.get('sources',{}).get('Shortregister',{}).get('probe',{})
    if probe.get('at','')[:10]!=now[:10]:
        try:
            other=short_reserve(register)
            equal=abs(other['total']-register['total'])<.011 and other['positionDate']==register['positionDate']
            probe={'at':now,'ok':equal,'total':other['total'],'date':other['positionDate']}
        except Exception as err: probe={'at':now,'ok':False,'reason':str(err)[:80]}
    register['probe']=probe
    register['note']=('API kontrollert mot registersiden' if probe['ok'] else 'API-reserve ikke bekreftet')+' · '+probe['at'][:10]
import reports
prev_reports=old.get("financials",{})
try:
    out["financials"]=reports.update(prev_reports,out["sources"].get("Selskap",{}).get("articles",[]),now)
except Exception as error:
    out["financials"]={**prev_reports,"errors":{"reader":str(error)[:120]},"attempt":now}
financial=out["financials"]
latest=max(financial.get("reports",{}),default=None)
out["sources"]["Rapporter"]={"url":reports.BASE,"status":"ok" if latest and not financial["errors"] else "error",
    "updated":financial["reports"][latest]["verified"] if latest else None}
import csv, io, zipfile, decimal
from zoneinfo import ZoneInfo

EXCHANGE='https://marketdata.euronext.com/data-reporting-service/trades-file'
ISIN='NO0003033102'
UTC=datetime.timezone.utc
OSLO=ZoneInfo('Europe/Oslo')

def trades(payload,asof):
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        member=next(m for m in z.infolist() if m.filename.lower().endswith('.csv') and m.file_size<450000000)
        with z.open(member) as f:
            notice=f.readline(16000).decode('utf-8-sig','replace').strip().strip('"')
            header=notice if 'publicationdatetime' in re.sub('[^a-z]','',notice.lower()) else f.readline(8000).decode('utf-8-sig').strip()
            sep=max([',',';','\t'],key=header.count)
            def columns(line,delimiter):
                return [re.sub('[^a-z0-9]','',x.lower()) for x in next(csv.reader([line],delimiter=delimiter))]
            names=columns(header,sep)
            required=['TradingDateTime','PublicationDateTime','MifidInstrumentID','MifidPrice','MifidCurrency','Venue']
            aliases={key.lower():key for key in required}
            aliases.update(isin='MifidInstrumentID',pricecurrency='MifidCurrency',venueofexecution='Venue',transactiondatetime='TradingDateTime')
            for attempt in range(6):
                names=[aliases.get(k,k) for k in names]
                if all(names.count(k)==1 for k in required): break
                header=f.readline(8000).decode('utf8').strip()
                sep=max([',',';','\t'],key=header.count)
                names=columns(header,sep)
            else: raise ValueError('Ukjent skjema')
            latest=None
            for line in f:
                if b'NO0003033102' not in line: continue
                row=dict(zip(names,next(csv.reader([line.decode('utf8')],delimiter=sep))))
                if row.get('MifidInstrumentID')!=ISIN or row.get('MifidCurrency')!='NOK' or row.get('Venue')!='XOSL': continue
                if any(v.upper() in ('CANC','CANCEL','BENC','NPFT','TNCP','XFPH') for v in row.values()): continue
                def stamp(key):
                    d=datetime.datetime.fromisoformat(row[key].strip().replace('Z','+00:00'))
                    return d.astimezone(UTC) if d.tzinfo else d.replace(tzinfo=UTC)
                t,pub=stamp('TradingDateTime'),stamp('PublicationDateTime')
                if max(t,pub)>asof-datetime.timedelta(minutes=15): continue
                price=decimal.Decimal(row['MifidPrice'].replace(',','.'))
                if not price.is_finite() or price<=0: continue
                if latest is None or (t,pub)>=latest[:2]: latest=(t,pub,float(price))
            if not latest: raise ValueError('Ingen gyldig XOSL-handel for KOA i NOK')
            t,pub,price=latest
            if 'Euronext' not in notice or 'investment advice' not in notice or 'disseminated' not in notice:
                page=urllib.request.urlopen(EXCHANGE,timeout=15).read(2000000).decode('utf8')
                txt=' '.join(html.unescape(re.sub('<[^>]+>',' ',page)).split())
                notice=next((m.group() for m in re.finditer(r'©\s*20\d\d Euronext N\.V\. All Rights Reserved\..{0,800}?accurate or timely\.',txt) if 'disseminated' in m.group()),'')
            if not notice or len(notice)>1800: raise ValueError('Kontroller rettighetstekst')
            return dict(price=price,at=t.isoformat(),publication=pub.isoformat(),notice=notice,isin=ISIN,venue='XOSL',currency='NOK')

def exchange_update(previous):
    asof=datetime.datetime.now(UTC)
    quote=previous.get('quote')
    local=asof.astimezone(OSLO)
    base={**previous,'url':EXCHANGE,'quote':quote}
    expected=local.date()
    if (local.hour,local.minute)<(9,15): expected-=datetime.timedelta(days=1)
    while expected.weekday()>4: expected-=datetime.timedelta(days=1)
    current_day=expected==local.date()
    if quote and previous.get('status')=='ok':
        day=datetime.datetime.fromisoformat(quote['at']).astimezone(OSLO).date()
        if day>=expected and (not current_day or local.hour>=18): return base
    errors=[]
    windows=['CURRENT_TRADING_DAY','SINCE_PREVIOUS_TRADING_DAY','PREVIOUS_TRADING_DAY']
    if not current_day: windows=['PREVIOUS_TRADING_DAY','SINCE_PREVIOUS_TRADING_DAY','CURRENT_TRADING_DAY']
    for span in windows:
        if span=='PREVIOUS_TRADING_DAY' and quote and datetime.datetime.fromisoformat(quote['at']).astimezone(OSLO).date()==local.date(): continue
        try:
            req=urllib.request.Request(EXCHANGE+'/download/EQUITIES/'+span+'/OSL',headers={'User-Agent':'Borsradar KOA delayed data/1.0'})
            with urllib.request.urlopen(req,timeout=70) as response:
                fresh=trades(response.read(110000000 if span=='SINCE_PREVIOUS_TRADING_DAY' else 65000000),asof)
            if quote and fresh['at']<quote['at']: raise ValueError('Eldre enn lagret handel')
            quote=fresh
            day=datetime.datetime.fromisoformat(quote['at']).astimezone(OSLO).date()
            if day<expected:
                errors.append(span+': ingen nyere handel')
                continue
            result=dict(url=EXCHANGE,quote=quote,updated=asof.isoformat(),status='ok',window=span)
            if span=='SINCE_PREVIOUS_TRADING_DAY':
                result.update(provider='Euronext · fra forrige handelsdag',fallback=True)
            return result
        except Exception as e:
            errors.append(span+': '+str(e)[:185])
            if getattr(e,'code',None) in (403,429): break
    if quote and any('ingen nyere handel' in e for e in errors):
        return dict(url=EXCHANGE,quote=quote,updated=asof.isoformat(),status='limited',
                    provider='Sist bekreftede handel',note='Ingen nyere handel bekreftet')
    return {**base,'status':'error','error':' / '.join(errors)}

out["sources"]["Euronext MiFID II"]=exchange_update(old.get("sources",{}).get("Euronext MiFID II",{}))
market=out['sources']['Euronext MiFID II']
# Test the alternate file once outside market hours, without changing the published trade.
if not market.get('probe') and clock.astimezone(OSLO).hour<9 and market.get('status')=='ok':
    try:
        req=urllib.request.Request(EXCHANGE+'/download/EQUITIES/SINCE_PREVIOUS_TRADING_DAY/OSL',headers={'User-Agent':'Borsradar KOA delayed data/1.0'})
        with urllib.request.urlopen(req,timeout=70) as response:
            comparison=trades(response.read(110000000),clock)
        market['probe']=dict(at=now,ok=comparison['at']==market['quote']['at'] and comparison['price']==market['quote']['price'])
    except Exception as error: market['probe']=dict(at=now,ok=False,reason=str(error)[:110])
from email.utils import parsedate_to_datetime

def news_archive(previous,current):
    stamp=datetime.datetime.fromisoformat(current['attempt'])
    cutoff=stamp-datetime.timedelta(days=32)
    events={a['url']:a for a in previous.get('events',[]) if a['date']>=cutoff.isoformat()}
    for a in events.values():
        if a['kind']=='Bransje' and re.search(r'\b(nexteer|schaeffler|zf|bosch)\b',a['title'],re.I) and re.search(r'steer.by.wire|steering actuator',a['title'],re.I):
            a['kind']='Konkurrent'
    for key in ['Selskap','Utvidet søk','Oppfølging','Styring','Nyheter','Garantier og rettstvister','Leverandører','Lastebilmarked','Bransjenyheter']+[k for k in current['sources'] if k.startswith('Direkte · ')]:
        for article in current['sources'].get(key,{}).get('articles',[]):
            title=article.get('title') or ''
            url=article.get('url') or ''
            if not url.startswith('https://') or not title or url in events: continue
            try:
                day=key=='Selskap'
                if day:
                    m=re.match(r'([A-Za-z]+ \d{1,2}, 20\d\d)\s*(.*)',title)
                    if not m: continue
                    at=datetime.datetime.strptime(m[1],'%B %d, %Y').replace(tzinfo=OSLO)
                    title=m[2]
                else:
                    at=parsedate_to_datetime(article['date'])
                    if not at.tzinfo: continue
                at=at.astimezone(UTC)
                if not cutoff<=at<=stamp: continue
            except (ValueError,KeyError,TypeError,OverflowError): continue
            if day: kind='Selskap'
            elif re.search(r'kongsberg\s*automotive|\bKOA01\b',title,re.I):
                if re.search(r'seasonal returns|price target|stock forecast|earnings call transcript|KOAO\.ST',title,re.I): continue
                kind='Medier'
            elif re.search(r'\b(nexteer|schaeffler|zf|bosch)\b',title,re.I) and re.search(r'class [78]|heavy equipment|autonomous (?:truck|mobility)|truck program|redundant steering|steer.by.wire|steering actuator',title,re.I): kind='Konkurrent'
            elif sector(title) or re.search(r'(steer.by.wire|road wheel actuator|class 8.*orders?|orders?.*class 8)',title,re.I): kind='Bransje'
            else: continue
            events[url]=dict(title=title[:240],url=url,date=at.isoformat(),day=day or bool(article.get('dayOnly')),kind=kind,found=stamp.isoformat(),publisher=article.get('publisher'))
    for a in current['sources'].get('Børsmeldinger',{}).get('articles',[]):
        if not cutoff<=datetime.datetime.fromisoformat(a['date'])<=stamp: continue
        if a['url'] not in events:
            events[a['url']]=dict(**a,kind='Børs',day=False,found=stamp.isoformat(),publisher='Euronext')
    prev=previous.get('sources',{}).get('Shortregister',{})
    ss=current['sources'].get('Shortregister',{})
    if ss.get('status')=='ok' and prev.get('total') is not None and ss.get('total') is not None and (ss['total']!=prev['total'] or ss.get('positionDate', '')>prev.get('positionDate','') and prev.get('positionDate') or (not ss.get('fallback') and not prev.get('fallback') and ss.get('rows',[])[:1]!=prev.get('rows',[])[:1])):
        url=ss['url']+'#'+stamp.strftime('%Y%m%d%H%M%S')
        title=('Offentlig short: %.2f %% → %.2f %%' % (prev['total'],ss['total'])).replace('.',',')
        if ss['total']==prev['total']: title='Ny posisjonsrad i shortregisteret · uendret offentlig sum'
        events[url]=dict(title=title,url=url,date=stamp.isoformat(),kind='Short',day=False)
    if previous.get('attempt'):
        monitored=current['sources'].get('Steer By Wire',{})
        if monitored.get('status')=='ok' and monitored.get('changed'):
            u=monitored['url']+'#'+stamp.strftime('%Y%m%d%H%M%S')
            events[u]=dict(url=u,title='Steer By Wire · endret tekst på KOAs produktside',kind='Nettside',day=False,date=stamp.isoformat())
        before=previous.get('financials',{}).get('reports',{})
        after=current.get('financials',{}).get('reports',{})
        if before and after and max(after)>=max(before):
            k=max(after)
            r=after[k]
            if k not in before or any(r.get(x)!=before[k].get(x) for x in ('values','awards')):
                u=r['url']+'#'+stamp.strftime('%Y%m%d%H%M%S')
                title=('Ny rapport lest' if k not in before else 'Endrede tall i rapportleseren')+' · '+k[4:]+' '+k[:4]
                events[u]=dict(url=u,title=title,kind='Rapport',day=False,date=stamp.isoformat())
    return sorted(events.values(),key=lambda a:a['date'],reverse=True)[:500]

local_backup(out)
follow(old,out)
expand(old,out)
discover(old,out)
out['events']=news_archive(old,out)
cross_check(old,out)

# Common Oslo / Paris snapshots. Order is part of the persisted data schema.
BASKET=['NO0003033102','FR0013176526','FR0000121147','FR0000124570','FR0000131906','FR001400AJ45','NL0015001KT6','IT0000076536','IT0005278236','NL00150001Q9','NL0011585146','IT0003073266']
def basket_file(loc,span,asof):
    req=urllib.request.Request(EXCHANGE+'/download/EQUITIES/'+span+'/'+loc,headers={'User-Agent':'Borsradar delayed comparison/1.0'})
    with urllib.request.urlopen(req,timeout=65) as response:
        payload=response.read(240000000)
    venues,currency,ids={'OSL':(('XOSL',),'NOK',BASKET[:1]),'PAR':(('XPAR',),'EUR',BASKET[1:6]),'MIL':(('MTAA','XMIL'),'EUR',BASKET[6:])}[loc]
    pattern=re.compile(b'|'.join(x.encode() for x in ids))
    ticks={}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        member=next(m for m in z.infolist() if m.filename.lower().endswith('.csv') and m.file_size<1800000000)
        with z.open(member) as f:
            for _ in range(8):
                header=f.readline(16000).decode('utf-8-sig','replace').strip()
                sep=max([',',';','\t'],key=header.count)
                names=[re.sub('[^a-z0-9]','',x.lower()) for x in next(csv.reader([header],delimiter=sep))]
                if 'mifidinstrumentid' in names and 'publicationdatetime' in names: break
            else: raise ValueError('header')
            for line in f:
                if not pattern.search(line): continue
                row=dict(zip(names,next(csv.reader([line.decode('utf8')],delimiter=sep))))
                isin=row.get('mifidinstrumentid')
                if isin not in ids or row.get('mifidcurrency')!=currency or row.get('venue') not in venues: continue
                if any(v.upper() in ('CANC','CANCEL','BENC','NPFT','TNCP','XFPH') for v in row.values()): continue
                def stamp(key):
                    t=datetime.datetime.fromisoformat(row[key].strip().replace('Z','+00:00'))
                    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)
                try:
                    t,pub=stamp('tradingdatetime'),stamp('publicationdatetime')
                    price=decimal.Decimal(row['mifidprice'].replace(',','.'))
                except (ValueError,decimal.InvalidOperation): continue
                if max(t,pub)>asof-datetime.timedelta(minutes=15) or not price.is_finite() or price<=0: continue
                local=t.astimezone(OSLO)
                minute=local.hour*60+local.minute
                if not 540<=minute<=985: continue
                for bucket in MARKS:
                    if not 0<=bucket-minute<=30:continue
                    end=local.replace(hour=bucket//60,minute=bucket%60,second=59,microsecond=999999)
                    if end>asof.astimezone(OSLO)-datetime.timedelta(minutes=15):continue
                    key=end.strftime('%Y-%m-%d %H:%M')
                    items=ticks.setdefault(key,{})
                    if isin not in items or (t,pub)>=items[isin][:2]: items[isin]=(t,pub,float(price))
    if not ticks: raise ValueError('empty '+loc)
    return ticks

MARKS=(*range(554,985,15),985)
GERMAN=['DE0005439004','DE000SHA0100','DE000DTR0CK8','DE0005190003','DE0007100000','DE0007664039']
def cboe_point(asof,doc,mark):
    local=asof.astimezone(OSLO)-datetime.timedelta(minutes=15)
    minute=local.hour*60+local.minute

    if not mark or minute>1030:return {}
    end=local.replace(hour=mark//60,minute=mark%60,second=59,microsecond=999999).astimezone(UTC)
    start=end-datetime.timedelta(minutes=30)
    links={}
    for u in re.findall(r'https://cdn\.cboe\.com/data/europe/equities/[a-zA-Z0-9_./-]+\.csv',str(doc)):
        if 'pretrade' in u:continue
        m=re.search(r'(\d{8}_\d{4})\.csv$',u)
        if not m:continue
        t=datetime.datetime.strptime(m[1],'%Y%m%d_%H%M').replace(tzinfo=UTC)
        if start<=t<=end:links[t]=u
    if not links:raise ValueError('ingen minuttfiler')
    result={}
    ids=set(BASKET[1:]+GERMAN)
    for t in sorted(links,reverse=True)[:6]:
        with urllib.request.urlopen(links[t],timeout=8) as response:
            lines=response.read(8000000).decode('utf-8-sig').splitlines()
        if t==max(links):print('Cboe format',len(lines),[len(r) for r in list(csv.reader(lines[:2]))],links[t].split('/')[-1])
        for row in csv.reader(lines):
            if len(row)<11 or row[1] not in ids or row[3:5]!=['EUR','MONE'] or row[6]!='CEUX': continue
            if re.search('CANC|AMND|BENC|NPFT|TNCP|XFPH|RFPT',','.join(row[11:])):continue
            try:
                stamp=lambda x:datetime.datetime.fromisoformat(x).replace(tzinfo=UTC)
                trade,pub=stamp(row[0]),stamp(row[8])
                price=float(row[2])
            except ValueError:continue
            if not (start<=trade<=end and trade<=pub<=asof-datetime.timedelta(minutes=15) and 0<price<100000):continue
            if row[1] not in result or trade>result[row[1]][0]:result[row[1]]=(trade,price)
    if not result:raise ValueError('ingen avstemte handler')
    print('Cboe tickers',mark,sorted(result))
    return {end.astimezone(OSLO).strftime('%Y-%m-%d %H:%M'):{k:v[1] for k,v in result.items()}}


def cboe(asof,old):
    local=asof.astimezone(OSLO)-datetime.timedelta(minutes=15)
    minute=local.hour*60+local.minute
    mark=max((m for m in MARKS if m<minute),default=None)
    if not mark or minute>1030:return {}
    url='https://www-api.cboe.com/europe/equities/transparency_data/get_file_map?category=equities&venue=dxe&trade_type=trade'
    doc=json.loads(urllib.request.urlopen(url,timeout=12).read(4000000))
    result=cboe_point(asof,doc,mark)
    # Fill one earlier observation on startup. Limit requests and respect provider errors.
    for m in (824,719,599):
        key=local.strftime('%Y-%m-%d ')+f'{m//60:02}:{m%60:02}'
        if m<mark and key not in old:
            try:result.update(cboe_point(asof,doc,m))
            except Exception as exc:print('Cboe history',str(exc)[:80])
            break
    return result

def benchmarks(previous,asof):
    local=asof.astimezone(OSLO)
    if previous.get('ids')!=BASKET: previous={}
    rows=dict(previous.get('rows',{}))
    if previous.get('checked'):
        elapsed=(asof-datetime.datetime.fromisoformat(previous['checked'])).total_seconds()
        if elapsed<45 or (rows and (local.weekday()>=5 or (local.hour,local.minute)<(9,30) or max(rows)>=local.strftime('%Y-%m-%d 16:25'))): return previous
    errors=[]
    from concurrent.futures import ThreadPoolExecutor
    extra=dict(previous.get('extra',{}))
    alt=dict(previous.get('alt',{}))
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs={loc:pool.submit(basket_file,loc,'CURRENT_TRADING_DAY',asof) for loc in ['OSL','PAR','MIL']}
        try:
            more=cboe(asof,alt)
            for key,items in more.items():
                alt.setdefault(key,{}).update(items)
        except Exception as e: errors.append('Cboe '+str(e)[:65])
        merged={}
        for loc,job in jobs.items():
            try:
                data=job.result()
            except Exception as e:
                errors.append(loc+' '+str(e)[:65])
                if getattr(e,'code',0) in (403,429):continue
                try: data=basket_file(loc,'SINCE_PREVIOUS_TRADING_DAY',asof)
                except Exception:continue
            for key,ticks in data.items():
                merged.setdefault(key,{}).update({i:t[2] for i,t in ticks.items()})
    for key,items in merged.items():
        if key in rows: continue
        extra.setdefault(key,{}).update(items)
        if all(i in extra[key] for i in BASKET):
            rows[key]=[extra[key][i] for i in BASKET]
            del extra[key]
    # Keep the last observation of each older trading day.
    days={k[:10]:k for k in sorted(rows)}
    keep=set(sorted(rows)[-1100:])|set(sorted(days.values())[-320:])
    return dict(ids=BASKET,checked=asof.isoformat(),rows={k:rows[k] for k in sorted(keep)},
        extra={k:extra[k] for k in sorted(extra)[-100:]},alt={k:alt[k] for k in sorted(alt)[-350:]},errors=errors)

if market.get('quote',{} ) and market['quote'].get('notice'):
    out['benchmarks']=old.get('benchmarks',{})
    out['autoEurope']=benchmarks(old.get('autoEurope',{}),datetime.datetime.now(UTC))

P.write_text(json.dumps(out,ensure_ascii=False,indent=2))
