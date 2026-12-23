"""Chronological funnels, right-censored cohorts and explicitly separate inference."""
import argparse,json,math
from pathlib import Path
import duckdb,pandas as pd,numpy as np
from scipy.stats import norm,chi2_contingency
ROOT=Path(__file__).resolve().parent
def demo():
 rng=np.random.default_rng(45);rows=[]
 for i in range(450):
  u=f'U{i%240}';t=pd.Timestamp('2024-01-01',tz='UTC')+pd.Timedelta(days=i//10,hours=i%10)
  for j,event in enumerate(['view','cart','checkout','purchase']):
   if j and rng.random()>.7:break
   rows.append((u,t+pd.Timedelta(minutes=j),event,'mobile' if i%2 else 'desktop','organic' if i%3 else 'direct',str(i)))
 return pd.DataFrame(rows,columns=['user_id','ts','event','device','source','session_id'])
def normalize(path,kind):
 if kind=='retailrocket':
  d=pd.read_csv(path,usecols=['timestamp','visitorid','event'])
  d=pd.DataFrame(dict(user_id=d.visitorid.astype(str),ts=pd.to_datetime(d.timestamp,unit='ms',utc=True,errors='raise'),event=d.event.map({'view':'view','addtocart':'cart','transaction':'purchase'}),device='unknown',source='unknown',session_id=''))
 else:
  x=pd.read_csv(path,dtype={'user_id':str,'session_id':str});need={'timestamp','user_id','event_name','device','source','session_id'}
  if not need<=set(x):raise ValueError('GA4 export missing required columns')
  d=pd.DataFrame(dict(user_id=x.user_id,ts=pd.to_datetime(x.timestamp,utc=True,errors='raise',format='mixed'),event=x.event_name.map({'view_item':'view','add_to_cart':'cart','begin_checkout':'checkout','purchase':'purchase','session_start':'other','page_view':'other'}),device=x.device.fillna('unknown'),source=x.source.fillna('unknown'),session_id=x.session_id.fillna('')))
 if d.user_id.isna().any() or d.ts.isna().any() or d.event.isna().any():raise ValueError('Missing user, time or unsupported event')
 return d
def inference(a,b):
 # two independent groups; Wilson intervals plus two-sided pooled z-test
 def score(x):
  k,n=x;p=k/n;z=norm.ppf(.975);center=(p+z*z/(2*n))/(1+z*z/n);radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
  return p,center-radius,center+radius
 if min(a[1],b[1])<=0:return None
 p,l1,u1=score(a);q,l2,u2=score(b);pooled=(a[0]+b[0])/(a[1]+b[1]);se=math.sqrt(pooled*(1-pooled)*(1/a[1]+1/b[1]));diff=p-q
 # Newcombe hybrid score interval for difference
 return {'a_n':int(a[1]),'b_n':int(b[1]),'a_rate':float(p),'b_rate':float(q),'difference':float(diff),'ci_low':float(diff-math.sqrt((p-l1)**2+(u2-q)**2)),'ci_high':float(diff+math.sqrt((u1-p)**2+(q-l2)**2)),'p_value':float(2*norm.sf(abs(diff)/se)) if se else 1.0}
def analyze(d,has_checkout,source,experiment=None):
 if d.empty:raise ValueError('No events')
 if d[['user_id','ts','event']].isna().any().any():raise ValueError('Invalid events')
 con=duckdb.connect();con.register('incoming',d)
 # Use supplied session identifiers only if all nonempty; otherwise build deterministic inactivity sessions.
 if (d.session_id!='').all():
  con.execute("""create table events as select *, user_id||':'||session_id session_key from incoming""")
 else:
  con.execute("""create table events as with t as (select *,lag(ts) over(partition by user_id order by ts,event) prev from incoming),
  marks as (select *,case when prev is null or ts-prev>interval '30 minutes' then 1 else 0 end new_session from t)
  select *,user_id||':'||cast(sum(new_session) over(partition by user_id order by ts,event rows unbounded preceding) as varchar) session_key from marks""")
 con.execute("""create table sessions as select session_key,any_value(user_id) user_id,arg_min(device,ts) device,arg_min(source,ts) source,min(ts) started from events group by session_key""")
 query=(ROOT/'sql/session_funnel.sql').read_text().replace('$previous','checkouts' if has_checkout else 'carts').replace('$time','t_checkout' if has_checkout else 't_cart')
 con.execute('create table funnel as '+query)
 stages=['view','cart']+(['checkout'] if has_checkout else [])+['purchase'];cols=','.join(f'count(t_{s}) {s}' for s in stages)
 def aggregate(group=None):
  q=f'select '+(f'{group},' if group else '')+f'count(*) sessions,{cols} from funnel'+(f' group by {group} order by {group}' if group else '')
  return con.execute(q).fetchdf().to_dict('records')
 overall=aggregate()[0];assert all(overall[a]>=overall[b] for a,b in zip(stages,stages[1:]))
 # Exclude first observed partial calendar week only as noted; right-censor current partial trailing week.
 cohort=con.execute("""with weeks as (select distinct user_id,cast(date_trunc('week',ts) as date) event_week from events),
 firsts as (select user_id,min(event_week) cohort from weeks group by 1),
 sizes as (select cohort,count(*) cohort_size from firsts group by 1),
 visits as (select cohort,cast(date_diff('week',cohort,event_week) as int) age,count(*) active from weeks join firsts using(user_id) group by 1,2)
 select v.cohort::varchar cohort,age,active,cohort_size,active::double/cohort_size retention
 from visits v join sizes s using(cohort) order by 1,2""").fetchdf()
 end=pd.Timestamp(d.ts.max()).tz_convert('UTC').tz_localize(None).normalize()
 first=pd.Timestamp(d.ts.min()).tz_convert('UTC').tz_localize(None).normalize()
 last_full=(end-pd.Timedelta(days=end.weekday()+7)).normalize()
 cohorts=[]
 for c,g in cohort.groupby('cohort'):
  start=pd.Timestamp(c);size=int(g.cohort_size.iloc[0]);observed=dict(zip(g.age,g.active))
  for age in range(max(0,(last_full-start).days//7)+1):
   if start+pd.Timedelta(weeks=age)>last_full:continue
   cohorts.append(dict(cohort=c,age=age,active=int(observed.get(age,0)),size=size,retention=float(observed.get(age,0)/size),partial_first_week=start<first))
 events=int(con.execute('select count(*) from events').fetchone()[0]);users=int(con.execute('select count(distinct user_id) from events').fetchone()[0])
 # device comparison on one first observed device per user for independence, not randomized.
 counts=con.execute("""with u as (select user_id,arg_min(device,started) device,max(case when t_purchase is not null then 1 else 0 end) converted from funnel group by 1)
 select device,sum(converted)::bigint k,count(*) n from u where device in ('mobile','desktop') group by 1""").fetchdf();groups={row.device:(int(row.k),int(row.n)) for row in counts.itertuples()}
 comparison=inference(groups['mobile'],groups['desktop']) if set(groups)=={'mobile','desktop'} else None
 devices=aggregate("device"); sources=aggregate("source");con.close()
 exp=None
 if experiment is not None:
  x=pd.read_csv(experiment);need={'user id','test group','converted'}
  if not need<=set(x) or x['user id'].isna().any() or x['user id'].duplicated().any() or set(x['test group'])!={'ad','psa'} or not x.converted.isin([True,False,0,1]).all():raise ValueError('Invalid experiment; one row per user, ad / psa, Boolean converted')
  g=x.groupby('test group').converted.agg(['sum','count']);exp=inference(tuple(g.loc['ad']),tuple(g.loc['psa']))
 return {'source':source,'events':events,'users':users,'stages':stages,'funnel':overall,'device':devices,'traffic':sources,'cohorts':cohorts,'device_comparison':comparison,'experiment':exp}
# wrapper stores segmentation using separate connection logic above; no event data is exported.
def run(d,kind,source,experiment=None):
 return analyze(d,kind!='retailrocket',source,experiment)
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path);p.add_argument('--kind',choices=['ga4','retailrocket'],default='ga4');p.add_argument('--experiment',type=Path);p.add_argument('--out',type=Path,default=Path('output'));a=p.parse_args()
 r=run(normalize(a.input,a.kind) if a.input else demo(),a.kind if a.input else 'ga4',f'Real {a.kind} export' if a.input else 'Synthetic demonstration',a.experiment)
 a.out.mkdir(parents=True,exist_ok=True);(a.out/'report.json').write_text(json.dumps(r,indent=2,allow_nan=False));pd.DataFrame(r['cohorts']).to_csv(a.out/'cohorts.csv',index=False);print(r['funnel'])
if __name__=='__main__':main()
