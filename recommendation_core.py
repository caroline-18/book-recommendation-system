from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent

def load_artifacts(folder=ROOT/'models'):
    # Only load the trusted, repository-controlled research artifacts.
    books = pd.read_pickle(folder/'books.pkl')
    popular = pd.read_pickle(folder/'popularity.pkl')
    pt = pd.read_pickle(folder/'pt.pkl')
    scores = np.asarray(pd.read_pickle(folder/'similarity_scores.pkl'), dtype=float)
    titles = pt.index.astype(str).tolist()
    if len(set(titles)) != len(titles) or scores.shape != (len(titles),len(titles)) or not np.isfinite(scores).all():
        raise ValueError('The saved similarity matrix and book index are inconsistent.')
    needed = ['Book-Title','Book-Author']
    if not set(needed).issubset(books.columns) or not set(needed+['num_ratings','avg_ratings']).issubset(popular.columns):
        raise ValueError('Book metadata does not match the expected notebook schema.')
    metadata = books.dropna(subset=['Book-Title']).drop_duplicates('Book-Title').copy()
    keep = [c for c in ['Book-Title','Book-Author','ISBN','Publisher','Year-Of-Publication','Image-URL-M'] if c in metadata]
    metadata = metadata[keep].set_index('Book-Title')
    # Keep only the metadata needed for the catalogue; do not retain user IDs or ratings.
    catalogue = metadata.reindex(titles).reset_index().rename(columns={'index':'Book-Title'})
    for c in ['Book-Author','Publisher','ISBN','Year-Of-Publication']:
        if c not in catalogue: catalogue[c]=''
    text = (catalogue['Book-Title'].fillna('').astype(str) + ' ' + catalogue['Book-Author'].fillna('').astype(str) + ' ' + catalogue['Book-Author'].fillna('').astype(str) + ' ' + catalogue['Publisher'].fillna('').astype(str))
    content = cosine_similarity(TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),min_df=1).fit_transform(text))
    popular = popular.drop_duplicates('Book-Title').copy().reset_index(drop=True)
    return {'titles':titles,'collab':scores,'content':content,'catalogue':catalogue.set_index('Book-Title'),'popular':popular,'reader_count':int(pt.shape[1]),'book_rows':len(books)}

def recommend(data, seeds, mode='Collaborative', weight=.7, limit=9):
    lookup={t:i for i,t in enumerate(data['titles'])}
    ids=list(dict.fromkeys(lookup[s] for s in seeds if s in lookup))
    if not ids: return pd.DataFrame(columns=['Book-Title','score','collaborative','metadata'])
    collab=np.clip(data['collab'][ids].mean(axis=0),0,1)
    content=np.clip(data['content'][ids].mean(axis=0),0,1)
    score=collab.copy() if mode=='Collaborative' else content.copy() if mode=='Metadata' else weight*collab+(1-weight)*content
    order=[i for i in np.argsort(-score,kind='stable') if i not in ids][:limit]
    return pd.DataFrame({'Book-Title':[data['titles'][i] for i in order],'score':score[order],'collaborative':collab[order],'metadata':content[order]})
