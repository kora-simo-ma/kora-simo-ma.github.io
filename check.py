#!/usr/bin/env python3
"""Checks the built ./dist: every internal link/asset exists, every page has SEO tags, JSON-LD parses."""
import os,re,sys,json
from urllib.parse import urlparse
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dist')
pages=[];bad=[];seo=[]
for r,_,fs in os.walk(D):
    for f in fs:
        if f.endswith('.html') and not f.startswith(('google','offline')): pages.append(os.path.join(r,f))
def exists(u):
    p=urlparse(u).path
    if p.endswith('/'): p+='index.html'
    return os.path.isfile(D+p) or os.path.isfile(D+p+'/index.html')
links=0
for p in pages:
    h=open(p,encoding='utf-8').read(); rel=p[len(D):]
    for u in re.findall(r'(?:href|src)="([^"]+)"',h):
        if u.startswith(('http','data:','mailto:')) : continue
        if u.startswith('#'): bad.append((rel,u)); continue
        links+=1
        if not exists(u): bad.append((rel,u))
    if '#/' in h: bad.append((rel,'hash route left'))
    for tag in (t for t in ('<title>','name="description"','rel="canonical"','property="og:title"','property="og:description"','property="og:url"','application/ld+json','name="robots"') if not (rel=='/404.html' and t=='application/ld+json')):
        if tag not in h: seo.append((rel,tag))
    for j in re.findall(r'<script type="application/ld\+json">(.*?)</script>',h,re.S):
        try: json.loads(j)
        except Exception as e: seo.append((rel,'bad json-ld'))
    c=re.search(r'rel="canonical" href="([^"]+)"',h)
    if c and rel!='/404.html':
        exp=c.group(1).split('/',3)[3]; 
        if '/'+exp!=rel.replace('index.html','') : seo.append((rel,'canonical mismatch '+c.group(1)))
print('pages',len(pages),'internal links checked',links)
print('broken',bad[:20],len(bad)); print('seo',seo[:20],len(seo))
sys.exit(1 if bad or seo else 0)
