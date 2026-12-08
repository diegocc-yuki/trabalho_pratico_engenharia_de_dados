"""Prepara os CSVs da UFS (componentes e turmas 2020-2026) para disciplina e fato.
Gera em dados/preparados: ufs_disciplina.csv, ufs_turma.csv, ufs_leciona.csv e ufs_professor_extra.csv.
Não acessa banco. Rode antes: python preparar_csv.py (gera ufs_professor.csv, usado para casar docentes).
  python preparar_disciplina_fato.py --inspecionar   -> mostra as colunas reais dos CSVs
  python preparar_disciplina_fato.py                 -> gera os arquivos
"""
import argparse, csv, json, re
import preparar_csv as base
from preparar_csv import clean, norm, write, rows

ROOT = base.ROOT
ANOS = range(2020, 2027)
APROVACAO = 5.0


def carregar_colunas(caminho=ROOT / 'ufs_colunas.json'):
    return json.loads(caminho.read_text(encoding='utf-8'))


def resolver(cabecalhos, candidatos, obrigatorio, descricao, arquivo):
    for c in candidatos:
        if c in cabecalhos:
            return c
    if obrigatorio:
        raise ValueError(f'{arquivo}: não achei a coluna de {descricao}. Candidatas: {candidatos}. '
                         f'Colunas do arquivo: {sorted(cabecalhos)}. Ajuste ufs_colunas.json.')
    return None


def cabecalho(path):
    for r in rows(path, []):
        return set(r)
    raise ValueError(f'{path.name}: arquivo sem linhas de dados')


def lista_docentes(texto):
    """'A B (40h), C D' -> ['A B', 'C D']. Remove cargas entre parênteses; separa por ; , | /"""
    texto = re.sub(r'\([^)]*\)', '', texto or '')
    return [clean(n) for n in re.split(r'[;,|/]', texto) if clean(n)]


def graduacao(valor):
    v = norm(valor)
    return v == 'g' or v.startswith('gradu')


def numero(v):
    v = clean(v).replace(',', '.')
    try:
        return float(v)
    except ValueError:
        return None


def inteiro(v):
    n = numero(v)
    return '' if n is None else str(int(n))


def mapa_docentes(out):
    """siape numérico -> chave, e nome normalizado -> chave (só se for único)."""
    por_siape, por_nome, conta, existentes = {}, {}, {}, set()
    caminho = out / 'ufs_professor.csv'
    if not caminho.exists():
        return por_siape, por_nome, existentes
    with caminho.open(encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f, delimiter=';'):
            existentes.add(r['matricula'])
            if r['matricula'].isdigit():
                por_siape[r['matricula']] = r['matricula']
            n = norm(r['nome'])
            conta[n] = conta.get(n, 0) + 1
            por_nome[n] = r['matricula']
    return por_siape, {n: k for n, k in por_nome.items() if conta[n] == 1}, existentes


def preparar(raw=None, out=None, colunas=None):
    raw, out = raw or base.RAW, out or base.OUT
    col = colunas or carregar_colunas()
    # --- disciplinas (componentes curriculares): a dimensão cobre só graduação
    caminho = raw / 'componentes.csv'
    cc, h = col['componentes'], cabecalho(caminho)
    c = {k: resolver(h, cc[k], k in ('codigo', 'nome'), k, caminho.name) for k in cc}
    # componentes.csv traz a sigla da unidade (ex.: DCOMP), que é a coluna 'sigla' de unidades.csv.
    # A dimensão guarda outra sigla (acadêmica), então resolvemos para id_unidade -> chave UFS:<id_unidade>.
    # Só traduz se a sigla for única; caso contrário (ou se não existir, ex.: CAA) mantém o texto original.
    cont, sigla_id = {}, {}
    unidades = raw / 'unidades.csv'
    for u in (rows(unidades, ['id_unidade', 'sigla']) if unidades.exists() else []):
        s = u['sigla']
        cont[s] = cont.get(s, 0) + 1
        sigla_id[s] = u['id_unidade']
    sigla_id = {s: i for s, i in sigla_id.items() if s and cont[s] == 1}
    disciplinas, por_id, todos = {}, {}, set()
    for r in rows(caminho, []):
        codigo = r[c['codigo']]
        if not codigo:
            continue
        todos.add(codigo)
        if c['id'] and r[c['id']]:
            por_id[r[c['id']]] = codigo
        if c['nivel'] and not graduacao(r[c['nivel']]):
            continue
        disciplinas[codigo] = dict(fonte='UFS', codigo=codigo, nome=r[c['nome']],
                                   creditos=inteiro(r[c['creditos']]) if c['creditos'] else '',
                                   depto=sigla_id.get(r[c['unidade']], r[c['unidade']]) if c['unidade'] else '')
    write('ufs_disciplina.csv', ['fonte', 'codigo', 'nome', 'creditos', 'depto'], disciplinas.values(), ['codigo'])
    # --- turmas
    por_siape, por_nome, existentes = mapa_docentes(out)
    turmas, leciona, extras = {}, {}, {}
    sem_disciplina = sem_docente = fora_grad = repetidas = 0
    tc = col['turmas']
    for ano in ANOS:
        caminho = raw / f'turmas_{ano}.csv'
        h = cabecalho(caminho)
        t = {k: resolver(h, tc[k], k in ('componente', 'ano', 'periodo'), k, caminho.name) for k in tc}
        for r in rows(caminho, []):
            a, p = int(numero(r[t['ano']])), int(numero(r[t['periodo']]))
            if not 2020 <= a <= 2026:
                continue
            if t['nivel'] and not graduacao(r[t['nivel']]):
                fora_grad += 1
                continue
            ref = r[t['componente']]
            codigo = ref if ref in todos else por_id.get(ref)
            if codigo not in todos:
                sem_disciplina += 1
                continue
            if codigo not in disciplinas:  # componente de pós-graduação etc.
                fora_grad += 1
                continue
            numero_turma = r[t['codigo_turma']] if t['codigo_turma'] else ''
            campus = r[t['campus']] if t['campus'] else ''
            idt = (r[t['id_turma']] if t['id_turma'] else '') or f'{a}-{p}-{codigo}-{numero_turma}-{campus}'
            # métricas: só preenche o que a fonte traz; ausente = vazio (NULL), nunca zero
            med = numero(r[t['media']]) if t['media'] else None
            reg = dict(fonte='UFS', id_turma=idt, codigo_turma=numero_turma, cod_disc=codigo, ano=str(a), periodo=str(p),
                       matriculados=inteiro(r[t['matriculados']]) if t['matriculados'] else '',
                       media_notas='' if med is None else f'{med:.4f}',
                       aprovados=inteiro(r[t['aprovados']]) if t['aprovados'] else '',
                       reprovados=inteiro(r[t['reprovados']]) if t['reprovados'] else '')
            if idt in turmas:
                repetidas += 1  # mesma chave de turma repetida no arquivo: vale a primeira linha
                continue
            turmas[idt] = reg
            siape = r[t['siape']] if t['siape'] else ''
            nomes = lista_docentes(r[t['docente']]) if t['docente'] else []
            chaves = []
            for nome in nomes:
                if len(nomes) == 1 and siape.isdigit() and siape in por_siape:
                    chaves.append(por_siape[siape])
                elif norm(nome) in por_nome:
                    chaves.append(por_nome[norm(nome)])
                else:
                    chave = base.professor_key('', nome)
                    extras[chave] = dict(fonte='UFS', matricula=chave, nome=nome, jornada='', formacao='', lotacao='')
                    chaves.append(chave)
            if not chaves:
                sem_docente += 1
                extras['DESCONHECIDO'] = dict(fonte='UFS', matricula='DESCONHECIDO', nome='Docente não identificado',
                                              jornada='', formacao='', lotacao='')
                chaves = ['DESCONHECIDO']
            for chave in chaves:
                leciona[(idt, chave)] = dict(fonte='UFS', id_turma=idt, matricula=chave)
    extras = {k: v for k, v in extras.items() if k not in existentes}
    write('ufs_turma.csv', ['fonte', 'id_turma', 'codigo_turma', 'cod_disc', 'ano', 'periodo', 'matriculados', 'media_notas', 'aprovados', 'reprovados'], turmas.values(), ['id_turma'])
    write('ufs_leciona.csv', ['fonte', 'id_turma', 'matricula'], leciona.values(), ['id_turma', 'matricula'])
    write('ufs_professor_extra.csv', ['fonte', 'matricula', 'nome', 'jornada', 'formacao', 'lotacao'], extras.values(), ['matricula'])
    print(f'Turmas ignoradas: {fora_grad} fora da graduação, {sem_disciplina} cuja disciplina não está em componentes.csv, '
          f'{repetidas} repetidas. {sem_docente} turmas sem docente (ligadas a "DESCONHECIDO").')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--inspecionar', action='store_true')
    args = ap.parse_args()
    if args.inspecionar:
        for p in [base.RAW / 'componentes.csv', *(base.RAW / f'turmas_{a}.csv' for a in ANOS)]:
            print(p.name, '->', sorted(cabecalho(p)) if p.exists() else 'ARQUIVO NÃO ENCONTRADO')
    else:
        base.OUT.mkdir(parents=True, exist_ok=True)
        preparar()
