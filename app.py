import html
import re
import pandas as pd
import streamlit as st
from recommendation_core import load_artifacts,recommend

st.set_page_config(page_title='BookLens | Intelligent Book Discovery',page_icon='📚',layout='wide')
st.markdown('''<style>
.block-container{max-width:1250px;padding-top:2rem;padding-bottom:3rem}
.hero{background:linear-gradient(120deg,#19362c,#365747);border-radius:22px;padding:2.4rem;margin-bottom:1.5rem;color:#fff;box-shadow:0 12px 30px #17362c15}
.hero small{color:#e9c98c;letter-spacing:.18em;font-weight:700}.hero h1{color:#fff;font-family:Georgia,serif;font-size:clamp(2rem,5vw,3.3rem);line-height:1.15;margin:.6rem 0}.hero p{color:#e0e9df;max-width:660px;margin:0;font-size:1rem}
.bookcover{height:210px;background:linear-gradient(140deg,#d4c5a5,#f1e8d7);border-radius:12px;display:flex;align-items:center;justify-content:center;overflow:hidden;position:relative;margin-bottom:12px}.bookcover img{height:100%;max-width:100%;object-fit:contain;position:relative}.bookcover .placeholder{position:absolute;color:#43594d;font-family:Georgia;font-size:1rem;padding:12px;text-align:center}.booktitle{font-family:Georgia,serif;font-size:1.12rem;font-weight:700;line-height:1.3;min-height:2.8em;overflow-wrap:anywhere}.bookauthor{font-size:.86rem;opacity:.8;margin:5px 0 9px}.pill{font-size:.8rem;border:1px solid #9aaea3;border-radius:20px;padding:4px 9px;display:inline-block;margin:2px 0}[data-testid="stMetric"]{border:1px solid #a6b9ac55;border-radius:14px;padding:14px}.stButton button{border-radius:9px}
</style>''',unsafe_allow_html=True)

@st.cache_resource
def load(): return load_artifacts()
try:
    data=load()
except Exception as exc:
    st.error('BookLens could not load the saved recommendation artifacts. Check the models folder and Python dependencies.')
    st.exception(exc)
    st.stop()
if 'reading' not in st.session_state: st.session_state.reading={}

def hero(label,title,description):
    st.markdown(f'<div class="hero"><small>BOOKLENS / {label}</small><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)

def text(v,default='Unknown'):
    return default if pd.isna(v) or not str(v).strip() else str(v)

def info(title, row=None):
    if row is None:
        row=data['catalogue'].loc[title] if title in data['catalogue'].index else {}
    return {'Title':title,'Author':text(row.get('Book-Author','')),'ISBN':text(row.get('ISBN',''),''),'Publisher':text(row.get('Publisher',''),''),'Year':text(row.get('Year-Of-Publication',''),'')}

def cover(b):
    title=html.escape(b['Title']); isbn=re.sub(r'[^0-9Xx]','',b.get('ISBN',''))
    url=f'https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg?default=false' if len(isbn) in (10,13) else ''
    pic=f'<img src="{url}" alt="" loading="lazy" referrerpolicy="no-referrer">' if url else ''
    st.markdown(f'<div class="bookcover"><div class="placeholder">{title}</div>{pic}</div><div class="booktitle">{title}</div><div class="bookauthor">{html.escape(b["Author"])}</div>',unsafe_allow_html=True)

def card(b, key, details=''):
    with st.container(border=True):
        cover(b)
        if details: st.caption(details)
        saved=b['Title'] in st.session_state.reading
        if st.button('✓ Saved' if saved else '＋ Reading list',key=key,use_container_width=True,disabled=saved):
            st.session_state.reading[b['Title']]=b
            st.rerun()

def cards(items,prefix):
    for offset in range(0,len(items),3):
        cols=st.columns(3)
        for j,(b,detail) in enumerate(items[offset:offset+3]):
            with cols[j]: card(b,f'{prefix}-{offset+j}',detail)

def popular_info(row):
    b=info(str(row['Book-Title']),row)
    if not b['ISBN'] and b['Title'] in data['catalogue'].index:
        b['ISBN']=info(b['Title'])['ISBN']
    return b

st.sidebar.markdown('## 📚 BookLens')
st.sidebar.caption('INTELLIGENT BOOK DISCOVERY')
page=st.sidebar.radio('Explore',['Discover','Find similar books','Personalized discovery','My reading list','Behind the algorithm'],label_visibility='collapsed')
st.sidebar.divider(); st.sidebar.caption(f"{len(data['titles']):,} titles in similarity engine · {len(st.session_state.reading)} saved")
st.sidebar.markdown('[Source code](https://github.com/caroline-18/Book-Recommendation-System)')
st.sidebar.caption('Research demo · No account or external API key required. Covers are requested from Open Library and may be unavailable.')

if page=='Discover':
    hero('DISCOVER','Your next great read starts here.','Explore reader favorites and find your next story through machine learning.')
    for c,(label,value) in zip(st.columns(3),[('Book metadata records',f"{data['book_rows']:,}"),('Similarity catalogue',f"{len(data['titles']):,}"),('Popular books',len(data['popular']))]): c.metric(label,value)
    st.subheader('Reader favorites'); st.caption('Original popularity ranking: at least 250 rating records, sorted by mean recorded rating (including zeros).')
    query=st.text_input('Search popular books or authors',placeholder='Try a title or author…')
    p=data['popular']; mask=p['Book-Title'].astype(str).str.contains(query,case=False,regex=False)|p['Book-Author'].astype(str).str.contains(query,case=False,regex=False)
    p=p[mask].reset_index(drop=True)
    if p.empty: st.info('No matching books in the popular catalogue.')
    else:
        num=(len(p)+8)//9; pg=st.selectbox('Page',range(1,num+1),format_func=lambda n:f'{n} of {num}')
        cards([(popular_info(r),f"Mean rating {float(r['avg_ratings']):.2f}/10 · {int(r['num_ratings']):,} records") for _,r in p.iloc[(pg-1)*9:pg*9].iterrows()],f'pop-{pg}-{query}')
elif page in ['Find similar books','Personalized discovery']:
    single=page=='Find similar books'
    hero('RECOMMEND','Find stories you will love.','Choose a favorite title or build a multi-book profile. Explore the similarity behind every suggestion.')
    titles=data['titles']; default='1984' if '1984' in titles else titles[0]
    if single: seeds=[st.selectbox('Choose a book',titles,index=titles.index(default),format_func=lambda t:f"{t} — {info(t)['Author']}")]
    else: seeds=st.multiselect('Choose up to five favorite books',titles,default=[default],max_selections=5,format_func=lambda t:f"{t} — {info(t)['Author']}")
    a,b=st.columns([2,1]); mode=a.radio('Recommendation method',['Collaborative','Metadata','Hybrid'],horizontal=True,index=0 if single else 2); limit=b.selectbox('Number of suggestions',[6,9,12,15],index=1)
    weight=st.slider('Collaborative weight in hybrid score',0.,1.,.7,.05) if mode=='Hybrid' else .7
    st.caption('Collaborative = original reader-pattern cosine similarity. Metadata = new character n-gram TF-IDF over title, author and publisher. Hybrid = weighted average. Scores are similarities, not probabilities or accuracy.')
    if not seeds: st.info('Select at least one favorite to begin.')
    else:
        results=recommend(data,seeds,mode,weight,limit)
        st.subheader('Recommended for you')
        cards([(info(r['Book-Title']),f"Similarity: {r['score']*100:.1f}%") for _,r in results.iterrows()],page)
        with st.expander('Explore recommendation scores',expanded=False):
            table=results.set_index('Book-Title')
            st.bar_chart(table[['score','collaborative','metadata']])
            st.dataframe(table.style.format('{:.3f}'),use_container_width=True)
            st.download_button('Download recommendation scores',results.to_csv(index=False),'booklens_recommendations.csv','text/csv')
elif page=='My reading list':
    hero('LIBRARY','Make room for your next story.','Your saved books live in this browser session. Export your list to keep it.')
    if not st.session_state.reading: st.info('Your reading list is empty. Save a book from Discover or Recommendations.')
    else:
        for i,(t,b) in enumerate(list(st.session_state.reading.items())):
            c1,c2=st.columns([4,1]); c1.write(f"**{t}** — {b['Author']}")
            if c2.button('Remove',key=f'remove-{i}'):
                del st.session_state.reading[t]; st.rerun()
        st.download_button('Download reading list',pd.DataFrame(list(st.session_state.reading.values())).to_csv(index=False),'booklens_reading_list.csv','text/csv')
        if st.button('Clear reading list'):
            st.session_state.reading={}; st.rerun()
else:
    hero('RESEARCH','The science behind discovery.','A transparent look at the original recommender and the portfolio extensions.')
    for c,(label,value) in zip(st.columns(3),[('Similarity catalogue',len(data['titles'])),('Reader columns',data['reader_count']),('Matrix dimensions',f"{len(data['titles'])} × {len(data['titles'])}")]): c.metric(label,value)
    st.markdown('''### Original research pipeline
1. Join book metadata and ratings by ISBN.
2. Retain readers with more than 200 rating records and books with at least 50 records from those readers.
3. Build a book–reader pivot table and fill missing ratings with zero.
4. Compute item–item cosine similarities and rank the nearest neighbors.

### New portfolio enhancements
Metadata-based TF-IDF on title, author and publisher; weighted hybrid similarity; averaged multi-book profiles; interactive score exploration and a session reading list.

### Limitations
The original rating matrix treats missing and zero ratings alike. It may favor popular items and sparse user overlap can affect similarity. Metadata does not include book descriptions or genres. The new hybrid method has not been independently validated on held-out ratings, so no accuracy claim is made. Only aggregate counts and book metadata are displayed, not individual reader ratings or IDs. External cover availability is not guaranteed.''')
    st.subheader('Popular catalogue rating records'); st.bar_chart(data['popular'].head(15).set_index('Book-Title')['num_ratings'])
