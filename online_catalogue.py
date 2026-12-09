"""Low-volume, user-triggered Open Library search and metadata similarity."""
import os
import re
import threading
import time
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

API = 'https://openlibrary.org/search.json'
FIELDS = 'key,title,author_name,first_publish_year,cover_i,subject,edition_count,ratings_average,ratings_count'
_lock = threading.Lock()
_last = 0.0

def quoted(s):
    return '"' + str(s).replace('\\','\\\\').replace('"','\\"') + '"'

def query_for(value, kind='All', year=0):
    value = str(value).strip()[:160]
    field = {'Title':'title','Author':'author','Subject':'subject','ISBN':'isbn'}.get(kind)
    q = f'{field}:{quoted(value)}' if field else value
    if year:
        q = f'({q}) AND first_publish_year:[{int(year)} TO *]'
    return q

def normalize(d):
    key = str(d.get('key',''))
    if re.fullmatch(r'OL\d+W',key): key='/works/'+key
    if not re.fullmatch(r'/works/OL\d+W', key): return None
    title = str(d.get('title') or 'Untitled')
    authors = [str(x) for x in (d.get('author_name') or [])[:5]]
    subjects = [str(x) for x in (d.get('subject') or [])[:40]]
    cover = d.get('cover_i')
    return {'id':key,'title':title,'authors':authors,'subjects':subjects,'year':d.get('first_publish_year'),
            'cover':f'https://covers.openlibrary.org/b/id/{cover}-M.jpg?default=false' if isinstance(cover,int) and cover>0 else '',
            'url':'https://openlibrary.org'+key,'rating':d.get('ratings_average'),'rating_count':d.get('ratings_count'),
            'editions':d.get('edition_count'),'source':'Open Library'}

def search(q,page=1,limit=18):
    global _last
    contact=os.getenv('OPENLIBRARY_CONTACT','').strip()
    headers={'User-Agent':'BookLens-Portfolio/2.0 (https://github.com/caroline-18/Book-Recommendation-System)'+(f' ({contact})' if contact else '')}
    if contact: headers['From']=contact
    with _lock:
        time.sleep(max(0,1.1-(time.monotonic()-_last)))
        try:
            r=requests.get(API,params={'q':q,'fields':FIELDS,'page':int(page),'limit':min(50,max(1,int(limit)))},headers=headers,timeout=20)
        finally: _last=time.monotonic()
    r.raise_for_status()
    data=r.json()
    docs=[b for d in data.get('docs',[]) if (b:=normalize(d)) is not None]
    return {'books':list({b['id']:b for b in docs}.values()),'total':int(data.get('numFound',data.get('num_found',0)) or 0)}

def related_query(seed):
    parts=[]
    if seed['authors']: parts.append('author:'+quoted(seed['authors'][0]))
    # A small number of subject clauses keeps the live query bounded.
    subjects=[s for s in seed['subjects'] if 2<=len(s)<=70 and s.casefold() not in {'fiction','literature','accessible book','protected daisy','in library','overdrive','internet archive wishlist'}]
    parts.extend('subject:'+quoted(s) for s in subjects[:3])
    if not parts and seed['subjects']: parts.append('subject:'+quoted(seed['subjects'][0]))
    return ' OR '.join(parts) if parts else query_for(seed['title'])

def rank_related(seed,candidates,limit=12):
    books=[b for b in {b['id']:b for b in candidates}.values() if b['id']!=seed['id']]
    if not books: return []
    def text(b):
        return ' '.join([b['title'],*b['authors'],*b['authors'],*b['subjects']])
    try:
        vectors=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)).fit_transform([text(seed)]+[text(b) for b in books])
        scores=cosine_similarity(vectors[:1],vectors[1:]).ravel()
    except ValueError: return []
    return [(books[i],float(scores[i])) for i in sorted(range(len(books)),key=lambda i:-scores[i])[:limit] if scores[i]>0]
