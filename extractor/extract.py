"""Liquor phase 1. Authorized Firebird copy -> private JSON snapshot.
Never run against a live POS file. Default operation is schema only.
"""
import argparse
import datetime as dt
import decimal
import json
import os
from pathlib import Path

TABLES = """
SELECT TRIM(RDB$RELATION_NAME) FROM RDB$RELATIONS
WHERE COALESCE(RDB$SYSTEM_FLAG,0)=0 AND RDB$VIEW_BLR IS NULL
AND RDB$EXTERNAL_FILE IS NULL
ORDER BY RDB$RELATION_NAME
"""
COLUMNS = """
SELECT TRIM(r.RDB$FIELD_NAME), f.RDB$FIELD_TYPE, f.RDB$FIELD_SUB_TYPE,
 f.RDB$FIELD_SCALE, f.RDB$FIELD_LENGTH,
 COALESCE(r.RDB$NULL_FLAG,f.RDB$NULL_FLAG,0)
FROM RDB$RELATION_FIELDS r JOIN RDB$FIELDS f
 ON f.RDB$FIELD_NAME=r.RDB$FIELD_SOURCE
WHERE r.RDB$RELATION_NAME=? ORDER BY r.RDB$FIELD_POSITION
"""
PK = """
SELECT TRIM(s.RDB$FIELD_NAME)
FROM RDB$RELATION_CONSTRAINTS c JOIN RDB$INDEX_SEGMENTS s
ON s.RDB$INDEX_NAME=c.RDB$INDEX_NAME
WHERE c.RDB$CONSTRAINT_TYPE='PRIMARY KEY' AND c.RDB$RELATION_NAME=?
ORDER BY s.RDB$FIELD_POSITION
"""
FK = """
SELECT TRIM(s.RDB$FIELD_NAME),TRIM(p.RDB$RELATION_NAME),
TRIM(ps.RDB$FIELD_NAME),TRIM(c.RDB$CONSTRAINT_NAME)
FROM RDB$RELATION_CONSTRAINTS c
JOIN RDB$REF_CONSTRAINTS r ON r.RDB$CONSTRAINT_NAME=c.RDB$CONSTRAINT_NAME
JOIN RDB$RELATION_CONSTRAINTS p ON p.RDB$CONSTRAINT_NAME=r.RDB$CONST_NAME_UQ
JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME=c.RDB$INDEX_NAME
JOIN RDB$INDEX_SEGMENTS ps ON ps.RDB$INDEX_NAME=p.RDB$INDEX_NAME
AND ps.RDB$FIELD_POSITION=s.RDB$FIELD_POSITION
WHERE c.RDB$CONSTRAINT_TYPE='FOREIGN KEY' AND c.RDB$RELATION_NAME=?
ORDER BY c.RDB$CONSTRAINT_NAME,s.RDB$FIELD_POSITION
"""
TYPES={7:'SMALLINT',8:'INTEGER',10:'FLOAT',12:'DATE',13:'TIME',14:'CHAR',16:'BIGINT',23:'BOOLEAN',24:'DECFLOAT(16)',25:'DECFLOAT(34)',26:'INT128',27:'DOUBLE',28:'TIME WITH TIME ZONE',29:'TIMESTAMP WITH TIME ZONE',35:'TIMESTAMP',37:'VARCHAR',40:'CSTRING',261:'BLOB'}
def type_label(code, subtype, scale, length):
    if code in (7,8,16,26) and subtype in (1,2):
        return ('NUMERIC' if subtype==1 else 'DECIMAL')+f' (scale={-int(scale or 0)})'
    return TYPES.get(code,f'FIREBIRD_TYPE_{code}')+(f' ({length} bytes)' if code in (14,37) else '')
def ident(name):
    return '"'+name.replace('"','""')+'"'
def value(v):
    if v is None or isinstance(v,(str,int,bool)): return v
    if isinstance(v,float): return v if abs(v)!=float('inf') and v==v else str(v)
    if isinstance(v,(dt.date,dt.time,dt.datetime)): return v.isoformat()
    if isinstance(v,decimal.Decimal): return str(v)
    if isinstance(v,(bytes,bytearray,memoryview)): return {'binary_bytes':len(v),'omitted':True}
    if isinstance(v,(tuple,list)): return [value(i) for i in v]
    # Do not serialize arbitrary binary handles or secrets blindly.
    return {'omitted':True,'type':type(v).__name__}

def extract(cur, out, approved):
    cur.execute("SELECT COUNT(*) FROM RDB$RELATION_FIELDS WHERE RDB$RELATION_NAME='RDB$RELATIONS' AND RDB$FIELD_NAME='RDB$RELATION_TYPE'")
    has_relation_type=bool(cur.fetchone()[0])
    query=TABLES.replace('ORDER BY RDB$RELATION_NAME','AND COALESCE(RDB$RELATION_TYPE,0)=0 ORDER BY RDB$RELATION_NAME') if has_relation_type else TABLES
    cur.execute(query)
    names=[x[0] for x in cur.fetchall()]
    if not names: raise RuntimeError('No user tables found')
    unknown=set(approved)-set(names)
    if unknown: raise ValueError('Approved schema contains unknown tables')
    result={'format':'liquor-firebird-v1','source':'PDVDATA.fdb','generated_at':dt.datetime.now(dt.timezone.utc).isoformat(),'tables':[]}
    for name in names:
        cur.execute(COLUMNS,(name,)); raw=cur.fetchall()
        cur.execute(PK,(name,)); keys={r[0] for r in cur.fetchall()}
        cur.execute(FK,(name,)); relationships=[dict(zip(('column','target_table','target_column','constraint'),r)) for r in cur.fetchall()]
        columns=[{'name':n,'type':type_label(t,s,sc,l),'nullable':not bool(nn),'primary':n in keys} for n,t,s,sc,l,nn in raw]
        table={'name':name,'columns':columns,'relationships':relationships,'extracted':False,'rows':[]}
        if name in approved:
            allowed=approved[name]
            if not isinstance(allowed,list) or not allowed or len(set(allowed))!=len(allowed): raise ValueError('Each approved table requires explicit unique columns')
            known={c['name']:c for c in columns}
            if not set(allowed)<=set(known): raise ValueError('Unknown approved column')
            # Exclude BLOBs in v1; separately authorize BLOB extraction later.
            if any(t==261 and n in allowed for n,t,*_ in raw): raise ValueError('BLOB export requires separate review')
            cur.execute('SELECT '+','.join(map(ident,allowed))+' FROM '+ident(name))
            table['columns']=[known[k] for k in allowed]
            while True:
                batch=cur.fetchmany(1000)
                if not batch: break
                table['rows'].extend([value(v) for v in row] for row in batch)
            table['extracted']=True
            cur.execute('SELECT COUNT(*) FROM '+ident(name))
            if cur.fetchone()[0]!=len(table['rows']): raise RuntimeError('Row count mismatch')
        result['tables'].append(table)
    temp=out.with_suffix(out.suffix+'.tmp')
    temp.parent.mkdir(parents=True,exist_ok=True)
    with temp.open('w',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    temp.replace(out)
    return len(names)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--allowlist',type=Path,help='Private JSON mapping table -> authorized columns; omitted means schema only')
    args=parser.parse_args()
    approved=json.loads(args.allowlist.read_text(encoding='utf-8')) if args.allowlist else {}
    if not isinstance(approved,dict): raise ValueError('Invalid allowlist')
    dsn=os.environ['FIREBIRD_DSN']; user=os.environ['FIREBIRD_USER']; password=os.environ.get('FIREBIRD_PASSWORD',''); charset=os.environ.get('FIREBIRD_CHARSET','UTF8')
    driver=os.environ.get('FIREBIRD_DRIVER','modern')
    if driver=='modern':
        from firebird.driver import connect,tpb,Isolation,TraAccessMode
        with connect(dsn,user=user,password=password,charset=charset) as con:
            tx=con.transaction_manager(tpb(Isolation.SNAPSHOT,access_mode=TraAccessMode.READ))
            try: count=extract(tx.cursor(),args.output,approved)
            finally: tx.rollback()
    elif driver=='legacy':
        import fdb
        lib=os.environ.get('FIREBIRD_LIBRARY')
        if lib:
            if os.name=='nt':
                dll_dir=os.add_dll_directory(str(Path(lib).parent))
            con=fdb.connect(database=dsn,user=user,password=password,charset=charset,fb_library_name=lib,no_db_triggers=True)
        else:
            con=fdb.connect(dsn=dsn,user=user,password=password,charset=charset,no_db_triggers=True)
        try:
            ro=fdb.TPB()
            ro.access_mode=fdb.isc_tpb_read
            ro.isolation_level=fdb.isc_tpb_concurrency
            con.begin(tpb=ro)
            count=extract(con.cursor(),args.output,approved)
        finally:
            con.rollback();con.close()
    else: raise ValueError('Unknown driver')
    print(f'Extraction completed: {count} tables; no row values in logs.')
if __name__=='__main__': main()
