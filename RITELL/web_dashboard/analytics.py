"""Read-only analytics; no database writes. Uses the existing loader's data contract."""
from __future__ import annotations
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

CATEGORIES = {'Clothing':'Pakaian','Electronics':'Elektronik','Furniture':'Furnitur','Groceries':'Kebutuhan sehari-hari','Toys':'Mainan'}
DIMENSIONS = {'dim_date':('date_id',731),'dim_store':('store_id',5),'dim_product':('product_id',20),'dim_category':('category_id',5),'dim_region':('region_id',4),'dim_weather_condition':('weather_id',4),'dim_seasonality':('seasonality_id',4)}

def records(df):
    return json.loads(df.to_json(orient='records', date_format='iso', date_unit='s'))

def json_safe(value):
    return json.loads(json.dumps(value, default=str, allow_nan=False))

def grouped(df,key,metric,limit=None,ascending=False):
    if df.empty or key not in df or metric not in df: return []
    g=df.groupby(key,as_index=False)[metric].sum().sort_values(metric,ascending=ascending)
    if limit: g=g.head(limit)
    return records(g.rename(columns={key:'name',metric:'value'}))

URGENCY_LEVELS = ('Kritis', 'Rendah', 'Perlu perhatian', 'Cukup', 'Belum dapat dinilai')

def stock_urgency(days):
    # Presentation-only benchmark; not an ETL recommendation status.
    if pd.isna(days) or not math.isfinite(days) or days < 0:
        return 'Belum dapat dinilai'
    if days < 1: return 'Kritis'
    if days <= 3: return 'Rendah'
    if days < 9: return 'Perlu perhatian'
    return 'Cukup'

def analyze(data, params):
    raw=data['fact'].copy(); raw['date']=pd.to_datetime(raw['date'],errors='coerce',utc=True).dt.tz_localize(None)
    missing_date=int(raw.date.isna().sum()); fact=raw.dropna(subset=['date']).copy()
    if fact.empty: raise ValueError('Tidak ada tanggal yang valid pada data fakta.')
    inv=data['inventory'].copy(); rest=data['restock'].copy()
    first=fact.date.min().date().isoformat(); last=fact.date.max().date().isoformat()
    start=params.get('start') or first; end=params.get('end') or last
    try:
        a=pd.Timestamp(start); b=pd.Timestamp(end)
        if a.tz is not None or b.tz is not None or a>b or pd.isna(a) or pd.isna(b): raise ValueError()
        if a.date().isoformat()!=start or b.date().isoformat()!=end: raise ValueError()
        threshold=int(params.get('threshold',30)); assert 15<=threshold<=120
    except Exception as exc: raise ValueError('Periode atau batas stok berlebih tidak valid.') from exc
    stores=sorted(fact.store_id.astype(str).unique()); cats=sorted(fact.category.dropna().astype(str).unique())
    selected_stores=params.get('stores') or stores; selected_cats=params.get('categories') or cats
    if not set(selected_stores)<=set(stores) or not set(selected_cats)<=set(cats): raise ValueError('Filter toko atau kategori tidak valid.')
    def filt(frame):
        if frame.empty: return frame.copy()
        result=frame[frame.store_id.astype(str).isin(selected_stores)].copy()
        if 'category' in result: result=result[result.category.astype(str).isin(selected_cats)]
        return result
    f=filt(fact[fact.date.between(a,b+pd.Timedelta(days=1)-pd.Timedelta(microseconds=1))]); i=filt(inv)
    if not rest.empty and not inv.empty and 'category' in inv:
        rest=rest.drop(columns=['category'],errors='ignore').merge(inv[['store_id','product_id','category']].drop_duplicates(['store_id','product_id']),on=['store_id','product_id'],how='left',validate='one_to_one')
    r=filt(rest)
    if not r.empty:
        avg=pd.to_numeric(r.average_daily_sales,errors='coerce'); stock=pd.to_numeric(r.current_stock,errors='coerce')
        cover=stock.where(stock>=0)/avg.where((avg>0)&avg.map(math.isfinite))
        cover=cover.where(cover.map(math.isfinite))
        r['stock_cover_days']=cover.round(2)
        r['urgency']=cover.map(stock_urgency)
        over=r[(stock/avg.where(avg>0))>threshold]; rec=r[r.status.eq('RECOMMENDED')].sort_values('recommended_quantity',ascending=False)
    else: over=rec=r
    def total(frame,col): return float(frame[col].sum()) if not frame.empty and col in frame else 0
    def unique(frame,col): return int(frame[col].nunique()) if not frame.empty and col in frame else 0
    def cols(frame,names): return records(frame[[c for c in names if c in frame]]) if not frame.empty else []
    trend=f.groupby('date',as_index=False).units_sold.sum().sort_values('date')
    valid=f.dropna(subset=['demand_forecast']); forecast=valid.groupby('date',as_index=False).agg(actual_sales=('units_sold','sum'),demand_forecast=('demand_forecast','sum')).sort_values('date')
    sales=f.groupby('product_id',as_index=False).agg(units_sold=('units_sold','sum'),average_daily_sales=('units_sold','mean'),observation_days=('date','nunique')).sort_values('units_sold',ascending=False); sales['average_daily_sales']=sales.average_daily_sales.round(2)
    quality=[{'table':name,'expected':n,'actual':int(raw[key].nunique()),'status':'Sesuai' if raw[key].nunique()==n else 'Perlu cek'} for name,(key,n) in DIMENSIONS.items()]
    quality.append({'table':'fact_inventory_daily','expected':73100,'actual':len(raw),'status':'Sesuai' if len(raw)==73100 else 'Perlu cek'})
    inv_cols=['date','store_id','product_id','category','region','inventory_level','units_sold','units_ordered']
    rest_cols=['store_id','product_id','category','current_stock','average_daily_sales','stock_cover_days','urgency','recommended_quantity','status','calculation_method']
    etl=data.get('latest_etl') or {}; latest=data.get('latest_restock') or {}; analytics=data.get('latest_analytics') or {}
    # Only expose whitelisted log fields; error text may contain credentials.
    etl_keys=['batch_id','source_file','status','started_at','finished_at','duration_seconds','records_read','records_loaded','records_rejected']
    latest_date=pd.to_datetime(inv.date,errors='coerce',utc=True).max() if not inv.empty else pd.NaT
    return {'meta':{'min':first,'max':last,'start':start,'end':end,'stores':stores,'categories':cats,'categoryLabels':CATEGORIES,'snapshot':latest_date.date().isoformat() if pd.notna(latest_date) else None,'selectedStores':selected_stores,'selectedCategories':selected_cats,'threshold':threshold},
      'summary':{'products':unique(i,'product_id'),'stores':unique(i,'store_id'),'stock':total(i,'inventory_level'),'sold':total(f,'units_sold'),'recommended':len(rec),'pairs':len(r),'overstock':unique(over,'product_id'),'recommendedQty':total(r,'recommended_quantity'),'stockAvailable':not i.empty,'restockAvailable':not r.empty},
      'charts':{'trend':records(trend),'forecast':records(forecast),'stockCategory':grouped(i,'category','inventory_level'),'stockStore':grouped(i,'store_id','inventory_level'),'stockHigh':grouped(i,'product_id','inventory_level',10),'stockLow':grouped(i,'product_id','inventory_level',10,True),'salesHigh':grouped(f,'product_id','units_sold',10),'salesLow':grouped(f,'product_id','units_sold',10,True),'salesCategory':grouped(f,'category','units_sold'),'stockUrgency':[{'name':name,'value':int(r.urgency.eq(name).sum())} for name in URGENCY_LEVELS] if not r.empty else [],'restockStatus':records(r.groupby('status',as_index=False).size().rename(columns={'status':'name','size':'value'})) if not r.empty else []},
      'tables':{'inventory':cols(i.sort_values('inventory_level') if not i.empty else i,inv_cols),'sales':records(sales),'restock':cols(r.sort_values('recommended_quantity',ascending=False) if not r.empty else r,rest_cols),'priorities':cols(rec.head(10),rest_cols),'overstock':cols(over,rest_cols)},
      'quality':{'rows':len(raw),'duplicate':int(raw.duplicated(['date_id','store_id','product_id']).sum()),'missingDate':missing_date,'missingForecast':int(raw.demand_forecast.isna().sum()),'negativeForecast':int((raw.demand_forecast.dropna()<0).sum()),'dimensions':quality,'collections':data.get('collection_counts',{}),'etl':{k:etl.get(k) for k in etl_keys},'etlError':bool(etl.get('error_message')),'analytics':analytics.get('metrics',{}),'analyticsNotes':analytics.get('notes'),'restockBatch':{k:latest.get(k) for k in ('run_id','generated_at')}}}

def demo_data(root: Path):
    """Explicit local preview only. No connection or writes. Same source CSV & default formula."""
    folder=root/'data'; fact=pd.read_csv(folder/'cleaned/retail_inventory_cleaned.csv'); fact['date']=pd.to_datetime(fact.date)
    normalized=pd.read_csv(folder/'normalized/fact_inventory_daily.csv')
    fact['date_id']=fact.date.dt.strftime('%Y%m%d').astype(int)
    fact=fact.merge(normalized[['date_id','store_id','product_id','category_id','region_id','weather_id','seasonality_id']],on=['date_id','store_id','product_id'],how='left',validate='one_to_one')
    inv=fact.sort_values('date').groupby(['store_id','product_id'],as_index=False).tail(1).copy()
    cutoff=fact.date.max()-pd.Timedelta(days=29)
    avg=fact[fact.date>=cutoff].groupby(['store_id','product_id'],as_index=False).units_sold.mean().rename(columns={'units_sold':'average_daily_sales'})
    rest=inv[['store_id','product_id','inventory_level']].rename(columns={'inventory_level':'current_stock'}).merge(avg,on=['store_id','product_id'])
    rest['recommended_quantity']=(rest.average_daily_sales*9-rest.current_stock).map(lambda n:max(0,math.ceil(n)))
    rest['average_daily_sales']=rest.average_daily_sales.round(4); rest['status']=rest.recommended_quantity.map(lambda n:'RECOMMENDED' if n>0 else 'NORMAL'); rest['calculation_method']='Simulasi: rata-rata 30 hari × 9 − stok'
    return {'fact':fact,'inventory':inv,'restock':rest,'collection_counts':{},'latest_etl':{},'latest_restock':{},'latest_analytics':{}}
