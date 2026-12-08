"""Baixa CSVs oficiais (opcional), projeta colunas usadas nas dimensões.
Não acessa nem altera o banco. Os .hpl leem os CSVs resultantes e executam ETL.
"""
import argparse, csv, hashlib, json, re, unicodedata, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RAW=ROOT/'dados/brutos'; OUT=ROOT/'dados/preparados'
DATASETS={'unidades':'unidades_academicas','docentes':'docentes','componentes':'componentes_curriculares'}

def norm(s):
    s=unicodedata.normalize('NFKD', str(s or '')).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+','_',s).strip('_')
def clean(s):
    s=' '.join(str(s or '').split())
    return '' if s.lower() in {'null','none','nan','n/a'} else s

def download():
    for label, dataset in [*DATASETS.items(),('turmas','turmas')]:
        with urllib.request.urlopen('https://dados.ufs.br/api/3/action/package_show?id='+dataset,timeout=90) as f:
            resources=json.load(f)['result']['resources']
        for year in (range(2020,2027) if label=='turmas' else [None]):
            matches=[r for r in resources if r.get('format','').upper()=='CSV' and (year is None or str(year) in r['name'])]
            if len(matches)!=1: raise ValueError(f'Recurso CSV ambíguo ou ausente: {label} {year}')
            path=RAW/(f'turmas_{year}.csv' if year else f'{label}.csv')
            if path.exists(): print('Preservado:',path.name); continue
            tmp=path.with_suffix('.tmp')
            try:
                with urllib.request.urlopen(matches[0]['url'],timeout=180) as f, tmp.open('wb') as o:
                    while chunk:=f.read(1024*1024): o.write(chunk)
                tmp.replace(path)
            finally:
                if tmp.exists(): tmp.unlink()
            print('Baixado:',path.name)

def rows(path,required):
    raw=path.read_bytes()
    for enc in ('utf-8-sig','cp1252'):
        try: data=raw.decode(enc); break
        except UnicodeDecodeError: pass
    import io
    first=data.splitlines()[0]
    sep=max([';',',','\t','|'],key=first.count)
    reader=csv.DictReader(io.StringIO(data),delimiter=sep)
    headers={norm(h) for h in reader.fieldnames or []}
    if not set(required)<=headers: raise ValueError(f'{path.name}: faltam campos {set(required)-headers}; encontrados {headers}')
    for row in reader:
        if None in row: raise ValueError(f'{path.name}: linha irregular {reader.line_num}')
        yield {norm(k):clean(v) for k,v in row.items()}

def write(name,fields,records,keys):
    unique={}
    for r in records:
        key=tuple(r[k] for k in keys)
        if not all(key): raise ValueError(f'{name}: chave vazia {key}')
        if key in unique and unique[key]!=r: raise ValueError(f'{name}: conflito de chave {key}; resolva na fonte antes de prosseguir')
        unique[key]=r
    path=OUT/name
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,delimiter=';');w.writeheader();w.writerows(unique.values())
    print(f'{path.name}: {len(unique)} registros')
    return len(unique)

def professor_key(siape, nome):
    """Identificador de origem, não uma tentativa de recuperar o SIAPE oculto."""
    siape=clean(siape)
    if re.fullmatch(r'[0-9]+',siape):
        return siape
    nome=unicodedata.normalize('NFC',clean(nome)).casefold()
    if not nome:
        raise ValueError('Docente com SIAPE oculto ou ausente e nome vazio; revisar fonte.')
    digest=hashlib.sha256(nome.encode('utf-8')).hexdigest()[:24]
    return f'MASK:{siape or "SEM_SIAPE"}:{digest}'

def prepare():
    write('ufs_departamento.csv',['fonte','codigo','nome','sigla'],(
        dict(fonte='UFS',codigo=r['id_unidade'],nome=r['nome'],sigla=r.get('sigla_academica') or r['sigla'])
        for r in rows(RAW/'unidades.csv',['id_unidade','nome','sigla'])),['codigo'])
    write('ufs_professor.csv',['fonte','matricula','nome','jornada','formacao','lotacao'],(
        dict(fonte='UFS',matricula=professor_key(r['siape'],r['nome']),nome=r['nome'],jornada=r['tipo_jornada_trabalho'],formacao=r['formacao'],lotacao=r['lotacao'])
        for r in rows(RAW/'docentes.csv',['siape','nome','tipo_jornada_trabalho','formacao','lotacao'])),['matricula'])
    sem=[]
    for year in range(2020,2027):
        count=0
        for r in rows(RAW/f'turmas_{year}.csv',['ano','periodo']):
            a,p=int(r['ano']),int(r['periodo'])
            if 2020<=a<=2026:
                sem.append(dict(fonte='UFS',ano=str(a),periodo=str(p)));count+=1
        if not count: raise ValueError(f'Nenhuma turma válida no arquivo de {year}')
        print(f'turmas_{year}.csv: {count} linhas consideradas')
    write('ufs_semestre.csv',['fonte','ano','periodo'],sem,['ano','periodo'])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--baixar',action='store_true');args=parser.parse_args()
    RAW.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    if args.baixar: download()
    prepare()
