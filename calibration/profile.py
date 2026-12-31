"""Diagnostic aggregate profile; no customer, employee, credentials or row-level records."""
import os, json, datetime, decimal
from pathlib import Path
import fdb
def norm(v):
    if isinstance(v,(datetime.date,datetime.datetime)): return v.isoformat()
    if isinstance(v,decimal.Decimal): return str(v)
    return v
def query(cur,sql):
    cur.execute(sql)
    return [list(map(norm,r)) for r in cur.fetchall()]
def main():
    lib=os.environ['FIREBIRD_LIBRARY']
    dll=os.add_dll_directory(str(Path(lib).parent)) if os.name=='nt' else None
    con=fdb.connect(database=os.environ['FIREBIRD_DSN'],user='SYSDBA',password='',charset='UTF8',fb_library_name=lib,no_db_triggers=True)
    try:
        tpb=fdb.TPB();tpb.access_mode=fdb.isc_tpb_read;tpb.isolation_level=fdb.isc_tpb_concurrency;con.begin(tpb=tpb);c=con.cursor()
        out={}
        out['ticket_status']=query(c,"SELECT ESTA_ABIERTO,ESTA_CANCELADO,ACTIVO,MONEDA,COUNT(*),COUNT(PAGADO_EN),COUNT(VENDIDO_EN),SUM(CAST(TOTAL AS DOUBLE PRECISION)),SUM(CAST(TOTAL_DEVUELTO AS DOUBLE PRECISION)),SUM(CAST(GANANCIA AS DOUBLE PRECISION)),MIN(VENDIDO_EN),MAX(VENDIDO_EN) FROM VENTATICKETS GROUP BY ESTA_ABIERTO,ESTA_CANCELADO,ACTIVO,MONEDA")
        out['ticket_daily']=query(c,"SELECT FIRST 40 CAST(VENDIDO_EN AS DATE),COUNT(*),SUM(CAST(TOTAL AS DOUBLE PRECISION)),SUM(CAST(TOTAL_DEVUELTO AS DOUBLE PRECISION)),SUM(CAST(GANANCIA AS DOUBLE PRECISION)),SUM(CAST(SUBTOTAL AS DOUBLE PRECISION)),SUM(CAST(IMPUESTOS AS DOUBLE PRECISION)),SUM(NUMERO_ARTICULOS) FROM VENTATICKETS WHERE VENDIDO_EN IS NOT NULL AND ESTA_CANCELADO='f' AND ESTA_ABIERTO='f' GROUP BY CAST(VENDIDO_EN AS DATE) ORDER BY CAST(VENDIDO_EN AS DATE) DESC")
        out['cut_daily']=query(c,"SELECT FIRST 40 CAST(DIA AS DATE),SUM(ACUMULADO_VENTAS),SUM(ACUMULADO_GANANCIA),SUM(NUMERO_VENTAS),SUM(DEVOLUCIONES_VENTAS_EFECTIVO),SUM(DEVOLUCIONES_VENTAS_TARJETA),SUM(DEVOLUCIONES_VENTAS_CREDITO),SUM(DEVOLUCIONES_VENTAS_VALES) FROM CORTE_OPERACIONES GROUP BY CAST(DIA AS DATE) ORDER BY CAST(DIA AS DATE) DESC")
        out['turn_daily']=query(c,"SELECT FIRST 40 CAST(INICIO_EN AS DATE),SUM(ACUMULADO_VENTAS),SUM(ACUMULADO_GANANCIA),SUM(NUMERO_VENTAS) FROM TURNOS GROUP BY CAST(INICIO_EN AS DATE) ORDER BY CAST(INICIO_EN AS DATE) DESC")
        out['amount_ranges']=query(c,"SELECT COUNT(*),MIN(TOTAL),MAX(TOTAL),MIN(GANANCIA),MAX(GANANCIA),MIN(TIPO_DE_CAMBIO),MAX(TIPO_DE_CAMBIO) FROM VENTATICKETS")
        out['line_ranges']=query(c,"SELECT COUNT(*),MIN(PRECIO_USADO),MAX(PRECIO_USADO),MIN(PRECIO_FINAL),MAX(PRECIO_FINAL),MIN(TOTAL_ARTICULO),MAX(TOTAL_ARTICULO),SUM(CAST(CANTIDAD AS DOUBLE PRECISION)),SUM(CAST(CANTIDAD_DEVUELTA AS DOUBLE PRECISION)) FROM VENTATICKETS_ARTICULOS")
        out['product_ranges']=query(c,"SELECT COUNT(*),MIN(PCOSTO),MAX(PCOSTO),MIN(PVENTA),MAX(PVENTA),MIN(PFINAL),MAX(PFINAL),COUNT(ELIMINADO_EN),SUM(DINVENTARIO) FROM PRODUCTOS")
        out['inventory_balances']=query(c,"SELECT COUNT(*),COUNT(DISTINCT PRODUCTO_ID),SUM(CANTIDAD_ACTUAL) FROM INVENTARIO_BALANCES")
        out['inventory_moves']=query(c,"SELECT COUNT(*),MIN(CUANDO_FUE),MAX(CUANDO_FUE),SUM(CANTIDAD) FROM INVENTARIO_HISTORIAL")
        out['line_parent_control']=query(c,"SELECT COUNT(*),SUM(CAST(A.TOTAL_ARTICULO AS DOUBLE PRECISION)),SUM(CAST(A.GANANCIA AS DOUBLE PRECISION)),SUM(CAST(A.CANTIDAD AS DOUBLE PRECISION)),SUM(CAST(A.CANTIDAD_DEVUELTA AS DOUBLE PRECISION)) FROM VENTATICKETS_ARTICULOS A JOIN VENTATICKETS T ON T.ID=A.TICKET_ID WHERE T.VENDIDO_EN IS NOT NULL AND T.ESTA_CANCELADO='f' AND T.ESTA_ABIERTO='f'")
        Path('data').mkdir(exist_ok=True)
        Path('data/profile.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
        print('Aggregate calibration prepared.')
    finally:con.rollback();con.close()
if __name__=='__main__':main()
