"""Validate a public compressed Firebird backup and expand it into a temporary runner directory."""
import argparse, gzip, hashlib, json, os, struct, zipfile
from pathlib import Path
def prepare(source: Path, output: Path):
    if source.suffix=='.json':
        manifest=json.loads(source.read_text(encoding='utf-8'))
        if manifest.get('format')!='liquor-gzip-parts-v1': raise ValueError('Invalid manifest')
        parts=[]
        for i,item in enumerate(manifest['parts']):
            name='part-%03d.gzpart'%i
            if item['name']!=name: raise ValueError('Invalid part order')
            chunk=(source.parent/name).read_bytes()
            if len(chunk)!=item['bytes']: raise ValueError('Part length mismatch')
            parts.append(chunk)
        packed=b''.join(parts)
        if len(packed)!=manifest['compressed_bytes'] or hashlib.sha256(packed).hexdigest()!=manifest['sha256']:
            raise ValueError('Backup integrity check failed')
        raw=gzip.decompress(packed)
        if hashlib.sha256(raw).hexdigest()!=manifest['raw_sha256']: raise ValueError('Expanded file mismatch')
    elif source.suffix.lower()=='.gz':
        raw=gzip.decompress(source.read_bytes())
    elif source.suffix.lower()=='.zip':
        with zipfile.ZipFile(source) as z:
            names=[n for n in z.namelist() if n.lower().endswith('.fdb') and not n.startswith('__MACOSX/')]
            if len(names)!=1: raise ValueError('The zip must hold exactly one .FDB file')
            raw=z.read(names[0])
    elif source.suffix.lower()=='.fdb':
        raw=source.read_bytes()
    else: raise ValueError('Unsupported backup type')
    if len(raw)<1024 or raw[0]!=1: raise ValueError('Invalid database header')
    page_size=struct.unpack_from('<H',raw,16)[0]
    ods=struct.unpack_from('<H',raw,18)[0]&0x7fff
    minor=struct.unpack_from('<H',raw,62)[0] if ods==11 else None
    if page_size not in (1024,2048,4096,8192,16384,32768) or len(raw)%page_size:
        raise ValueError('Invalid page alignment')
    if ods!=11: raise ValueError('New Firebird version detected; select compatible engine')
    output.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw)
    print(f'Validated {len(raw)} bytes, Firebird ODS {ods}.{minor}, page size {page_size}.')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();prepare(a.input,a.output)
