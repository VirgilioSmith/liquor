"""Aggregate analytical dataset. No clients, credentials, employees, payment refs or raw ticket IDs."""
import os,json,datetime as dt,decimal
from pathlib import Path
from collections import defaultdict
import fdb
def num(v):
    return float(v or 0)
def day(v):return v.isoformat()[:10] if v else None
def flag(v):return str(v or '').strip().lower() in ('t','s','y','1','true')
BANDS=(0,100,200,300,500,1000,2000,5000)  # lower bound of each ticket amount range
def amount_bands(rows):
    out={}
    for d,total,gain,units in rows:
        total=num(total);band=max((b for b in BANDS if total>=b),default=0)
        r=out.setdefault((day(d),band),{'date':day(d),'band':band,'sales':0,'income':0,'gain':0,'units':0})
        r['sales']+=1;r['income']+=total;r['gain']+=num(gain);r['units']+=num(units)
    return [out[k] for k in sorted(out)]
def q(c,sql):
    c.execute(sql);return c.fetchall()
def main():
    lib=os.environ['FIREBIRD_LIBRARY'];dll=os.add_dll_directory(str(Path(lib).parent)) if os.name=='nt' else None
    con=fdb.connect(database=os.environ['FIREBIRD_DSN'],user='SYSDBA',password='',charset='UTF8',fb_library_name=lib,no_db_triggers=True)
    try:
        tpb=fdb.TPB();tpb.access_mode=fdb.isc_tpb_read;tpb.isolation_level=fdb.isc_tpb_concurrency;con.begin(tpb=tpb);c=con.cursor()
        departments={int(i):str(n or 'Sin categoría').strip() for i,n in q(c,'SELECT ID,NOMBRE FROM DEPARTAMENTOS')}
        products={}
        for i,code,name,dept,cost,price,minimum,maximum,track,deleted in q(c,'SELECT ID,CODIGO,DESCRIPCION,DEPT,PCOSTO,PVENTA,DINVMINIMO,DINVMAXIMO,USA_INVENTARIO,ELIMINADO_EN FROM PRODUCTOS'):
            products[int(i)]={'id':int(i),'code':str(code or '').strip(),'name':str(name or '').strip(),'category':departments.get(dept,'Sin categoría'),'cost':num(cost),'price':num(price),'min':num(minimum),'max':num(maximum),'tracked':flag(track),'active':deleted is None,'stock':0}
        for i,qty in q(c,'SELECT PRODUCTO_ID,SUM(CANTIDAD_ACTUAL) FROM INVENTARIO_BALANCES GROUP BY PRODUCTO_ID'):
            if i in products:products[i]['stock']=num(qty)
        product_by_code={p['code']:p for p in products.values()}
        daily={}
        def blank(d):return {'date':d,'income':0,'gain':0,'cost':0,'sales':0,'units':0,'returns':0,'tax':0,'source':'ticket','ticket_income':0,'ticket_gain':0,'ticket_sales':0}
        for row in q(c,"SELECT CAST(VENDIDO_EN AS DATE),SUM(TOTAL),SUM(GANANCIA),COUNT(*),SUM(TOTAL_DEVUELTO),SUM(IMPUESTOS),SUM(SUBTOTAL),SUM(NUMERO_ARTICULOS) FROM VENTATICKETS WHERE VENDIDO_EN IS NOT NULL AND ESTA_ABIERTO='f' AND ESTA_CANCELADO='f' AND ACTIVO='t' GROUP BY CAST(VENDIDO_EN AS DATE)"):
            d,total,gain,sales,refund,tax,subtotal,units=row;d=day(d);r=daily.setdefault(d,blank(d))
            r.update(ticket_income=num(total),ticket_gain=num(gain),ticket_sales=int(sales),income=num(total),gain=num(gain),sales=int(sales),returns=num(refund),tax=num(tax),units=num(units))
        # Daily close is the official executive source when present; tickets are a reconciliation reference.
        for d,total,gain,sales,r1,r2,r3,r4,cashin,cashout,fees in q(c,"SELECT CAST(DIA AS DATE),SUM(ACUMULADO_VENTAS),SUM(ACUMULADO_GANANCIA),SUM(NUMERO_VENTAS),SUM(DEVOLUCIONES_VENTAS_EFECTIVO),SUM(DEVOLUCIONES_VENTAS_TARJETA),SUM(DEVOLUCIONES_VENTAS_CREDITO),SUM(DEVOLUCIONES_VENTAS_VALES),SUM(ACUMULADO_ENTRADAS),SUM(ACUMULADO_SALIDAS),SUM(COMISIONES_TARJETA) FROM CORTE_OPERACIONES WHERE DIA IS NOT NULL GROUP BY CAST(DIA AS DATE)"):
            d=day(d);r=daily.setdefault(d,blank(d));r.update(income=num(total),gain=num(gain),sales=int(sales or 0),returns=sum(map(num,(r1,r2,r3,r4))),cash_in=num(cashin) if cashin is not None else None,cash_out=num(cashout) if cashout is not None else None,card_fees=num(fees) if fees is not None else None,source='close')
        for r in daily.values():r['cost']=r['income']-r['gain']
        # Product detail on valid sales; no ticket identifiers published.
        line=[]
        for d,code,name,dept,qty,refund,amount,gain in q(c,"SELECT CAST(T.VENDIDO_EN AS DATE),A.PRODUCTO_CODIGO,A.PRODUCTO_NOMBRE,A.DEPARTAMENTO_ID,SUM(CAST(A.CANTIDAD AS DOUBLE PRECISION)),SUM(CAST(A.CANTIDAD_DEVUELTA AS DOUBLE PRECISION)),SUM(A.TOTAL_ARTICULO),SUM(CAST(A.GANANCIA AS DOUBLE PRECISION)*CAST(A.CANTIDAD AS DOUBLE PRECISION)) FROM VENTATICKETS_ARTICULOS A JOIN VENTATICKETS T ON T.ID=A.TICKET_ID WHERE T.VENDIDO_EN IS NOT NULL AND T.ESTA_ABIERTO='f' AND T.ESTA_CANCELADO='f' AND T.ACTIVO='t' GROUP BY CAST(T.VENDIDO_EN AS DATE),A.PRODUCTO_CODIGO,A.PRODUCTO_NOMBRE,A.DEPARTAMENTO_ID"):
            code=str(code or '').strip();p=product_by_code.get(code);line.append({'date':day(d),'code':code,'name':p['name'] if p else str(name or 'Sin descripción').strip(),'category':departments.get(dept,p['category'] if p else 'Sin categoría'),'units':num(qty)-num(refund),'income':num(amount),'gain':num(gain)})
        units=defaultdict(float)
        for r in line:units[r['date']]+=r['units']
        for d,r in daily.items():
            if d in units:r['units']=units[d]
        # One row per valid ticket with its units, then grouped by hour and by amount. Ticket IDs are not published.
        tickets=q(c,"SELECT CAST(T.VENDIDO_EN AS DATE),EXTRACT(HOUR FROM T.VENDIDO_EN),T.TOTAL,T.GANANCIA,COALESCE(U.UNITS,0),COALESCE(B.UNITS,0),COALESCE(B.INCOME,0) FROM VENTATICKETS T LEFT JOIN (SELECT A.TICKET_ID,SUM(CAST(A.CANTIDAD AS DOUBLE PRECISION)-COALESCE(CAST(A.CANTIDAD_DEVUELTA AS DOUBLE PRECISION),0)) AS UNITS,SUM(A.TOTAL_ARTICULO) AS INCOME FROM VENTATICKETS_ARTICULOS A JOIN DEPARTAMENTOS D ON D.ID=A.DEPARTAMENTO_ID WHERE UPPER(D.NOMBRE) STARTING WITH 'CERVEZA' GROUP BY A.TICKET_ID) B ON B.TICKET_ID=T.ID LEFT JOIN (SELECT TICKET_ID,SUM(CAST(CANTIDAD AS DOUBLE PRECISION)-COALESCE(CAST(CANTIDAD_DEVUELTA AS DOUBLE PRECISION),0)) AS UNITS FROM VENTATICKETS_ARTICULOS GROUP BY TICKET_ID) U ON U.TICKET_ID=T.ID WHERE T.VENDIDO_EN IS NOT NULL AND T.ESTA_ABIERTO='f' AND T.ESTA_CANCELADO='f' AND T.ACTIVO='t'")
        by_hour={}
        for d,h,total,gain,qty,beer,beer_income in tickets:
            r=by_hour.setdefault((day(d),int(h)),{'date':day(d),'hour':int(h),'sales':0,'income':0,'gain':0,'units':0,'beer_units':0,'beer_income':0})
            r['sales']+=1;r['income']+=num(total);r['gain']+=num(gain);r['units']+=num(qty);r['beer_units']+=num(beer);r['beer_income']+=num(beer_income)
        hours=[by_hour[k] for k in sorted(by_hour)]
        bands=amount_bands([(d,total,gain,qty) for d,h,total,gain,qty,beer,beer_income in tickets])
        moves=[]
        for d,n,qty_in,qty_out,received in q(c,"SELECT CAST(CUANDO_FUE AS DATE),COUNT(*),SUM(CASE WHEN CANTIDAD>0 THEN CANTIDAD ELSE 0 END),SUM(CASE WHEN CANTIDAD<0 THEN -CANTIDAD ELSE 0 END),SUM(CASE WHEN RECIBO_INVENTARIO_ID IS NOT NULL THEN 1 ELSE 0 END) FROM INVENTARIO_HISTORIAL WHERE CUANDO_FUE IS NOT NULL GROUP BY CAST(CUANDO_FUE AS DATE)"):
            moves.append({'date':day(d),'count':int(n),'in':num(qty_in),'out':num(qty_out),'receipts':int(received or 0)})
        last=q(c,"SELECT MAX(VENDIDO_EN) FROM VENTATICKETS WHERE VENDIDO_EN IS NOT NULL AND ESTA_ABIERTO='f' AND ESTA_CANCELADO='f' AND ACTIVO='t'")[0][0]
        dates=sorted(daily)
        # Retain full dates, including historical source anomalies; report them, don't fabricate corrections.
        result={'format':'liquor-analytics-v1','generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'cutoff':last.isoformat() if last else None,'coverage':{'first':dates[0] if dates else None,'last':dates[-1] if dates else None},'daily':[daily[d] for d in dates],'detail':line,'hours':hours,'bands':bands,'inventory':list(products.values()),'moves':moves,'definitions':{'income':'Cierre diario (ACUMULADO_VENTAS); ticket válido si no hay cierre','gain':'Ganancia registrada en cierre o ticket','cost':'Ingreso menos ganancia registrada; costo estimado por diferencia, no costo contable independiente','sales':'Número de ventas del cierre o tickets válidos','units':'Cantidad de detalle menos cantidad devuelta, por fecha de venta','detail':'Importe de línea y ganancia por unidad multiplicada por la cantidad, sin reasignar devoluciones posteriores','inventory':'Existencias actuales por producto sumadas de INVENTARIO_BALANCES; costo vigente de PRODUCTOS','returns':'Devoluciones reportadas por el cierre; si falta cierre, TOTAL_DEVUELTO del ticket'}}
        out=Path('data/analytics.json');out.parent.mkdir(exist_ok=True)
        temp=out.with_suffix('.tmp');temp.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8');temp.replace(out)
        summary={'format':'liquor-analytics-summary-v1','cutoff':result['cutoff'],'coverage':result['coverage'],'days':len(daily),'product_day_buckets':len(line),'products':len(products),'inventory_total':sum(p['stock'] for p in products.values()),'recent_days':[daily[d] for d in dates[-7:]]}
        Path('data/analytics-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
        print(f'Analytics generated: {len(dates)} daily buckets, {len(line)} product/day buckets, {len(products)} products.')
    finally:con.rollback();con.close()
if __name__=='__main__':main()
