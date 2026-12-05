"""Interface de terminal do SudokuSAT: grade, modelo lógico, resultado, passo a passo e mouse."""
from __future__ import annotations
import sys
import textwrap
import time

import sudoku_sat as core
from terminal import Terminal

RESET, BOLD, NOBOLD = "\x1b[0m", "\x1b[1m", "\x1b[22m"
# Tema único: salmão (#FF91A4) e tons do mesmo matiz
ACCENT, ACCENT2, BG, TEXT, ERR = (255, 145, 164), (255, 194, 205), (42, 18, 25), (250, 230, 235), (255, 120, 120)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def fg(c):
    return "\x1b[38;2;%d;%d;%dm" % tuple(c)


def bgc(c):
    return "\x1b[48;2;%d;%d;%dm" % tuple(c)


MUTED, SOFT, STRONG, BTN = mix(TEXT, BG, .45), mix(BG, ACCENT, .13), mix(BG, ACCENT, .30), mix(BG, ACCENT, .22)
BG_ESC = bgc(BG)
GW = 29                                   # largura da grade: 9 células de 3 + 2 divisórias
PW = 19                                   # largura da paleta de dígitos "1 2 3 ... 9 0"
PASSOS = core.PASSOS
NOMES = list(core.EXEMPLOS)
VELOCIDADES = (0.5, 1.0, 2.0, 4.0)
COR_EVENTO = {"propagar": ACCENT, "decidir": ACCENT2, "conflito": ERR, "voltar": ERR, "fim": ACCENT}
n = core.n


def fit(parts, width):
    """Monta uma linha de exatamente `width` colunas. Parte: (texto, cor, negrito=False, fundo=None)."""
    out, used = [], 0
    for p in parts:
        if used >= width:
            break
        text = p[0][: width - used]
        bold = len(p) > 2 and p[2]
        bg = p[3] if len(p) > 3 else None
        out.append((bgc(bg) if bg else "") + (BOLD if bold else "") + (fg(p[1]) if p[1] else "") + text
                   + (NOBOLD if bold else "") + (BG_ESC if bg else ""))
        used += len(text)
    out.append(" " * (width - used))
    return "".join(out)


def wrap(text, w, col=TEXT, bold=False):
    return [fit([(t, col, bold)], w) for t in (textwrap.wrap(text, max(8, w)) or [""])]


class App:
    MIN_W, MIN_H, FULL_W, FULL_H = 29, 13, 76, 17

    def __init__(self, mouse=True):
        self.mouse_on = mouse
        self.vel, self.pausa, self.ver_codigo = 1.0, False, False
        self.pistas = core.plano(core.ler(core.EXEMPLOS["enunciado"]))
        self.cur = 0
        self.zerar()
        self.msg = ("info", "Clique numa célula (ou use as setas), digite 1-9 e resolva com s.")
        self.W = self.H = 0
        self.prev, self.areas, self.grid_xy = [], [], (0, 0)

    # ----------------------------------------------------------------- estado
    def zerar(self):
        self.sol = self.res = self.unica = self.bt = self.et = self.passo = None
        self.anim = self.ev7 = self.g = self.gr = None
        self.pausa = False
        self._v = self.vista()

    def say(self, kind, text):
        self.msg = (kind, text)

    # -------------------------------------------------------------- animação
    def quadro(self):
        a = self.anim
        k = min(a["total"] - 1, int(a["t"] / a["dur"] * a["total"])) if a["t"] < a["dur"] else a["total"] - 1
        return k, a["total"], a["t"] >= a["dur"]

    def animando(self):
        a = self.anim
        return self.passo is not None and a is not None and not self.pausa and a["t"] < a["dur"]

    def tick(self, dt):
        if not self.animando():
            return False
        self.anim["t"] = min(self.anim["dur"], self.anim["t"] + dt * self.vel)
        return True

    def anim_set(self, i, final=False):
        self.passo = max(0, min(8, i))
        i = self.passo
        np_ = sum(1 for x in self.pistas if x)
        if i == 7 and self.ev7 is None:
            self.ev7 = list(core.rodar_solver(self.g))
        total = {0: 1, 1: 81, 2: 81, 3: 81, 4: 81, 5: 81, 6: max(1, np_), 7: len(self.ev7 or [1]), 8: 82}[i]
        dur = {0: 0.01, 1: 1.6, 2: 1.6, 3: 1.6, 4: 1.6, 5: 1.6, 6: max(0.8, np_ * 0.05),
               7: min(9.0, max(2.0, total * 0.045)), 8: 2.2}[i]
        self.anim = {"t": 1e9 if (final or i == 0) else 0.0, "total": total, "dur": dur}
        self.pausa = False
        self.say("info", f"passo {i}/8: {self.titulo(i)} · {n(self.cumul(i))} cláusulas até aqui")

    def celulas_do_quadro(self, p, k):
        if p == 1:
            return {k}
        if 2 <= p <= 5:
            return {9 * r + c for r, c, _ in map(core.decode, self.gr[list(core.REGRAS)[p - 2]][k])}
        cel = [i for i, x in enumerate(self.pistas) if x]
        return {cel[k]} if cel else set()

    def vista(self):
        """O que a grade e os painéis mostram agora: dígitos do solver, destaques, erros e o evento atual."""
        v = {"extra": {}, "destaque": set(), "erro": set(), "tent": set(), "ev": None, "k": 0, "total": 1, "feito": True}
        p = self.passo
        sol_extra = {i: d for i, d in enumerate(self.sol or []) if not self.pistas[i]}
        if p is None or self.anim is None:
            v["extra"] = sol_extra
            return v
        k, total, feito = self.quadro()
        v.update(k=k, total=total, feito=feito)
        if 1 <= p <= 6:
            v["destaque"] = self.celulas_do_quadro(p, k)
        elif p == 7 and self.ev7:
            ev = self.ev7[min(k, len(self.ev7) - 1)]
            v["ev"] = ev
            v["extra"] = {i: d for i, d in ev["estado"].items() if not self.pistas[i]}
            v["tent"] = set(ev["decididas"])
            if ev["tipo"] == "conflito":
                v["erro"] = {ev["idx"]} if ev["idx"] is not None else set()
            elif ev["idx"] is not None:
                v["destaque"] = {ev["idx"]}
        elif p == 8:
            v["extra"] = sol_extra
            v["destaque"] = {k} if k < 81 else set()
        return v

    def set_cell(self, i, d):
        if self.pistas[i] == d:
            return
        recomeca = self.passo is not None
        self.pistas[i] = d
        self.zerar()
        r, c = divmod(i, 9)
        self.say("info", f"{core.celula(r, c)} = {d}" if d else f"{core.celula(r, c)} apagada")
        if recomeca:
            self.say("info", self.msg[1] + " · passo a passo reiniciado")

    def carregar(self, plano, nome):
        self.pistas = list(plano)
        self.zerar()
        self.say("ok", f"grade '{nome}': {sum(1 for x in plano if x)} pistas")

    def checar(self):
        g = core.matriz(self.pistas)
        cf = core.conflitos(g)
        if cf:
            self.say("err", "as pistas se contradizem: " + core.descrever(cf[0]) + ". Apague uma delas.")
            return None
        if not any(self.pistas):
            self.say("err", "grade vazia: clique numa célula e digite pistas, ou use Exemplo")
            return None
        return g

    def resolver(self):
        g = self.checar()
        if g is None:
            return
        self.passo = self.anim = self.ev7 = None
        res = core.resolver_detalhado(g)
        self.res, self.sol = res, core.plano(res["solucao"]) if res["solucao"] else None
        self.unica = self.bt = None
        if self.sol is None:
            self.say("err", "sem solução: nenhuma grade completa respeita as pistas. Apague algumas.")
            return
        self.unica, self.bt = core.unica(g), core.backtracking(g)
        vazias = sum(1 for x in self.pistas if not x)
        self.say("ok", f"resolvida: {vazias} células preenchidas · solução " + ("única" if self.unica else "NÃO única"))

    def passo_iniciar(self):
        g = self.checar()
        if g is None:
            return
        self.et = core.etapas(g)
        self.res = core.resolver_detalhado(g)
        self.sol = core.plano(self.res["solucao"]) if self.res["solucao"] else None
        self.unica, self.bt = (core.unica(g) if self.sol else False), None
        self.g, self.ev7 = g, None
        self.gr = {nome: core.grupos(nome) for nome in core.REGRAS}
        self.anim_set(0)

    def passo_ir(self, i, final=False):
        if self.passo is not None:
            self.anim_set(i, final)

    def titulo(self, i):
        return PASSOS[i]

    def cumul(self, i):
        return sum(len(cl) for _, _, cl in self.et[:max(0, min(i - 1, 5))])

    def zerar_passo(self):
        self.passo = self.anim = self.ev7 = None
        self.pausa = False
        sol = self.sol
        self.sol = sol            # a solução calculada continua visível na grade

    def acao(self, nome):
        if nome == "sair":
            return "quit"
        if nome in ("resolver", "direto"):
            return "solve"
        if nome == "passo" and self.passo is None:
            self.passo_iniciar()
        elif nome in ("passo", "avancar") and self.passo is not None:
            a = self.anim
            if a["t"] < a["dur"]:
                a["t"] = a["dur"]
                self.say("info", "animação concluída; p avança para o próximo passo")
            elif self.passo < 8:
                self.passo_ir(self.passo + 1)
            else:
                self.say("ok", "fim do passo a passo (Esc sai)")
        elif nome == "voltar" and self.passo is not None:
            self.passo_ir(self.passo - 1, final=True)
        elif nome == "pausar" and self.passo is not None:
            self.pausa = not self.pausa
            self.say("info", "animação pausada" if self.pausa else "animação continua")
        elif nome == "repetir" and self.passo is not None:
            self.passo_ir(self.passo)
        elif nome == "vel":
            self.vel = VELOCIDADES[(VELOCIDADES.index(self.vel) + 1) % len(VELOCIDADES)]
            self.say("info", f"velocidade {self.vel:g}×")
        elif nome == "codigo":
            self.ver_codigo = not self.ver_codigo
        elif nome == "sair_passo" and self.passo is not None:
            self.zerar_passo()
            self.say("info", "passo a passo encerrado")
        elif nome == "exemplo":
            atual = "".join(map(str, self.pistas))
            k = next((j for j, nm in enumerate(NOMES) if core.EXEMPLOS[nm] == atual), -1)
            nm = NOMES[(k + 1) % len(NOMES)]
            self.carregar(core.plano(core.ler(core.EXEMPLOS[nm])), nm)
        elif nome == "limpar":
            self.carregar([0] * 81, "vazia")
        return None

    # ------------------------------------------------------------------ grade
    def conf_idx(self):
        return {9 * r + c for _, _, cels in core.conflitos(core.matriz(self.pistas)) for r, c in cels}

    def realce(self, i):
        v = self._v
        if i in v["destaque"]:
            return STRONG
        if self.passo in (None, 0):
            r, c = divmod(i, 9)
            cr, cc = divmod(self.cur, 9)
            if r == cr or c == cc or (r // 3 == cr // 3 and c // 3 == cc // 3):
                return SOFT
        return None

    def grid_lines(self, w):
        v, conf = self._v, self.conf_idx()
        mostra_cursor = self.passo in (None, 0)
        pad = max(0, (w - GW) // 2)
        left, right = BG_ESC + " " * pad, " " * (w - GW - pad)
        sep = fg(MUTED) + BG_ESC + "─" * 9 + "┼" + "─" * 9 + "┼" + "─" * 9
        rows = []
        for r in range(9):
            if r and r % 3 == 0:
                rows.append(left + sep + right)
            s = [left]
            for c in range(9):
                if c and c % 3 == 0:
                    s.append(fg(MUTED) + BG_ESC + "│")
                i = 9 * r + c
                d = self.pistas[i] or v["extra"].get(i, 0)
                txt = f" {d} " if d else " · "
                real = self.realce(i)
                bgs = bgc(real) if real else BG_ESC
                if i == self.cur and mostra_cursor:
                    bgs, col, bold = bgc(ACCENT), fg(BG), BOLD
                elif i in v["erro"]:
                    bgs, col, bold = bgc(mix(BG, ERR, .45)), fg(TEXT), BOLD
                elif i in conf:
                    col, bold = fg(ERR), BOLD
                elif self.pistas[i]:
                    col, bold = fg(TEXT), BOLD
                elif i in v["tent"]:
                    col, bold = fg(ACCENT2), BOLD
                elif d:
                    col, bold = fg(ACCENT), ""
                else:
                    col, bold = fg(MUTED), ""
                s.append(bgs + col + bold + txt + NOBOLD + BG_ESC)
            rows.append("".join(s) + right)
        return rows

    def celula_em(self, x, y):
        gx, gy = self.grid_xy
        dx, dy = x - gx, y - gy
        if not (0 <= dx < GW and 0 <= dy < 11) or dy % 4 == 3:
            return None
        bloco, dentro = divmod(dx, 10)
        if dentro == 9:
            return None
        return 9 * (dy // 4 * 3 + dy % 4) + bloco * 3 + dentro // 3

    def pane_grade(self, w, h):
        v, i = self._v, self.cur
        r, c = divmod(i, 9)
        np_ = sum(1 for x in self.pistas if x)
        if self.passo is not None and self.passo >= 1:
            k, total, feito = self.quadro()
            estado = "pausado" if self.pausa else ("concluído" if feito else "rodando")
            info = fit([(f" {estado} · {k + 1}/{total} · {self.vel:g}×", ACCENT, True)], w)
            linha3 = fit([(f" {np_} pistas · passo {self.passo}/8", MUTED)], w)
        else:
            d = self.sol[i] if self.sol else 0
            est = f"pista {self.pistas[i]}" if self.pistas[i] else (f"resolvida: {d}" if d else "vazia")
            info = fit([(f" {core.celula(r, c)} ", ACCENT, True), (est, TEXT)], w)
            linha3 = fit([(f" {np_} pistas · " + ("resolvida" if self.sol else "pendente"), MUTED)], w)
        ppad = max(0, (w - PW) // 2)
        lines = self.grid_lines(w) + [fit([(" " * ppad + " ".join("1234567890"), ACCENT, True)], w), info, linha3,
                                      fit([(" 0 ou botão direito apagam", MUTED)], w)]
        return lines[:h], f"{np_} pistas"


    # ---------------------------------------------------------------- direita
    def modelo_linhas(self, w):
        np_ = sum(1 for x in self.pistas if x)
        L = [fit([("Modelo lógico", ACCENT, True)], w),
             fit([("x(r,c,d) = célula (r,c) tem o dígito d", MUTED)], w)]
        row = lambda a, b: L.append(fit([(a.ljust(10), MUTED), (b, TEXT)], w))
        row("variáveis", "729")
        for nome in core.REGRAS:
            row(nome, "81 × 37 = 2.997")
        row("pistas", f"{np_} unitárias")
        row("total", n(4 * 2997 + np_))
        return L

    def pane_resultado(self, w, h):
        L = []
        row = lambda a, b, col=TEXT: L.append(fit([(a.ljust(12), MUTED), (str(b), col)], w))
        if self.res and self.sol:
            res = self.res
            L += [fit([("SAT · python-sat (Glucose3, CDCL)", ACCENT, True)], w)]
            row("decisões", n(res["decisoes"]))
            row("propagações", n(res["propagacoes"]))
            row("conflitos", n(res["conflitos"]))
            row("tempo", f"{res['tempo'] * 1000:.0f} ms")
            row("solução", "única" if self.unica else "NÃO única")
            if self.bt:
                L += [" " * w, fit([("Backtracking", ACCENT, True)], w),
                      fit([("nós".ljust(12), MUTED), (n(self.bt["nos"]) + (" (limite)" if self.bt["parou"] else ""), TEXT)], w),
                      fit([("tempo".ljust(12), MUTED), (f"{self.bt['tempo'] * 1000:.0f} ms", TEXT)], w)]
            L.append(" " * w)
        elif self.res:
            L += [fit([("SAT", ACCENT, True), ("  sem solução (UNSAT)", ERR)], w), " " * w]
        else:
            L += wrap("Resolva com s ou clique em Resolver. Para ver o modelo sendo montado, use Passo a passo (p).", w, MUTED)
            L.append(" " * w)
        L += self.modelo_linhas(w)
        return L[:h], "", "Modelo e resultado"

    def pane_passo(self, w, h):
        v, i = self._v, self.passo
        k, total = v["k"], v["total"]
        tipo, texto = core.PROVAS[i]
        np_ = sum(1 for x in self.pistas if x)
        L = [fit([(f"Passo {i}/8 · {PASSOS[i]}", ACCENT, True)], w)]
        dots = [("passos ", MUTED)]
        for j in range(9):
            dots += [(str(j), ACCENT if j <= i else MUTED, j == i, STRONG if j == i else None), (" ", None)]
        L.append(fit(dots, w))
        row = lambda a, b, col=TEXT: L.append(fit([(a.ljust(13), MUTED), (str(b), col)], w))
        desc = {0: f"{np_} pistas lidas da entrada.", 1: "Um átomo x(r,c,d) para cada célula e dígito.",
                6: "Cada pista vira uma cláusula unitária.", 7: "O solver procura uma atribuição que satisfaça Φ.",
                8: "Proibimos a grade achada e resolvemos de novo."}.get(i) or core.REGRAS[list(core.REGRAS)[i - 2]]
        L += wrap(desc, w)
        L.append(fit([("Prova lógica: ", ACCENT, True), (tipo, TEXT, True)], w))
        L += wrap(texto, w, MUTED)
        if i == 1:
            r, c = divmod(k, 9)
            row("variáveis", f"{n(9 * (k + 1))} / 729")
            row(core.celula(r, c), f"x({r + 1},{c + 1},1..9)")
        elif 2 <= i <= 5:
            nome = list(core.REGRAS)[i - 2]
            g = self.gr[nome][k]
            row("grupo", f"{k + 1}/81")
            row("+ cláusulas", n(37 * (k + 1)))
            row("total", n(2997 * (i - 2) + 37 * (k + 1)))
            L += [fit([("ao menos um: ", MUTED), (core.texto_clausula(g), ACCENT)], w),
                  fit([("no máximo um: ", MUTED), (core.texto_clausula([-g[0], -g[1]]), ACCENT)], w)]
        elif i == 6:
            cls = self.et[4][2]
            row("pista", f"{k + 1}/{len(cls)}" if cls else "nenhuma")
            row("total", n(11988 + (k + 1 if cls else 0)))
            if cls:
                L.append(fit([("cláusula: ", MUTED), (core.texto_clausula(cls[k]), ACCENT)], w))
        elif i == 7:
            ev = v["ev"]
            st = ev["stats"]
            L += wrap(ev["texto"], w, COR_EVENTO[ev["tipo"]], True)
            row("deduzidas", n(st["deduzidas"]))
            row("decisões", n(st["decisoes"]))
            row("conflitos", f"{n(st['conflitos'])} · retrocessos {n(st['retrocessos'])}")
            if v["feito"] and ev["tipo"] == "fim":
                ok = ev.get("solucao") == (self.res or {}).get("solucao")
                row("Glucose", "mesma grade (solve)" if ok else "outra grade válida", ACCENT if ok else ERR)
        else:
            if k < 81:
                r, c = divmod(k, 9)
                row("cláusula", f"{k + 1}/81 literais")
                L.append(fit([("último: ", MUTED), (core.texto_lit(core.bloqueio(self.g)[k]), ACCENT)], w))
            else:
                row("resultado", "UNSAT: solução única" if self.unica else "SAT: existe outra solução", ACCENT)
        return L[:h], f"{k + 1}/{total} · {self.vel:g}×" + (" · pausado" if self.pausa else "")

    def linha_codigo(self, num, txt, w, ativo=False):
        cod, sep, com = txt.partition("#")
        cod = cod.rstrip()
        sep = "  #" if sep else ""
        prefix = f"{num:>3} "
        room = w - len(prefix)
        if len(cod) > room:
            cod, sep, com = cod[:room - 1] + "…", "", ""
        elif len(cod) + len(sep) + len(com) > room:
            com = com[:max(0, room - len(cod) - len(sep) - 1)] + "…"
        bg = BTN if ativo else None
        pad = " " * max(0, room - len(cod) - len(sep) - len(com))
        return fit([(prefix, MUTED, False, bg), (cod, TEXT, ativo, bg), (sep + com, MUTED, False, bg), (pad, None, False, bg)], w)

    def pane_codigo(self, w, h):
        i, ev = self.passo, self._v["ev"]
        if i == 7:
            tipo = ev["tipo"] if ev else "propagar"
            itens = core.CODIGO_SOLVER[tipo]
        else:
            tipo, itens = None, core.CODIGO.get(i, [])
        L = []
        for func, ini, n_ in itens:
            linhas = core.trecho(func, ini, n_)
            L.append(fit([(f"sudoku_sat.py:{linhas[0][0]} · {func}()", ACCENT, True)], w))
            L += [self.linha_codigo(num, txt, w, ativo=(i == 7 and j == 0)) for j, (num, txt) in enumerate(linhas)]
        return L[:h], (f"evento: {tipo}" if tipo else "")


    # ----------------------------------------------------------- barras/desenho
    def header_bar(self, w):
        title = "◆ SUDOKU·SAT"
        tail = "  lógica proposicional · python-sat" if len(title) + 36 <= w else ""
        parts = [(ch, mix(ACCENT, ACCENT2, k / max(1, len(title) - 1)), True) for k, ch in enumerate(title)]
        return fit(parts + [(tail, MUTED)], w)

    def status_line(self, w):
        kind, text = self.msg
        col = {"ok": ACCENT, "err": ERR}.get(kind, TEXT)
        return fit([(" " + text, col)], w)

    def toolbar(self, w, y):
        if self.passo is None:
            btns = [("resolver", "Resolver", "s", True), ("passo", "Passo a passo", "p", False),
                    ("exemplo", "Exemplo", "e", False), ("limpar", "Limpar", "x", False), ("sair", "Sair", "q", False)]
            prio = ["resolver", "sair", "passo", "exemplo", "limpar"]
        else:
            btns = [("voltar", "Voltar", "b", False), ("avancar", "Avançar", "p", True),
                    ("pausar", "Continuar" if self.pausa else "Pausar", "esp", False),
                    ("repetir", "Repetir", "r", False), ("vel", f"Veloc. {self.vel:g}×", "v", False)]
            if not self.empilhado():
                btns.append(("codigo", "Código" if not self.ver_codigo else "Passo", "c", False))
            btns += [("sair_passo", "Fechar", "Esc", False), ("sair", "Sair", "q", False)]
            prio = ["avancar", "voltar", "pausar", "codigo", "sair_passo", "repetir", "vel", "sair"]
        width = lambda b: len(b[1]) + len(b[2]) + 5
        chosen = []
        for k in prio:
            cand = [b for b in btns if b[0] in chosen or b[0] == k]
            if sum(width(b) for b in cand) + len(cand) - 1 <= w:
                chosen.append(k)
        parts, x = [], 0
        for b in (b for b in btns if b[0] in chosen):
            if parts:
                parts.append((" ", None))
                x += 1
            label = f" {b[1]} ({b[2]}) "
            parts.append((label, BG if b[3] else TEXT, True, ACCENT if b[3] else BTN))
            self.areas.append((x, y, x + len(label), y + 1, ("btn", b[0])))
            x += len(label)
        return fit(parts, w)


    def box(self, x0, y0, w, h, title, lines, foc, footer=""):
        f = 1.0 if foc else 0.5

        def g(x, y):
            t = 0.85 * x / max(1, self.W - 1) + 0.15 * y / max(1, self.H - 1)
            return fg(mix(BG, mix(ACCENT, ACCENT2, min(1.0, t)), f))

        seg = "─ " + title + " "
        top = [g(x0, y0) + "╭"]
        for i in range(w - 2):
            top.append(g(x0 + 1 + i, y0) + (BOLD if 1 <= i < len(seg) else "") + (seg[i] if i < len(seg) else "─") + NOBOLD)
        top.append(g(x0 + w - 1, y0) + "╮")
        rows = ["".join(top)]
        for j in range(h - 2):
            body = lines[j] if j < len(lines) else " " * (w - 2)
            rows.append(g(x0, y0 + 1 + j) + "│" + body + g(x0 + w - 1, y0 + 1 + j) + "│")
        fs = ("┤ " + footer + " ├")[: w - 4] if footer else ""
        bot = ["╰"]
        for i in range(w - 2):
            k = i - (w - 3 - len(fs))
            bot.append(g(x0 + 1 + i, y0 + h - 1) + (fs[k] if 0 <= k < len(fs) else "─"))
        bot.append(g(x0 + w - 1, y0 + h - 1) + "╯")
        return rows + ["".join(bot)]

    def empilhado(self):
        return self.H - 3 >= 22

    def compose(self):
        W, H = self.W, self.H
        self.areas = []
        self._v = self.vista()
        if W < self.MIN_W or H < self.MIN_H:
            rows = [fit([(f"aumente a janela (mínimo {self.MIN_W}x{self.MIN_H})", MUTED)], W)] + [" " * W] * (H - 1)
            return [BG_ESC + r + RESET for r in rows[:H]]
        if W < self.FULL_W or H < self.FULL_H:                      # compacto: só a grade
            self.grid_xy = (max(0, (W - GW) // 2), 0)
            rows = self.grid_lines(W)
            rows += [" " * W] * (H - 2 - len(rows))
            rows += [self.status_line(W), self.toolbar(W, H - 1)]
            return [BG_ESC + r + RESET for r in rows]
        ht, L = H - 3, 35
        R = W - L
        pad = max(0, (L - 2 - GW) // 2)
        self.grid_xy = (1 + pad, 2)
        ln, ft = self.pane_grade(L - 2, ht - 2)
        left = self.box(0, 1, L, ht, "Grade", ln, True, ft)
        if ht - 2 >= 12:                                            # paleta de dígitos clicável
            px = 1 + max(0, (L - 2 - PW) // 2)
            for k in range(10):
                self.areas.append((px + 2 * k, 13, px + 2 * k + 2, 14, ("digit", (k + 1) % 10)))
        if self.passo is None:
            ln, ft, title = self.pane_resultado(R - 2, ht - 2)
            right = self.box(L, 1, R, ht, title, ln, False, ft)
        elif self.empilhado():                                      # passo a passo: info em cima, código embaixo
            hb = 12 if ht >= 26 else 10
            ln, ft = self.pane_passo(R - 2, ht - hb - 2)
            top = self.box(L, 1, R, ht - hb, "Passo a passo", ln, True, ft)
            ln, ft = self.pane_codigo(R - 2, hb - 2)
            right = top + self.box(L, 1 + ht - hb, R, hb, "Código usado", ln, True, ft)
        else:                                                       # janela baixa: alterna com a tecla c
            ln, ft = self.pane_codigo(R - 2, ht - 2) if self.ver_codigo else self.pane_passo(R - 2, ht - 2)
            right = self.box(L, 1, R, ht, "Código usado" if self.ver_codigo else "Passo a passo", ln, True, ft)
        if self.passo is not None:                                   # números dos passos clicáveis
            for k in range(9):
                self.areas.append((L + 1 + 7 + 2 * k, 3, L + 1 + 7 + 2 * k + 2, 4, ("passo", k)))
        rows = [self.header_bar(W)] + [left[j] + right[j] for j in range(ht)]
        rows += [self.status_line(W), self.toolbar(W, H - 1)]
        return [BG_ESC + r + RESET for r in rows]


    def draw(self, term):
        rows = self.compose()
        buf = [f"\x1b[{i + 1};1H{BG_ESC}\x1b[K{r}" for i, r in enumerate(rows) if i >= len(self.prev) or self.prev[i] != r]
        self.prev = rows
        if buf:
            term.write("".join(buf))

    # ----------------------------------------------------------------- entrada
    def tecla(self, k):
        r, c = divmod(self.cur, 9)
        if k in ("q", "ctrl-c"):
            return "quit"
        if self.passo is not None:
            passo_k = {"p": "avancar", "enter": "avancar", "b": "voltar", " ": "pausar", "r": "repetir",
                       "c": "codigo", "esc": "sair_passo"}
            if k in passo_k:
                return self.acao(passo_k[k])
        if k == "v":
            return self.acao("vel")
        if k in ("up", "k"):
            r = max(0, r - 1)
        elif k in ("down", "j"):
            r = min(8, r + 1)
        elif k in ("left", "h"):
            c = max(0, c - 1)
        elif k in ("right", "l"):
            c = min(8, c + 1)
        elif len(k) == 1 and k in "123456789":
            self.set_cell(self.cur, int(k))
        elif k in ("0", "backspace", "delete", " "):
            self.set_cell(self.cur, 0)
        elif k == "enter":
            return self.acao("resolver")
        elif k in ("s", "p", "e", "x"):
            return self.acao({"s": "resolver", "p": "passo", "e": "exemplo", "x": "limpar"}[k])
        self.cur = 9 * r + c
        return None

    def mouse(self, kind, x, y):
        i = self.celula_em(x, y)
        if i is not None:
            self.cur = i
            if kind == "right":
                self.set_cell(i, 0)
            return None
        if kind != "left":
            return None
        for x0, y0, x1, y1, act in reversed(self.areas):
            if x0 <= x < x1 and y0 <= y < y1:
                if act[0] == "digit":
                    self.set_cell(self.cur, act[1])
                elif act[0] == "passo":
                    self.passo_ir(act[1])
                else:
                    return self.acao(act[1])
        return None

    def dispatch(self, term, k):
        if k.startswith("mouse:"):
            _, kind, x, y = k.split(":")
            act = self.mouse(kind, int(x), int(y))
        else:
            act = self.tecla(k)
        if act == "quit":
            return True
        if act == "solve":
            self.passo = self.anim = self.ev7 = None
            self.say("info", "resolvendo…")
            self.draw(term)
            self.resolver()
        return False

    def run(self):
        with Terminal(mouse=self.mouse_on) as term:
            term.set_bg(BG)
            dirty, pending, ultimo = True, [], time.perf_counter()
            while True:
                size = term.size()
                if size != (self.W, self.H):
                    self.W, self.H = size
                    self.prev = []
                    term.write(BG_ESC + "\x1b[2J")
                    dirty = True
                for k in pending:
                    if self.dispatch(term, k):
                        return
                    dirty = True
                pending = []
                agora = time.perf_counter()
                if self.tick(agora - ultimo):
                    dirty = True
                ultimo = agora
                if dirty:
                    self.draw(term)
                    dirty = False
                pending = term.read_keys(0.03 if self.animando() else 0.25)
                if not self.animando():
                    ultimo = time.perf_counter()



def main(argv):
    if not sys.stdout.isatty():
        print("O SudokuSAT precisa de um terminal interativo. Para texto simples: python sudoku_sat.py")
        return 1
    try:
        App(mouse="--sem-mouse" not in argv).run()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
