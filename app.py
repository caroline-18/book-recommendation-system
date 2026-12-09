import html
import re
import os
from datetime import date
import pandas as pd
import requests
import streamlit as st
from online_catalogue import search,query_for,related_query,rank_related

st.set_page_config(page_title='BookLens | Live Book Discovery',page_icon='📚',layout='wide')
st.markdown('''<style>
.block-container{max-width:1220px;padding-top:2rem;padding-bottom:3rem}
.hero{background:linear-gradient(115deg,#19382c,#42634b);border-radius:22px;padding:2.3rem;color:#fff;margin-bottom:1.5rem}.hero small{color:#f3d8a2;letter-spacing:.16em;font-weight:700}.hero h1{color:white;font-family:Georgia,serif;font-size:clamp(1.9rem,4vw,3.3rem);line-height:1.12;margin:.6rem 0}.hero p{color:#e0e9df;max-width:720px;margin:0}.cover{height:215px;border-radius:11px;background:#e8ddc7;display:flex;align-items:center;justify-content:center;position:relative;overflow:hidden;margin-bottom:12px}.cover span{position:absolute;color:#304b3b;text-align:center;font:1.1rem Georgia;padding:12px}.cover img{height:100%;width:100%;object-fit:contain;position:relative;color:#304b3b;text-align:center;font:1.1rem Georgia}.booktitle{font:700 1.1rem/1.35 Georgia;min-height:2.7em;overflow-wrap:anywhere}.author{font-size:.88rem;opacity:.85;margin:5px 0 8px}.stButton button{border-radius:9px}
</style>''',unsafe_allow_html=True)

@st.cache_data(ttl=3600,max_entries=256,show_spinner=False)
def live(q,page=1,limit=18): return search(q,page,limit)

@st.cache_resource
def research():
    from recommendation_core import load_artifacts
    return load_artifacts()

for key,default in [('reading',{}),('online_query',''),('online_page',1),('seed',None),('related_result',None)]:
    if key not in st.session_state: st.session_state[key]=default

def hero(label,title,desc):
    st.markdown(f'<div class="hero"><small>BOOKLENS / {label}</small><h1>{title}</h1><p>{desc}</p></div>',unsafe_allow_html=True)

def lookup(q,page=1,limit=18):
    try:
        with st.spinner('Searching Open Library…'): return live(q,page,limit)
    except requests.HTTPError as exc:
        code=exc.response.status_code if exc.response is not None else 0
        st.warning('Open Library is rate limiting requests. Try again later.' if code==429 else f'Online catalogue unavailable (HTTP {code}). Try again later.')
    except (requests.RequestException,ValueError,TypeError): st.warning('Could not reach the online catalogue. Try again later.')
    return None

def save(b): st.session_state.reading[b['id']]=b

def card(b,key,score=None,online=True):
    with st.container(border=True):
        title=html.escape(b['title']); author=html.escape(', '.join(b['authors']) or 'Unknown author')
        # Covers are constructed from validated numeric IDs or ISBNs, not arbitrary external HTML.
        cover=html.escape(b.get('cover',''),quote=True)
        cover_content = (
            f'<img src="{cover}" alt="{title}" loading="lazy" referrerpolicy="no-referrer">'
            if cover else f'<span>{title}</span>'
        )
        st.markdown(f'<div class="cover">{cover_content}</div><div class="booktitle">{title}</div><div class="author">{author}</div>',unsafe_allow_html=True)
        st.caption(str(b.get('year') or 'Year unavailable')+' · '+b['source'])
        if b.get('rating') is not None:
            st.caption(f"★ {float(b['rating']):.2f}/5 · {b.get('rating_count') or 0} ratings")
        if score is not None: st.caption(f'Metadata similarity: {score:.1%}' if online else f'Research similarity: {score:.1%}')
        if b.get('detail'): st.caption(b['detail'])
        with st.expander('Book details'):
            st.write('Subjects: '+(', '.join(b['subjects'][:8]) or 'Not available'))
            if b.get('editions'): st.write(f"Editions: {b['editions']}")
            if b.get('url'): st.link_button('View on Open Library',b['url'])
        saved=b['id'] in st.session_state.reading
        st.button('Saved ✓' if saved else '＋ Reading list',key=key+'save',disabled=saved,on_click=save,args=(b,),width='stretch')
        if online and st.button('Find similar',key=key+'similar',width='stretch'):
            st.session_state.seed=b; st.session_state.related_result=None
            st.session_state.pending_page='Similar books'; st.rerun()

def cards(items,prefix,online=True):
    for i in range(0,len(items),3):
        cols=st.columns(3)
        for j,(b,score) in enumerate(items[i:i+3]):
            with cols[j]: card(b,f'{prefix}-{i+j}-{b["id"]}',score,online)

def set_search(q):
    st.session_state.online_query=q; st.session_state.online_page=1

if 'pending_page' in st.session_state:
    st.session_state.nav=st.session_state.pop('pending_page')
st.sidebar.title('📚 BookLens')
st.sidebar.caption('LIVE BOOK DISCOVERY')
page=st.sidebar.radio('Explore',['Discover & search','Similar books','My reading list','Original ML research','About'],key='nav')
st.sidebar.divider(); st.sidebar.caption(f"{len(st.session_state.reading)} saved books · Online catalogue: Open Library")
st.sidebar.markdown('[GitHub research project](https://github.com/caroline-18/Book-Recommendation-System)')

if page=='Discover & search':
    hero('DISCOVER','Find your next favorite story.','Search an evolving online book catalogue, explore genres and discover new authors.')
    with st.form('search'):
        a,b=st.columns([3,1]); term=a.text_input('Search books',placeholder='Title, author, topic or ISBN'); kind=b.selectbox('Search by',['All','Title','Author','Subject','ISBN'])
        yr=st.selectbox('First published',['Any year',str(date.today().year),f'Since {date.today().year-4}'],index=0)
        go=st.form_submit_button('Search online catalogue',type='primary')
    if go:
        if term.strip(): set_search(query_for(term,kind,0 if yr=='Any year' else int(yr.split()[-1])))
        else: st.info('Enter a search term or select a genre below.')
    st.subheader('Explore by genre')
    genres=['Mystery','Romance','Fantasy','Science fiction','History','Biography','Self-help','Technology']
    for i in range(0,len(genres),4):
        for col,genre in zip(st.columns(4),genres[i:i+4]):
            if col.button(genre,key='genre-'+genre,width='stretch'): set_search(query_for(genre,'Subject'))
    if not st.session_state.online_query: st.info('Choose a genre or search for any book to begin. No local dataset is needed.')
    else:
        q=st.session_state.online_query; pg=st.session_state.online_page
        result=lookup(q,pg)
        if result is not None:
            st.subheader('Search results'); st.caption(f"{result['total']:,} matches reported by Open Library · Page {pg} · Catalogue metadata may be incomplete.")
            if not result['books']: st.info('No books returned. Try another query.')
            cards([(b,None) for b in result['books']],f'online-{pg}')
            a,b=st.columns(2)
            if a.button('← Previous page',disabled=pg<=1): st.session_state.online_page-=1; st.rerun()
            if b.button('Next page →',disabled=pg*18>=result['total'] or not result['books']): st.session_state.online_page+=1; st.rerun()
elif page=='Similar books':
    hero('RECOMMEND','Discover your next chapter.','Choose any online book and rank related candidates using author, title and subject metadata.')
    seed=st.session_state.seed
    if not seed: st.info('Start from Discover & search and click Find similar on a book.')
    else:
        st.subheader(seed['title']); st.caption(', '.join(seed['authors']) or 'Unknown author')
        st.caption('Live candidates are retrieved by author or subject. TF-IDF cosine similarity ranks those candidates; this is not a collaborative prediction or a probability.')
        if st.button('Generate related books',type='primary') or st.session_state.related_result is None:
            result=lookup(related_query(seed),1,50)
            if result is not None: st.session_state.related_result=rank_related(seed,result['books'])
        if st.session_state.related_result is not None:
            if not st.session_state.related_result: st.info('No related books found with available metadata.')
            cards(st.session_state.related_result,'related')
elif page=='My reading list':
    hero('LIBRARY','Your personal bookshelf.','Save discoveries from the online catalogue or original research. Export to keep your list.')
    if not st.session_state.reading: st.info('Your reading list is empty.')
    else:
        for i,(key,b) in enumerate(list(st.session_state.reading.items())):
            a,c=st.columns([4,1]); a.write(b['title']+' — '+', '.join(b['authors']))
            if c.button('Remove',key=f'remove-{i}'): del st.session_state.reading[key]; st.rerun()
        df=pd.DataFrame([{'Title':b['title'],'Author':', '.join(b['authors']),'Year':b.get('year'),'Source':b['source'],'URL':b.get('url','')} for b in st.session_state.reading.values()])
        st.download_button('Download reading list',df.to_csv(index=False),'booklens_reading_list.csv','text/csv')
        st.caption('Saved books persist for the current Streamlit session only.')
elif page=='Original ML research':
    hero('RESEARCH','Explore the original recommender.','The original reader-rating model is separate from live online discovery.')
    if st.checkbox('Load original saved recommendation model'):
        try:
            with st.spinner('Loading research artifacts…'): data=research()
            from recommendation_core import recommend
        except Exception as exc:
            st.warning('The original research artifacts could not be loaded. Live online discovery is unaffected.'); st.code(type(exc).__name__+': '+str(exc)); st.stop()
        titles=data['titles']; st.metric('Collaborative catalogue titles',len(titles))
        if not titles: st.stop()
        seeds=st.multiselect('Choose up to five books',titles,default=[titles[0]],max_selections=5)
        mode=st.radio('Method',['Collaborative','Metadata','Hybrid'],horizontal=True)
        weight=st.slider('Collaborative weight',0.,1.,.7,.05) if mode=='Hybrid' else .7
        def oldbook(title,row):
            def val(k):
                v=row.get(k,''); return '' if pd.isna(v) else str(v)
            isbn=re.sub(r'[^0-9Xx]','',val('ISBN'))
            return {'id':'research:'+title,'title':title,'authors':[val('Book-Author') or 'Unknown author'],'subjects':[], 'year':val('Year-Of-Publication'),'cover':f'https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg?default=false' if len(isbn) in (10,13) else '', 'source':'Original research'}
        if seeds:
            out=recommend(data,seeds,mode,weight,9)
            cards([(oldbook(r['Book-Title'],data['catalogue'].loc[r['Book-Title']]),r['score']) for _,r in out.iterrows()],'research',False)
            st.dataframe(out,width='stretch',hide_index=True)
        with st.expander('Original popular books'):
            popular=data['popular']; st.dataframe(popular[['Book-Title','Book-Author','num_ratings','avg_ratings']],width='stretch',hide_index=True)
        st.caption('Original collaborative filtering is limited to its saved rating matrix. Metadata and hybrid extensions are exploratory, not independently validated.')
else:
    hero('ABOUT','Two approaches to book discovery.','An evolving online catalogue alongside the original machine learning research.')
    st.markdown('**Online discovery:** Open Library Search API, book cover IDs and metadata. Related books use TF-IDF cosine similarity on a bounded candidate set.\n\n**Original research:** Item-based collaborative filtering from historical ratings, with a separate metadata/hybrid extension.\n\n**Limitations:** Online metadata, publication years, ratings and cover availability depend on Open Library. Results are not a complete list of all published books. The service is cached for one hour and requests are rate limited. No reader-interaction data is collected for live recommendations. No full-text book downloads are provided.\n\n[Open Library](https://openlibrary.org/) · [API documentation](https://openlibrary.org/developers/api)')
