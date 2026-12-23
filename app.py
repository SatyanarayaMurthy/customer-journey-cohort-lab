import json
from pathlib import Path
import pandas as pd,streamlit as st
st.set_page_config(page_title='Journey analytics',layout='wide')
st.title('Customer journey analytics')
p=Path('output/report.json')
if not p.exists():p=Path('reports/report.json')
if not p.exists():st.error('Run python pipeline.py first.');st.stop()
r=json.loads(p.read_text());st.info(r['source'])
st.caption('Purchase requires strictly ordered preceding stages in the same observed session. Checkout is only shown when the source records it.')
segment=st.selectbox('Segment',['All','Device','Traffic source'])
row=r['funnel']
if segment!='All':
 field='device' if segment=='Device' else 'source';t=r['device' if field=='device' else 'traffic']; choice=st.selectbox(field,[x[field] for x in t]);row=next(x for x in t if x[field]==choice)
for col,k in zip(st.columns(len(r['stages'])+1),['sessions']+r['stages']):col.metric(k.title(),f'{row[k]:,}')
a,b,c=st.tabs(['Ordered funnel','Weekly retention','Statistical comparison'])
with a:
 t=pd.DataFrame({'stage':r['stages'],'sessions':[row[k] for k in r['stages']]});t['from_previous']=t.sessions/t.sessions.shift().replace(0,float('nan'));st.bar_chart(t.set_index('stage').sessions);st.dataframe(t,width='stretch')
with b:
 t=pd.DataFrame(r['cohorts'])
 if t.empty:st.info('Not enough complete weeks.')
 else:st.dataframe(t.pivot(index='cohort',columns='age',values='retention').style.format('{:.1%}',na_rep='—').background_gradient(cmap='Blues',vmin=0,vmax=1),width='stretch')
 st.caption('First observed week, not lifetime first visit. Partial last week excluded; unavailable future cells blank.')
with c:
 st.write('Device comparison (observational, not a randomized experiment)');st.json(r['device_comparison']) if r['device_comparison'] else st.info('Device labels unavailable.')
 st.write('Separate ad versus PSA experiment dataset; allocation design must be verified.');st.json(r['experiment']) if r['experiment'] else st.info('No experiment dataset supplied.')
st.download_button('Export evidence',json.dumps(r,indent=2),'journey-report.json')
