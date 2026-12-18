"""Trae todos los herrajes de San Francisco (sanfrancisco-tienda.ar) con rubro, marca, precio y stock.
Uso: python scripts/sf_herrajes.py herrajes.json  (después se suman a web/static/catalogo_sf.json como "herrajes")."""
import re, html, json, time, sys, urllib.request
BASE='https://sanfrancisco-tienda.ar'
def get(u):
    err=None
    for k in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read().decode('utf-8','replace')
        except Exception as e:
            err=e; time.sleep(2)
    raise err
def listar(cat):
    out=[];p=1
    while True:
        s=get(f'{BASE}/catalogue/category/{cat}/?page={p}'); time.sleep(.4)
        for a in re.findall(r'<article class="product_pod">(.*?)</article>',s,re.S):
            u=re.search(r'href="(/catalogue/[^"]+)"',a).group(1)
            t=html.unescape(re.search(r'title="([^"]+)"',a).group(1)).strip()
            pr=re.search(r'price_color">\s*([\d\.,]+)',a)
            out.append({'url':BASE+u,'nombre':t,'precio':round(float(pr.group(1).replace('.','').replace(',','.')),2) if pr else None,'stock':'instock' in a})
        if f'page={p+1}' not in s or p>60: break
        p+=1
    return out
home=get(BASE+'/')
cats=sorted(set(re.findall(r'href="/catalogue/category/(herrajes/[^"]+?)/"',home)))
nombre=lambda c:html.unescape(re.sub(r'_\d+$','',c.split('/')[-1]).replace('-',' ')).capitalize()
por={x['url']:dict(x,rubro='',sub='',obra=False) for x in listar('herrajes_12')}
print('total',len(por),file=sys.stderr)
for c in sorted(cats,key=lambda c:c.count('/')):
    parts=c.split('/')
    if len(parts)<3: 
        if parts[1].startswith('herrajes-para-obra'):
            for x in listar(c): por.setdefault(x['url'],dict(x,rubro='',sub='',obra=True))['obra']=True
        continue
    L=listar(c);print(c,len(L),file=sys.stderr)
    for x in L:
        y=por.setdefault(x['url'],dict(x,rubro='',sub='',obra=False))
        if len(parts)==3: y['rubro']=nombre(parts[2]); y['obra']=parts[1].startswith('herrajes-para-obra')
        else: y['rubro']=y['rubro'] or nombre(parts[2]); y['sub']=nombre(parts[3])
MARCAS=['HAFELE','HÄFELE','BLUM','GRASS','HETTICH','EURO','ZEN','SKO','KALLAY','DUCASSE','TEL-FIX','TELFIX','RAFIX','MINIFIX','EMUCA','FGV','SALICE','KESSEBOHMER','REHAU','CURRENT','HERMAN','NIVEL']
for y in por.values():
    n=y['nombre'].upper();y['marca']=next((m.title().replace('Hafele','Häfele') for m in MARCAS if re.search(r'\b'+re.escape(m)+r'\b',n)),'')
json.dump(sorted(por.values(),key=lambda y:(y['obra'],y['rubro'],y['sub'],y['nombre'])),open(sys.argv[1],'w'),ensure_ascii=False,indent=0)
