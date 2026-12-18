# Baja los cantos (tapacantos) de la tienda de San Francisco: python scripts/sf_cantos.py salida.json
# Despues se pasan a web/static/catalogo_sf.json (clave "cantos", precio por metro con IVA).
import re, html, json, time, sys, urllib.request
BASE='https://sanfrancisco-tienda.ar'
def get(u):
    for k in range(3):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=40)
            return r.read().decode('utf-8','replace')
        except Exception as e:
            time.sleep(2); err=e
    raise err
def listar(cat):
    out=[];p=1
    while True:
        s=get(f'{BASE}/catalogue/category/{cat}/?page={p}'); time.sleep(.4)
        for a in re.findall(r'<article class="product_pod">(.*?)</article>',s,re.S):
            u=re.search(r'href="(/catalogue/[^"]+)"',a).group(1)
            t=html.unescape(re.search(r'title="([^"]+)"',a).group(1)).strip()
            pr=re.search(r'price_color">\s*([\d\.,]+)',a)
            st='instock' in a
            out.append({'url':BASE+u,'nombre':t,'precio':round(float(pr.group(1).replace('.','').replace(',','.')),2) if pr else None,'stock':st})
        if f'page={p+1}' not in s: break
        p+=1
    return out
hojas={
 'cantos-o-filos/canto-pvcabs/pvc-egger/22x045_139':('Egger','PVC','22x0,45'),'cantos-o-filos/canto-pvcabs/pvc-egger/22x2_140':('Egger','PVC','22x2'),
 'cantos-o-filos/canto-pvcabs/pvc-egger/23x13mm_156':('Egger','PVC','23x1,3'),'cantos-o-filos/canto-pvcabs/pvc-egger/45x045_141':('Egger','PVC','45x0,45'),
 'cantos-o-filos/canto-pvcabs/pvc-faplac/22x045_131':('Faplac','PVC','22x0,45'),'cantos-o-filos/canto-pvcabs/pvc-faplac/22x2_137':('Faplac','PVC','22x2'),
 'cantos-o-filos/canto-pvcabs/pvc-faplac/29x045_136':('Faplac','PVC','29x0,45'),'cantos-o-filos/canto-pvcabs/pvc-faplac/45x045_133':('Faplac','PVC','45x0,45'),
 'cantos-o-filos/canto-pvcabs/pvc-rauvisio_224':('Rauvisio','PVC',''),
 'cantos-o-filos/canto-pvcabs/pvc-sadepan/22x045_143':('Sadepan','PVC','22x0,45'),'cantos-o-filos/canto-pvcabs/pvc-sadepan/22x2_144':('Sadepan','PVC','22x2'),
 'cantos-o-filos/canto-pvcabs/pvc-sadepan/40x045_145':('Sadepan','PVC','40x0,45'),
 'cantos-o-filos/canto-madera-natural/22mm_128':('','Madera natural','22'),'cantos-o-filos/canto-madera-natural/50mm_129':('','Madera natural','50'),
 'cantos-o-filos/termo-papel/22mm_126':('','Termo papel','22'),'cantos-o-filos/termo-papel/50mm_125':('','Termo papel','50'),'cantos-o-filos/termo-papel/6075mm_127':('','Termo papel','60/75'),
}
por={}
for c in ['cantos-o-filos_9']:
    for x in listar(c): por[x['url']]=x
print('total',len(por),file=sys.stderr)
for c,(marca,tipo,med) in hojas.items():
    L=listar(c);print(c,len(L),file=sys.stderr)
    for x in L:
        y=por.setdefault(x['url'],x);y.update(marca=marca or y.get('marca',''),tipo=tipo,medida=med or y.get('medida',''))
for y in por.values():
    n=y['nombre'].upper()
    if not y.get('tipo'): y['tipo']='PVC' if 'PVC' in n or 'ABS' in n else 'Madera natural' if 'MADERA' in n else 'Termo papel' if 'PAPEL' in n or 'TERMO' in n else 'Canto'
    if not y.get('marca'): y['marca']='Egger' if 'EGGER' in n else 'Faplac' if 'FAPLAC' in n else 'Sadepan' if 'SADEPAN' in n else 'Rehau' if 'REHAU' in n or 'RAUVISIO' in n else ''
    if not y.get('medida'):
        m=re.search(r'(\d{2})\s*[Xx]\s*(\d+(?:[.,]\d+)?)',n)
        if m:
            e=m.group(2).replace('.',',');e={'045':'0,45','13':'1,3','1':'1,3' if 'MIRRORGLOS' in n else '1'}.get(e,e);y['medida']=f'{m.group(1)}x{e}'
        else:
            m=re.search(r'(\d{2})\s*MM',n);y['medida']=m.group(1) if m else ''
json.dump(sorted(por.values(),key=lambda y:(y['tipo'],y['marca'],y['medida'],y['nombre'])),open(sys.argv[1],'w'),ensure_ascii=False,indent=0)
