"""Run from the existing project root: python -m web_dashboard.server"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
import json
from flask import Flask, request, jsonify, send_file, render_template
import plotly
from .analytics import analyze, demo_data, json_safe

ROOT=Path(__file__).resolve().parents[1]

def create_app(demo=False, loader=None):
    app=Flask(__name__); cache={}; lock=Lock(); ttl=300
    def load():
        if loader is not None: return loader()
        if demo: return demo_data(ROOT)
        from dashboard.data_loader import load_dashboard_data
        return load_dashboard_data()
    @app.get('/')
    def index(): return render_template('index.html')
    @app.get('/vendor/plotly.js')
    def charts(): return send_file(Path(plotly.__file__).parent/'package_data'/'plotly.min.js',mimetype='application/javascript',max_age=86400)
    @app.get('/api/dashboard')
    def dashboard():
        params={k:request.args.get(k) for k in ('start','end')}; params['threshold']=request.args.get('threshold','30'); params['stores']=request.args.getlist('store'); params['categories']=request.args.getlist('category')
        try:
            with lock:
                if not cache or monotonic()-cache['time']>=ttl or request.args.get('refresh')=='1':
                    loaded=load(); cache.update(data=loaded,time=monotonic(),stamp=datetime.now(timezone.utc).isoformat())
                data=cache['data']; stamp=cache['stamp']
        except Exception as exc:
            msg=str(exc).lower()
            if 'bad auth' in msg or 'authentication failed' in msg: message='MongoDB menolak autentikasi. Periksa MONGODB_URI pada .env yang sudah benar, lalu mulai ulang server.'
            elif 'server selection' in msg or 'timed out' in msg or 'timeout' in msg: message='Koneksi database melewati batas waktu. Periksa jaringan dan IP Access List MongoDB Atlas.'
            elif isinstance(exc,FileNotFoundError) or '.env' in msg: message='Konfigurasi .env belum tersedia atau belum lengkap di folder proyek utama.'
            else: message='Data belum dapat dibaca. Jalankan python test_connection.py dan periksa struktur tabel serta collection.'
            app.logger.warning('Data load failed: %s',type(exc).__name__)
            return jsonify(error=message,demo=demo),503
        try: result=analyze(data,params)
        except ValueError: return jsonify(error='Filter tidak valid atau data tidak memiliki tanggal valid.'),400
        except Exception as exc:
            app.logger.warning('Analysis failed: %s',type(exc).__name__)
            return jsonify(error='Data tidak sesuai dengan struktur dashboard. Periksa hasil ETL.'),500
        result['meta'].update(demo=demo,loadedAt=stamp,cacheSeconds=ttl)
        response=jsonify(json_safe(result)); response.headers['Cache-Control']='no-store'; return response
    return app

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--demo',action='store_true',help='Pratinjau lokal dengan CSV; tanpa database'); parser.add_argument('--port',type=int,default=5000); args=parser.parse_args()
    print('Mode pratinjau CSV (tanpa database)' if args.demo else 'Mode database online (read-only)')
    create_app(demo=args.demo).run(host='127.0.0.1',port=args.port,debug=False,threaded=True)
