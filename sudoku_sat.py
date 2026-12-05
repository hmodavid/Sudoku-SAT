"""Sudoku como problema SAT (python-sat).

Uso:
  python sudoku_sat.py [81 dígitos | enunciado | dificil]           resolve (0 ou . = vazio)
  python sudoku_sat.py [81 dígitos | enunciado | dificil] --passo   mostra cada etapa e espera Enter

Variável x(r,c,d) (r, c, d de 0 a 8): a célula (r,c) contém o dígito d+1.
Cada regra do sudoku é um "exatamente um" sobre 9 variáveis:
    ao menos um   (x1 ∨ ... ∨ x9)            1 cláusula
    no máximo um  (¬xi ∨ ¬xj), i < j          36 cláusulas
"""
import inspect
import sys
import textwrap
import time
from itertools import combinations

from pysat.solvers import Glucose3

EXEMPLOS = {
    "enunciado": "530070000600195000098000060800060003400803001700020006060000280000419005000080079",
    "dificil": "800000000003600000070090200050007000000045700000100030001000068008500010090000400",
}
REGRAS = {
    "célula": "cada célula tem exatamente um dígito",
    "linha": "cada dígito aparece exatamente uma vez em cada linha",
    "coluna": "cada dígito aparece exatamente uma vez em cada coluna",
    "bloco": "cada dígito aparece exatamente uma vez em cada bloco 3×3",
}

PASSOS = ["Entrada", "Variáveis", "Regra: célula", "Regra: linha", "Regra: coluna", "Regra: bloco",
          "Pistas", "Solver SAT", "Unicidade"]
_AX = "Axiomas (restrições)"
PROVAS = [
    ("Premissas", "As pistas são fatos dados: cada uma será uma cláusula unitária, uma premissa que o modelo não pode contradizer."),
    ("Linguagem (sem prova)", "Definimos os átomos x(r,c,d). Ainda não há fórmulas: só o vocabulário em que as regras serão escritas."),
    (_AX, "Formalizamos a regra como fórmula em CNF: 'ao menos um' é uma disjunção e 'no máximo um' é exclusão mútua par a par."),
    (_AX, "Mesma forma 'exatamente um', agora sobre as 9 células de cada linha: cada dígito aparece uma vez por linha."),
    (_AX, "Mesma forma 'exatamente um', agora sobre as 9 células de cada coluna: cada dígito aparece uma vez por coluna."),
    (_AX, "Mesma forma 'exatamente um', agora sobre as 9 células de cada bloco 3×3: cada dígito aparece uma vez por bloco."),
    ("Premissas", "Juntamos as pistas aos axiomas: Φ = regras ∧ pistas. Φ é satisfatível se e só se existe uma grade válida."),
    ("Resolução unitária e análise de casos",
     "Propagar é resolução unitária: sobrou um literal, ele é forçado. Decidir abre um caso (DPLL). Conflito deriva a cláusula vazia, refuta o caso e volta."),
    ("Refutação (redução ao absurdo)",
     "Supomos Φ ∧ ¬solução: existiria outra grade. Se for UNSAT, a hipótese é absurda e a solução é única."),
]
# Trechos do código mostrados em cada passo: (função, texto que inicia o trecho, nº de linhas)
CODIGO = {
    0: [("ler", None, 5)],
    1: [("v", None, 2), ("texto_lit", None, 4)],
    2: [("grupo", 'nome == "célula"', 2), ("exatamente_um", None, 4)],
    3: [("grupo", 'nome == "linha"', 2), ("exatamente_um", None, 4)],
    4: [("grupo", 'nome == "coluna"', 2), ("exatamente_um", None, 4)],
    5: [("grupo", "br, bc =", 2), ("exatamente_um", None, 4)],
    6: [("etapas", "pistas = [[v", 2)],
    8: [("bloqueio", None, 2), ("unica", None, 7)],
}
CODIGO_SOLVER = {
    "propagar": [("rodar_solver", "# [propagar]", 9)],
    "decidir": [("rodar_solver", "# [decidir]", 9)],
    "conflito": [("rodar_solver", "# [conflito]", 5)],
    "voltar": [("rodar_solver", "# [voltar]", 8)],
    "fim": [("resolver_detalhado", "ok = s.solve()", 3), ("rodar_solver", "# [fim]", 4)],
}


def trecho(nome, inicio=None, n=None):
    """Linhas reais do código de uma função, sem a docstring: [(nº da linha no arquivo, texto)]."""
    linhas, ini = inspect.getsourcelines(globals()[nome])
    corpo = [(ini + k, l.rstrip("\n")) for k, l in enumerate(linhas)]
    if len(corpo) > 1 and corpo[1][1].strip().startswith('"""'):
        fim = 1
        if not (corpo[1][1].strip().endswith('"""') and len(corpo[1][1].strip()) > 3):
            fim = next(k for k in range(2, len(corpo)) if '"""' in corpo[k][1])
        corpo = corpo[:1] + corpo[fim + 1:]
    if inicio:
        corpo = corpo[next(k for k, (_, t) in enumerate(corpo) if inicio in t):]
    corpo = corpo[:n] if n else corpo
    recuo = min(len(t) - len(t.lstrip()) for _, t in corpo if t.strip())
    return [(num, t[recuo:]) for num, t in corpo]


# ----------------------------------------------------------------- entrada
def ler(texto):
    """81 dígitos (0 ou . = vazio) -> matriz 9×9."""
    t = [c for c in texto if c in "0123456789."]
    if len(t) != 81:
        raise ValueError(f"informe 81 dígitos (0 ou . = vazio); recebi {len(t)}")
    return [[0 if t[9 * r + c] == "." else int(t[9 * r + c]) for c in range(9)] for r in range(9)]


def plano(m):
    return [x for linha in m for x in linha]


def matriz(p):
    return [list(p[9 * r:9 * r + 9]) for r in range(9)]


# ------------------------------------------------------------------ modelo
def v(r, c, d):
    return 81 * r + 9 * c + d + 1


def decode(lit):
    """Literal -> (r, c, d) com d de 0 a 8."""
    n = abs(lit) - 1
    return n // 81, n // 9 % 9, n % 9


def texto_lit(lit):
    n = abs(lit) - 1
    s = f"x({n // 81 + 1},{n // 9 % 9 + 1},{n % 9 + 1})"
    return s if lit > 0 else "¬" + s


def texto_clausula(cl):
    lits = [texto_lit(x) for x in cl]
    if len(lits) > 3:
        lits = lits[:2] + ["…"] + lits[-1:]
    return "(" + " ∨ ".join(lits) + ")"


def exatamente_um(lits):
    yield list(lits)
    for a, b in combinations(lits, 2):
        yield [-a, -b]


def grupo(nome, r, c, d):
    """As 9 variáveis da regra 'nome' que passam pela célula (r,c) com o dígito d (0 a 8)."""
    R = range(9)
    if nome == "célula":
        return [v(r, c, k) for k in R]
    if nome == "linha":
        return [v(r, k, d) for k in R]
    if nome == "coluna":
        return [v(k, c, d) for k in R]
    br, bc = r // 3 * 3, c // 3 * 3
    return [v(br + i, bc + j, d) for i in range(3) for j in range(3)]


def grupos(nome):
    """Os 81 grupos 'exatamente um' da regra."""
    R = range(9)
    if nome == "célula":
        ref = [(r, c, 0) for r in R for c in R]
    elif nome == "linha":
        ref = [(r, 0, d) for r in R for d in R]
    elif nome == "coluna":
        ref = [(0, c, d) for c in R for d in R]
    else:
        ref = [(br, bc, d) for br in (0, 3, 6) for bc in (0, 3, 6) for d in R]
    return [grupo(nome, *t) for t in ref]


def etapas(grid):
    """O modelo em etapas: [(nome, descrição, cláusulas)] para as 4 regras e as pistas."""
    et = []
    for nome, desc in REGRAS.items():
        et.append((nome, desc, [cl for g in grupos(nome) for cl in exatamente_um(g)]))
    pistas = [[v(r, c, grid[r][c] - 1)] for r in range(9) for c in range(9) if grid[r][c]]
    et.append(("pistas", "cada pista vira uma cláusula unitária", pistas))
    return et


def modelar(grid):
    return [cl for _, _, cls in etapas(grid) for cl in cls]


# ------------------------------------------------------------------ solver
def _decodificar(modelo):
    m = set(x for x in modelo if x > 0)
    return [[next(d + 1 for d in range(9) if v(r, c, d) in m) for c in range(9)] for r in range(9)]


def resolver_detalhado(grid):
    cl = modelar(grid)
    t = time.perf_counter()
    with Glucose3(bootstrap_with=cl) as s:
        ok = s.solve()
        modelo = s.get_model() if ok else None
        st = s.accum_stats()
    return {"solucao": _decodificar(modelo) if modelo else None, "variaveis": 729, "clausulas": len(cl),
            "tempo": time.perf_counter() - t, "decisoes": st.get("decisions"),
            "propagacoes": st.get("propagations"), "conflitos": st.get("conflicts")}


def resolver(grid):
    return resolver_detalhado(grid)["solucao"]


def bloqueio(solucao):
    """Cláusula que proíbe exatamente esta grade: ao menos uma célula precisa ser diferente."""
    return [-v(r, c, solucao[r][c] - 1) for r in range(9) for c in range(9)]


def unica(grid):
    """Proíbe a solução achada e pergunta de novo: UNSAT = solução única."""
    with Glucose3(bootstrap_with=modelar(grid)) as s:
        if not s.solve():
            return False
        s.add_clause(bloqueio(_decodificar(s.get_model())))
        return not s.solve()


def rodar_solver(grid, extra=None, max_rodadas=5000):
    """Gera a busca evento a evento: DPLL guiado pela propagação de unidades do python-sat.

    As regras entram como cláusulas e as pistas como hipóteses; `propagate` devolve, na ordem
    em que foram deduzidos, os literais forçados. O resultado final é o mesmo de `solve()`.
    """
    regras = [cl for nome, _, cls in etapas(grid) if nome != "pistas" for cl in cls] + list(extra or [])
    pistas = [v(r, c, grid[r][c] - 1) for r in range(9) for c in range(9) if grid[r][c]]
    base = {9 * r + c: grid[r][c] for r in range(9) for c in range(9) if grid[r][c]}
    st = {"deduzidas": 0, "eliminadas": 0, "decisoes": 0, "conflitos": 0, "retrocessos": 0}
    pilha, estado = [], dict(base)       # decisões: [literal, negação já tentada]

    def evento(tipo, idx=None, dig=None, texto=""):
        vis = dict(estado)                       # o que a grade mostra: deduções e as decisões em aberto
        for l, _ in pilha:
            if l > 0:
                r, c, d = decode(l)
                vis[9 * r + c] = d + 1
        return {"tipo": tipo, "idx": idx, "digito": dig, "texto": texto, "estado": vis,
                "decididas": [decode(l)[0] * 9 + decode(l)[1] for l, _ in pilha], "stats": dict(st)}

    with Glucose3(bootstrap_with=regras) as s:
        for _ in range(max_rodadas):
            ok, lits = s.propagate(assumptions=pistas + [l for l, _ in pilha])    # [propagar] resolução unitária
            if ok:
                st["eliminadas"] = 0
                hip = set(pistas) | {l for l, _ in pilha}
                for l in lits:
                    if l < 0:
                        st["eliminadas"] += 1
                        continue
                    r, c, d = decode(l)
                    if 9 * r + c not in estado:
                        estado[9 * r + c] = d + 1
                        if l not in hip:
                            st["deduzidas"] += 1
                            yield evento("propagar", 9 * r + c, d + 1, f"{texto_lit(l)}: {celula(r, c)} só pode ser {d + 1}")
                if len(estado) == 81:                                             # [fim] modelo completo
                    yield {**evento("fim", texto="modelo encontrado: todas as células têm dígito"), "sat": True,
                           "solucao": matriz([estado[i] for i in range(81)])}
                    return
                falsos = {-l for l in lits if l < 0}                              # [decidir] célula mais restrita
                i, cand = min(((i, [d for d in range(9) if v(i // 9, i % 9, d) not in falsos])
                               for i in range(81) if i not in estado), key=lambda t: len(t[1]))
                pilha.append([v(i // 9, i % 9, cand[0]), False])
                st["decisoes"] += 1
                estado[i] = cand[0] + 1
                yield evento("decidir", i, cand[0] + 1,
                             f"decisão: {celula(i // 9, i % 9)} = {cand[0] + 1} (1 entre {len(cand)} candidatos)")
            else:                                                                 # [conflito] cláusula vazia
                st["conflitos"] += 1
                ult = decode(pilha[-1][0]) if pilha else None
                yield evento("conflito", ult[0] * 9 + ult[1] if ult else None, None,
                             "conflito: cláusula vazia, este caso está refutado")
                while pilha and pilha[-1][1]:                                     # [voltar] retrocesso
                    pilha.pop()
                if not pilha:
                    yield {**evento("fim", texto="UNSAT: nenhum modelo satisfaz a fórmula"), "sat": False, "solucao": None}
                    return
                lit, _ = pilha[-1]
                pilha[-1] = [-lit, True]
                st["retrocessos"] += 1
                r, c, d = decode(lit)
                estado = dict(base)
                yield evento("voltar", 9 * r + c, None, f"retrocesso: desfaz {celula(r, c)} = {d + 1} e tenta ¬{texto_lit(lit)}")
    yield {**evento("fim", texto="limite de rodadas atingido"), "sat": None, "solucao": None}


# ---------------------------------------------------------------- conflitos
def celula(r, c):
    return f"L{r + 1}C{c + 1}"


def conflitos(grid):
    """Pistas repetidas na mesma linha, coluna ou bloco: [(dígito, unidade, [(r,c), ...])]."""
    un = [(f"linha {r + 1}", [(r, c) for c in range(9)]) for r in range(9)]
    un += [(f"coluna {c + 1}", [(r, c) for r in range(9)]) for c in range(9)]
    for br in (0, 3, 6):
        for bc in (0, 3, 6):
            un.append((f"bloco {br + bc // 3 + 1}", [(br + i, bc + j) for i in range(3) for j in range(3)]))
    out = []
    for nome, cels in un:
        vistos = {}
        for r, c in cels:
            if grid[r][c]:
                vistos.setdefault(grid[r][c], []).append((r, c))
        out += [(d, nome, l) for d, l in vistos.items() if len(l) > 1]
    return out


def descrever(cf):
    d, nome, cels = cf
    return f"dígito {d} repetido na {nome} ({', '.join(celula(r, c) for r, c in cels)})"


# ------------------------------------------------------------- backtracking
def backtracking(grid, max_nos=200_000, max_seg=2.0):
    """Backtracking clássico (primeira célula vazia, dígitos de 1 a 9), só para comparar com o SAT."""
    a = plano(grid)
    lin, col, blo = [0] * 9, [0] * 9, [0] * 9
    for i, x in enumerate(a):
        if x:
            m = 1 << x
            lin[i // 9] |= m
            col[i % 9] |= m
            blo[i // 27 * 3 + i % 9 // 3] |= m
    vazias = [i for i, x in enumerate(a) if not x]
    nos, parou, t0 = 0, False, time.perf_counter()

    def rec(k):
        nonlocal nos, parou
        if k == len(vazias):
            return True
        i = vazias[k]
        r, c = divmod(i, 9)
        b = r // 3 * 3 + c // 3
        usados = lin[r] | col[c] | blo[b]
        for d in range(1, 10):
            m = 1 << d
            if usados & m:
                continue
            nos += 1
            if nos > max_nos or ((nos & 1023) == 0 and time.perf_counter() - t0 > max_seg):
                parou = True
                return False
            a[i] = d
            lin[r] |= m
            col[c] |= m
            blo[b] |= m
            if rec(k + 1):
                return True
            a[i] = 0
            lin[r] &= ~m
            col[c] &= ~m
            blo[b] &= ~m
            if parou:
                return False
        return False

    ok = rec(0)
    return {"nos": nos, "tempo": time.perf_counter() - t0, "parou": parou, "solucao": matriz(a) if ok else None}


# ------------------------------------------------------------------- saída
def n(x):
    return f"{x:,}".replace(",", ".")


def imprimir(grid):
    for i, linha in enumerate(grid):
        if i and i % 3 == 0:
            print("------+-------+------")
        print(" | ".join(" ".join(map(str, linha[k:k + 3])) for k in (0, 3, 6)))


def _codigo(itens):
    for func, ini, n_ in itens:
        linhas = trecho(func, ini, n_)
        print(f"  Código · sudoku_sat.py:{linhas[0][0]} · {func}()")
        for num, txt in linhas:
            print(f"    {num:>3} │ {txt}")


def _prova(i):
    tipo, texto = PROVAS[i]
    print(textwrap.fill(f"Prova lógica · {tipo}: {texto}", 96, initial_indent="  ", subsequent_indent="    "))


def _progresso(rotulo, total, texto, pausa):
    for k in range(total):
        print(f"\r  {rotulo} {k + 1}/{total} · {texto(k)}      ", end="", flush=True)
        pausa(0.012)
    print()


def passo_a_passo(grid, esperar=input, pausa=time.sleep):
    """Roda o código etapa por etapa: mostra o trecho usado, o tipo de prova lógica e a execução. Enter avança."""
    et = etapas(grid)
    sol = resolver(grid)
    total = 0
    for i in range(9):
        print(f"\n=== Passo {i}/8: {PASSOS[i]}")
        _prova(i)
        _codigo(CODIGO[i] if i != 7 else CODIGO_SOLVER["propagar"] + CODIGO_SOLVER["decidir"])
        print()
        if i == 0:
            imprimir(grid)
            print(f"{sum(1 for x in plano(grid) if x)} pistas")
        elif i == 1:
            _progresso("célula", 81, lambda k: f"{n(9 * (k + 1))} variáveis", pausa)
            print("x(r,c,d) é verdadeira quando a célula (r,c) contém o dígito d: 9 × 9 × 9 = 729 variáveis.")
        elif 2 <= i <= 5:
            nome = list(REGRAS)[i - 2]
            print(REGRAS[nome])
            gs = grupos(nome)
            _progresso("grupo", 81, lambda k: f"+{n(37 * (k + 1))} cláusulas", pausa)
            print("exemplo, ao menos um :", texto_clausula(gs[0]))
            print("exemplo, no máximo um:", texto_clausula([-gs[0][0], -gs[0][1]]))
            total += len(et[i - 2][2])
            print(f"total: {n(total)} cláusulas")
        elif i == 6:
            cls = et[4][2]
            total += len(cls)
            if cls:
                _progresso("pista", len(cls), lambda k: texto_clausula(cls[k]), pausa)
            print(f"total: {n(total)} cláusulas (Φ = regras ∧ pistas)")
        elif i == 7:
            if not sol:
                print("UNSAT: nenhuma grade respeita todas as pistas.")
                return 1
            visto_conflito, ultimo = False, None
            for ev in rodar_solver(grid):
                st = ev["stats"]
                if ev["tipo"] == "propagar":
                    print(f"\r  propagando: {st['deduzidas']} células deduzidas · {st['eliminadas']} candidatos eliminados   ",
                          end="", flush=True)
                    pausa(0.03)
                    ultimo = "propagar"
                    continue
                if ultimo == "propagar":
                    print()
                if ev["tipo"] == "conflito" and not visto_conflito:
                    visto_conflito = True
                    _codigo(CODIGO_SOLVER["conflito"] + CODIGO_SOLVER["voltar"])
                print(f"  {ev['texto']}  [decisões {st['decisoes']} · conflitos {st['conflitos']} · retrocessos {st['retrocessos']}]")
                pausa(0.12)
                ultimo = ev["tipo"]
            if ultimo == "propagar":
                print()
            print()
            _codigo(CODIGO_SOLVER["fim"])
            print()
            imprimir(sol)
            res = resolver_detalhado(grid)
            print(f"Conferência com python-sat solve(): decisões {res['decisoes']} · propagações {res['propagacoes']}"
                  f" · conflitos {res['conflitos']} · {res['tempo'] * 1000:.0f} ms")
        else:
            print("Proibimos essa grade com uma cláusula nova e resolvemos de novo.")
            bl = bloqueio(sol)
            _progresso("literal", 81, lambda k: texto_lit(bl[k]), pausa)
            print("UNSAT: a solução é única." if unica(grid) else "SAT: existe outra solução; a grade não é única.")
        if i < 8:
            esperar("\n[Enter] próximo passo ")
    return 0


def main(argv):
    passo = "--passo" in argv
    args = [a for a in argv if a != "--passo"]
    try:
        grid = ler(EXEMPLOS.get(args[0].lower(), "".join(args)) if args else EXEMPLOS["enunciado"])
    except ValueError as e:
        print("!", e)
        return 1
    cf = conflitos(grid)
    if cf:
        for c in cf:
            print("!", descrever(c))
        return 1
    if passo:
        return passo_a_passo(grid)
    res = resolver_detalhado(grid)
    if not res["solucao"]:
        print("! sem solução: as pistas se contradizem")
        return 1
    imprimir(res["solucao"])
    print(f"\n{res['variaveis']} variáveis · {n(res['clausulas'])} cláusulas · {res['tempo'] * 1000:.0f} ms"
          f" · decisões {res['decisoes']} · propagações {res['propagacoes']}")
    print("solução única:", "sim" if unica(grid) else "não")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
