import json, urllib.request, xml.etree.ElementTree as ET, datetime, pathlib, re, hashlib
P=pathlib.Path("data.json")
old=json.loads(P.read_text()) if P.exists() else {}
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
sources={"Aksjekurs":"https://query1.finance.yahoo.com/v8/finance/chart/KOA.OL?range=1y&interval=1d","Bransjenyheter":"https://news.google.com/rss/search?q=automotive+supplier+steer+by+wire&hl=en&gl=GB&ceid=GB:en","Garantier og rettstvister":"https://news.google.com/rss/search?q=%22Kongsberg+Automotive%22+(warranty+OR+lawsuit+OR+litigation)&hl=en&gl=GB&ceid=GB:en","Børsmeldinger":"https://live.euronext.com/en/listview/company-press-release/59247","Investor Relations":"https://www.kongsbergautomotive.com/investor-relations/","Nyheter":"https://news.google.com/rss/search?q=%22Kongsberg+Automotive%22&hl=en&gl=GB&ceid=GB:en","Shortregister":"https://ssr.finanstilsynet.no/Home/Details/NO0003033102","Steer By Wire":"https://www.kongsbergautomotive.com/products-services/commercial-vehicles/steer-by-wire/road-wheel-actuator-5000/","Valuta":"https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"}
out={"attempt":now,"sources":{}}
for name,url in sources.items():
    prev=old.get("sources",{}).get(name,{})
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Borsradar research dashboard/1.0"})
        with urllib.request.urlopen(req,timeout=25) as r: raw=r.read(4000000)
        item={"url":url,"status":"ok","updated":now}
        if name in ("Nyheter","Bransjenyheter","Garantier og rettstvister"):
            root=ET.fromstring(raw)
            item["articles"]=[{"title":x.findtext("title"),"url":x.findtext("link"),"date":x.findtext("pubDate")} for x in root.findall(".//item")[:40]]
        elif name=="Aksjekurs":
            result=json.loads(raw)["chart"]["result"][0]
            meta=result["meta"]
            if meta.get("currency")!="NOK": raise ValueError("Uventet valuta")
            q=result["indicators"]["quote"][0]
            item["history"]=[{"date":datetime.datetime.fromtimestamp(t,datetime.timezone.utc).date().isoformat(),"close":v,"volume":q["volume"][i]} for i,(t,v) in enumerate(zip(result["timestamp"],q["close"])) if v is not None]
            if not item["history"]: raise ValueError("Ingen kursdata")
            item["price"]=item["history"][-1]["close"]
            item["volume"]=item["history"][-1]["volume"]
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
P.write_text(json.dumps(out,ensure_ascii=False,indent=2))
