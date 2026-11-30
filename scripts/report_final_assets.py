"""Illustrations originales du rapport final, uniquement depuis les preuves existantes."""
from pathlib import Path
import json
import shutil
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Ellipse

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'docs/rapport_WebCognitive_assets'
NAVY, BLUE, GRAY = '#183653', '#2268A5', '#EDF2F6'


def save(fig, name):
    fig.savefig(ASSETS / f'{name}.svg', bbox_inches='tight', facecolor='white')
    fig.savefig(ASSETS / f'{name}.png', dpi=220, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def box(ax, x, y, text, width=3.3, height=.85):
    ax.add_patch(FancyBboxPatch((x-width/2,y-height/2),width,height,boxstyle='round,pad=0.06',
                              facecolor=GRAY,edgecolor=BLUE,linewidth=1.1))
    ax.text(x,y,text,ha='center',va='center',fontsize=11,color=NAVY)


def arrow(ax, a, b, label=None):
    ax.annotate('',xy=b,xytext=a,arrowprops={'arrowstyle':'->','color':BLUE,'lw':1.2})
    if label:ax.text((a[0]+b[0])/2,(a[1]+b[1])/2+.12,label,ha='center',fontsize=9,color=NAVY)


def flow(name, rows, chained=True):
    fig, ax=plt.subplots(figsize=(9, max(3,len(rows)*1.35)))
    ax.set(xlim=(0,10),ylim=(0,len(rows)*1.4));ax.axis('off')
    for i,(left,right) in enumerate(rows):
        y=(len(rows)-i)*1.35-.65
        box(ax,2.2,y,left,3.7);box(ax,7.8,y,right,3.7)
        arrow(ax,(4.15,y),(5.85,y))
        if chained and i<len(rows)-1:arrow(ax,(7.8,y-.46),(2.2,y-.9))
    save(fig,name)


def sequence(name, actors, messages):
    fig,ax=plt.subplots(figsize=(9, max(4,len(messages)*.55+1.7)))
    xs=[i*9/(len(actors)-1)+.5 for i in range(len(actors))];top=len(messages)+1
    ax.set(xlim=(-.3,10.3),ylim=(-.5,top+1));ax.axis('off')
    for x,label in zip(xs,actors):
        box(ax,x,top,label,1.7,.65);ax.plot([x,x],[-.2,top-.4],ls='--',lw=.7,color='#94A2B2')
    for i,(a,b,text) in enumerate(messages):
        y=top-i-1;arrow(ax,(xs[a],y),(xs[b],y));ax.text((xs[a]+xs[b])/2,y+.17,text,ha='center',fontsize=9.5,color=NAVY)
    save(fig,name)


def make_assets():
    ASSETS.mkdir(parents=True,exist_ok=True)
    fig,ax=plt.subplots(figsize=(9,6));ax.set(xlim=(0,11),ylim=(0,7));ax.axis('off')
    for x,y,text in [(1.8,6,'Corpus multi-formats'),(5.3,6,'Extraction / nettoyage'),(8.8,6,'JSON + métadonnées'),
                     (8.8,3.8,'Chunks + embeddings'),(5.3,3.8,'ChromaDB / recherche'),(1.8,3.8,'FastAPI /ask'),
                     (1.8,1.5,'Ollama : choix d’extraits'),(5.3,1.5,'Streamlit : chat / dashboard'),(8.8,1.5,'/analytics : Pandas / Plotly')]:box(ax,x,y,text,3.0,.9)
    for a,b in [((3.35,6),(3.75,6)),((6.85,6),(7.25,6)),((8.8,5.5),(8.8,4.3)),
                ((7.25,3.8),(6.85,3.8)),((3.75,3.8),(3.35,3.8)),((1.8,3.3),(1.8,2)),
                ((2.1,2),(2.1,3.3)),((3.0,3.3),(4.3,2)),((8.8,3.3),(8.8,2)),((7.25,1.5),(6.85,1.5))]:arrow(ax,a,b)
    ax.plot([10.35,10.7,10.7],[6,6,1.5],color=BLUE,lw=1.1);arrow(ax,(10.7,1.5),(10.35,1.5))
    save(fig,'architecture')
    flow('etapes',[('1. Corpus et cadrage','2. Extraction et nettoyage'),('3. Chunking et embeddings','4. Base et API'),
                   ('5. Recherche et RAG','6. Interface conversationnelle'),('7. Analyses et exports','8. Validation et documentation')])
    flow('ingestion',[('Document original conservé','Détection du format'),('Extracteur spécialisé','TextCleaner.clean'),
                      ('Pages, positions et avertissements','JSON + rapport CSV')])
    flow('rag',[('Question et top_k','Recherche sémantique + lexicale'),('Passages et voisinage','Contexte borné à 12 000 caractères'),
                ('Huit unités présélectionnées','Ollama choisit des identifiants'),('Validation du texte et des citations','Réponse exacte ou abstention')])
    flow('api',[('Artefacts validés 500/100','IndexingService / ChromaStore'),('Collection existante','/health, /stats, /search, /ask'),
                ('JSON et chunks sur disque','/analytics (sans ouvrir ChromaDB)'),('Streamlit : client HTTP local','Chat et dashboard séparés')],chained=False)
    flow('validation',[('Unités et contrats','Artefacts et empreintes'),('API et copies temporaires','Intégrations locales Ollama'),
                       ('Recette documentaire manuelle','Captures et exports vérifiés')])
    sequence('sequence_rag',['Utilisateur','Streamlit','FastAPI','Recherche','Ollama'],[
        (0,1,'Question'),(1,2,'POST /ask'),(2,3,'rag_candidates / ChromaDB'),(3,2,'Passages + provenance'),
        (2,4,'Catalogue d’extraits'),(4,2,'Identifiants sélectionnés'),(2,1,'Texte validé + sources'),(1,0,'Réponse et citations')])
    sequence('sequence_dashboard',['Utilisateur','Streamlit','FastAPI','Artefacts'],[
        (0,1,'Ouvrir Dashboard'),(1,2,'GET /analytics'),(2,3,'JSON + manifestes + chunks'),(3,2,'Mesures contrôlées'),
        (2,1,'Payload analytique'),(1,2,'GET /stats (cache séparé)'),(2,1,'Collection + état + compteur'),(1,0,'KPI, graphiques et CSV')])
    sequence('sequence_index',['Admin local','FastAPI','IndexingService','ChromaDB'],[
        (0,1,'POST /index + secret local'),(1,2,'Après contrôles administratifs'),(2,3,'Inspecter état / inventaire'),
        (3,2,'Collection existante complète'),(2,3,'Vérifier textes, métadonnées, vecteurs'),(2,1,'Succès sans upsert si conforme'),(1,0,'200 vérifié ; sinon refus explicite')])
    fig,ax=plt.subplots(figsize=(9,5.5));ax.set(xlim=(0,10),ylim=(0,6));ax.axis('off')
    box(ax,1.4,3,'Utilisateur\nlocal',2.1,1);box(ax,8.6,1,'Administrateur\nlocal',2.1,1)
    uses=[('Poser une question',5,5),('Lire réponse / sources',5,3.8),('Explorer / filtrer les analyses',5,2.6),('Télécharger les CSV',5,1.4),('Indexer explicitement',8.1,4.9)]
    for t,x,y in uses:
        ax.add_patch(Ellipse((x,y),3.4,.85,facecolor=GRAY,edgecolor=BLUE));ax.text(x,y,t,ha='center',va='center',fontsize=10)
    for _,x,y in uses[:4]:ax.plot([2.4,x-1.7],[3,y],color=BLUE,lw=.9)
    ax.plot([8.6,8.1],[1.5,4.45],color=BLUE,lw=.9);save(fig,'cas_utilisation')
    fig,ax=plt.subplots(figsize=(9,6.5));ax.set(xlim=(0,10),ylim=(0,7));ax.axis('off')
    classes=[(2.4,6,'DocumentProcessor\nprocess_document()\nsave_json()'),(7.6,6,'VectorizationPipeline\nprocess_all()\nsave_embeddings()'),
             (2.4,3.7,'IndexingService\nindex_documents()\nverify_index()'),(7.6,3.7,'SearchService\nsemantic_search()\nrag_candidates()'),
             (2.4,1.3,'RAGService\nanswer_question()\nvalidate_citations()'),(7.6,1.3,'ContextBuilder / OllamaClient\nbuild_context() / generate()')]
    for x,y,t in classes:box(ax,x,y,t,4.1,1.5)
    arrow(ax,(4.5,6),(5.5,6));arrow(ax,(7.6,5.2),(7.6,4.5));arrow(ax,(2.4,5.2),(2.4,4.5));arrow(ax,(4.5,3.7),(5.5,3.7));arrow(ax,(7.6,2.9),(2.4,2.1));arrow(ax,(4.5,1.3),(5.5,1.3));save(fig,'classes')
    fig,ax=plt.subplots(figsize=(9,3));ax.set(xlim=(0,1000),ylim=(0,4));ax.axis('off')
    for i,(a,b) in enumerate([(0,500),(400,900)]):
        ax.broken_barh([(a,b-a)],(2.5-i, .65),facecolors=BLUE if i==0 else '#5A8EBA')
        ax.text((a+b)/2,2.83-i,f'Chunk {i+1} : [{a}, {b}[',color='white',ha='center',va='center',fontsize=12)
    ax.axvspan(400,500,ymin=.25,ymax=.95,color='#DFA74D',alpha=.25)
    ax.text(500,.5,'Chevauchement de 100 caractères — illustration des positions, pas un nouveau découpage',ha='center',fontsize=11)
    save(fig,'chunking')
    facts=json.loads((ROOT/'reports/final_report_20261128/verified_facts.json').read_text())
    fig,ax=plt.subplots(figsize=(8,3.6));labels=['PDF','HTML','DOCX','TXT'];vals=[facts['formats'][k] for k in labels]
    bars=ax.bar(labels,vals,color=[BLUE,'#397B82','#6D6D8B','#778593']);ax.bar_label(bars);ax.set_ylabel('Documents');ax.set_ylim(0,14);ax.spines[['top','right']].set_visible(False);save(fig,'formats')
    fig,ax=plt.subplots(figsize=(8,3.6));bars=ax.bar(['300 / 60','500 / 100','800 / 160'],[4526,2768,1672],color=[BLUE,'#397B82','#778593']);ax.bar_label(bars);ax.set_ylabel('Chunks existants');ax.set_ylim(0,5200);ax.spines[['top','right']].set_visible(False);save(fig,'configurations')
    fig,ax=plt.subplots(figsize=(8,4));labels=['Satisfaisantes','Partielles','Inadéquates','Refus documentaires'];x=range(4)
    a=ax.bar([v-.18 for v in x],[3,6,5,2],width=.36,label='Avant',color='#8493A5');b=ax.bar([v+.18 for v in x],[13,3,0,0],width=.36,label='Après',color=BLUE)
    ax.bar_label(a);ax.bar_label(b);ax.set_xticks(list(x),labels,fontsize=10);ax.set_ylabel('Questions documentaires (n = 16)');ax.set_ylim(0,15);ax.legend();ax.spines[['top','right']].set_visible(False);save(fig,'qualite_rag')
    fig,ax=plt.subplots(figsize=(8,3.8));v=[facts['stages'][f'test_step{i}'] for i in range(2,9)];bars=ax.bar([str(i) for i in range(2,9)],v,color=BLUE);ax.bar_label(bars);ax.set_xlabel('Étape');ax.set_ylabel('Tests réussis — campagne du 26 novembre');ax.set_ylim(0,max(v)+12);ax.spines[['top','right']].set_visible(False);save(fig,'tests')
    shots={
        'accueil':'docs/ui_ux_assets/01_assistant_accueil.png', 'conversation':'docs/ui_ux_assets/03_reponse_citations.png',
        'source_pdf':'docs/ui_ux_assets/04_source_pdf_ouverte.png','mobile':'docs/ui_ux_assets/responsive_375x812.png',
        'dashboard':'docs/kpi_vectors_assets/vecteurs_indexes_corrige.png','passages':'docs/ui_ux_assets/08_passages.png',
        'mots_cles':'docs/ui_ux_assets/09_mots_cles.png','comparaison':'docs/ui_ux_assets/10_comparaison.png',
        'exports':'docs/ui_ux_assets/11_exports_csv.png','filtres':'docs/ui_ux_assets/12_filtre_conserve.png',
        'swagger':'docs/report_assets/screenshots/swagger.png'}
    sources={}
    for name,source in shots.items():
        shutil.copyfile(ROOT/source,ASSETS/f'{name}.png');sources[name]=source
    (ASSETS/'sources_captures.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')


if __name__=='__main__':make_assets()
