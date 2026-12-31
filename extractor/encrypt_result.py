"""Seal a validated extraction before publishing any bytes."""
import argparse,base64,gzip,json,os
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
HEADER=b'LIQUOR-AESGCM-1\n'
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    raw=a.input.read_bytes()
    obj=json.loads(raw)
    if obj.get('format')!='liquor-firebird-v1' or not isinstance(obj.get('tables'),list) or not obj['tables']:
        raise ValueError('Invalid result format')
    key=base64.b64decode(os.environ['LIQUOR_BACKUP_KEY'].strip(),validate=True)
    if len(key)!=32:raise ValueError('Invalid encryption key')
    nonce=os.urandom(12)
    ciphertext=HEADER+nonce+AESGCM(key).encrypt(nonce,gzip.compress(raw,mtime=0),HEADER)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    temp=a.output.with_suffix('.tmp')
    temp.write_bytes(ciphertext)
    temp.replace(a.output)
    print('Encrypted result prepared; no plaintext published.')
if __name__=='__main__':main()
