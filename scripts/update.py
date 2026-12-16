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

def releases(page):
    items={}
    for href,body in re.findall(r'<a\b[^>]*?href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page,re.I|re.S):
        link=urllib.parse.urljoin(sources["Selskap"],html.unescape(href))
        if not re.match(r"https://www\.kongsbergautomotive\.com/media-news/press-releases/20\d\d/[^/?#]+",link): continue
        label=' '.join(html.unescape(re.sub('<[^>]+>',' ',body)).split())
        if len(label)>12: items[link]=label[:240]
    if not items: raise ValueError("Mangler meldingslenker")
    return [{"title":v,"url":k} for k,v in list(items.items())[:30]]

out={"attempt":now,"sources":{}}
for name,url in sources.items():
    prev=old.get("sources",{}).get(name,{})
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Borsradar research dashboard/1.0"})
        with urllib.request.urlopen(req,timeout=25) as r: raw=r.read(4000000)
        item={"url":url,"status":"ok","updated":now}
        if name=="Shortregister":
            item["total"],item["rows"]=parse_short(raw.decode("utf8"))
        elif name=="Selskap":
            item["articles"]=releases(raw.decode("utf8"))
        elif name in market_queries or name in ("Nyheter","Bransjenyheter","Garantier og rettstvister"):
            root=ET.fromstring(raw)
            item["articles"]=[{"title":x.findtext("title"),"url":x.findtext("link"),"date":x.findtext("pubDate")} for x in root.findall(".//item")[:40]]
            if name in market_queries:
                item["articles"]=[a for a in item["articles"] if a.get("title") and (a.get("url") or "").startswith("https://news.google.com/")]
                if not item["articles"]: raise ValueError("Ingen gyldige bransjetreff")
        elif name=="Valuta":
            root=ET.fromstring(raw)
            rates={x.attrib["currency"]:float(x.attrib["rate"]) for x in root.iter() if "currency" in x.attrib and "rate" in x.attrib}
            item["rates"]={"EUR/NOK":rates["NOK"],"USD/NOK":rates["NOK"]/rates["USD"],"PLN/NOK":rates["NOK"]/rates["PLN"]}
            item["date"]=next((x.attrib["time"] for x in root.iter() if "time" in x.attrib),None)
        else:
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
P.write_text(json.dumps(out,ensure_ascii=False,indent=2))
