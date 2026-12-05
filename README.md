# SudokuSAT

Resolve qualquer sudoku 9×9 traduzindo as regras para **lógica proposicional (CNF)** e entregando a fórmula ao
solver SAT **python-sat** (Glucose). O app de terminal **roda o código passo a passo**: cada etapa executa de verdade,
mostra o trecho do código usado e o tipo de prova lógica que ela representa, e o solver vai deduzindo célula por
célula em vez de resolver de uma vez. Funciona com teclado e com **mouse**.

Atividade de **Lógica para Computação** (UFC Quixadá): modelar o sudoku em SAT e resolver a grade do enunciado.
Vídeo de apresentação: https://youtu.be/_IpbRrAsEqE

## Executar

Requisitos: Python 3.9+ e internet na primeira execução (o inicializador cria um ambiente `.venv` e instala o
`python-sat`). Use um terminal com cores 24 bits (Windows Terminal, GNOME Terminal, kitty, iTerm2...).

| Sistema | Comando |
|---|---|
| Linux / macOS | `./executar.sh` (se der "permissão negada": `chmod +x executar.sh` ou `sh executar.sh`) |
| Windows | `executar.bat` (duplo clique ou no terminal) |

Variações (as mesmas nos dois inicializadores):

```
executar.sh                abre o app
executar.sh --sem-mouse    abre o app sem capturar o mouse (permite selecionar texto)
executar.sh passo          passo a passo em texto, com a mesma animação: Enter avança
executar.sh texto          resolve a grade do enunciado e imprime
executar.sh texto dificil  outro exemplo; também aceita 81 dígitos (0 ou . = vazio)
```

Sem os inicializadores: `pip install -r requirements.txt` e depois `python app.py` ou `python sudoku_sat.py`.

## Usando o app

Cada ação tem tecla e botão. Clique nos botões da barra inferior ou use o teclado.

| Ação | Teclado | Mouse |
|---|---|---|
| Escolher a célula | setas ou `h` `j` `k` `l` | clique na célula |
| Digitar uma pista | `1`–`9` | clique no dígito da paleta |
| Apagar | `0`, `Backspace` | `0` da paleta ou botão direito na célula |
| **Resolver** de uma vez | `s` ou `Enter` | botão **Resolver** |
| **Passo a passo** | `p` | botão **Passo a passo** |
| Avançar (1º toque conclui a animação, 2º vai ao próximo passo) | `p` ou `Enter` | **Avançar** |
| Voltar / repetir o passo | `b` / `r` | **Voltar** / **Repetir** |
| Pausar e continuar a animação | `Espaço` | **Pausar** |
| Velocidade (0,5× 1× 2× 4×) | `v` | **Veloc.** |
| Pular para um passo | | clique no número de 0 a 8 |
| Alternar passo e código (janelas baixas) | `c` | **Código** |
| Sair do passo a passo | `Esc` | **Fechar** |
| Próximo exemplo / limpar / sair | `e` / `x` / `q` | **Exemplo** / **Limpar** / **Sair** |

Ao resolver: pistas em branco rosado, dígitos inferidos pelo solver em salmão e conflitos em vermelho. Se as pistas
se contradizem, o app diz quais células repetem o dígito; se não há solução, diz o que fazer.

## Passo a passo: código e prova de cada etapa

Cada passo executa o código de `sudoku_sat.py` e mostra três coisas: o **trecho real** (com o número da linha), o
**tipo de prova lógica** que a etapa representa e o **movimento** da execução.

| Passo | Código usado | Tipo de prova lógica | O que se move |
|---|---|---|---|
| 0 Entrada | `ler()` | **Premissas**: as pistas são fatos dados | as pistas lidas |
| 1 Variáveis | `v()`, `texto_lit()` | **Linguagem** (sem prova): o vocabulário `x(r,c,d)` | o contador de variáveis sobe a 729, célula a célula |
| 2 a 5 Regras | `grupo()`, `exatamente_um()` | **Axiomas**: "ao menos um" é uma disjunção, "no máximo um" é exclusão mútua par a par | os 81 grupos da regra são varridos na grade, com a cláusula real e o total de cláusulas |
| 6 Pistas | `etapas()` | **Premissas**: Φ = regras ∧ pistas | cada pista vira uma cláusula unitária |
| 7 Solver SAT | `rodar_solver()` (trecho muda com o evento) | **Resolução unitária e análise de casos**: propagar força um literal; decidir abre um caso; o conflito deriva a cláusula vazia e refuta o caso | as células aparecem na ordem em que são deduzidas; decisões, conflitos e retrocessos têm cor própria |
| 8 Unicidade | `bloqueio()`, `unica()` | **Refutação** (redução ao absurdo): Φ ∧ ¬solução é UNSAT | a cláusula de bloqueio é montada literal a literal |

No passo 7 o painel de código troca de trecho a cada evento: `propagar`, `decidir`, `conflito`, `voltar` e `fim`.

**Como o passo 7 funciona:** o Glucose não deixa pausar a busca por dentro. Por isso `rodar_solver()` conduz um DPLL
em cima do `propagate()` do python-sat: as regras entram como cláusulas, as pistas como hipóteses e cada chamada
devolve os literais forçados na ordem real da dedução. Ao fim, o app compara a grade com a do `solve()` do Glucose
("mesma grade"). Os números do Glucose (decisões, propagações, conflitos) aparecem no resultado e podem diferir dos
do passo 7, porque o CDCL escolhe e aprende de outro jeito.

Na grade do enunciado a propagação sozinha resolve tudo: 51 células deduzidas, nenhuma decisão. Na grade difícil
aparecem decisões, conflitos e retrocessos de verdade.

Varredura de uma regra (passo 3, na grade do enunciado):

```
◆ SUDOKU·SAT  lógica proposicional · python-sat
╭─ Grade ─────────────────────────╮╭─ Passo a passo ─────────────────────────────────────────────────────────╮
│   5  3  · │ ·  7  · │ ·  ·  ·   ││Passo 3/8 · Regra: linha                                                 │
│   6  ·  · │ 1  9  5 │ ·  ·  ·   ││passos 0 1 2 3 4 5 6 7 8                                                 │
│   ·  9  8 │ ·  ·  · │ ·  6  ·   ││cada dígito aparece exatamente uma vez em cada linha                     │
│  ─────────┼─────────┼─────────  ││Prova lógica: Axiomas (restrições)                                       │
│   8  ·  · │ ·  6  · │ ·  ·  3   ││Mesma forma 'exatamente um', agora sobre as 9 células de cada linha: cada│
│   4  ·  · │ 8  ·  3 │ ·  ·  1   ││dígito aparece uma vez por linha.                                        │
│   7  ·  · │ ·  2  · │ ·  ·  6   ││grupo        27/81                                                       │
│  ─────────┼─────────┼─────────  ││+ cláusulas  999                                                         │
│   ·  6  · │ ·  ·  · │ 2  8  ·   ││total        3.996                                                       │
│   ·  ·  · │ 4  1  9 │ ·  ·  5   ││ao menos um: (x(3,1,9) ∨ x(3,2,9) ∨ … ∨ x(3,9,9))                        │
│   ·  ·  · │ ·  8  · │ ·  7  9   ││no máximo um: (¬x(3,1,9) ∨ ¬x(3,2,9))                                    │
│       1 2 3 4 5 6 7 8 9 0       ││                                                                         │
│ rodando · 27/81 · 1×            ││                                                                         │
│ 30 pistas · passo 3/8           ││                                                                         │
│ 0 ou botão direito apagam       ││                                                                         │
│                                 │╰──────────────────────────────────────────────────────────┤ 27/81 · 1× ├─╯
│                                 │╭─ Código usado ──────────────────────────────────────────────────────────╮
│                                 ││sudoku_sat.py:135 · grupo()                                              │
│                                 ││135 if nome == "linha":                                                  │
│                                 ││136     return [v(r, k, d) for k in R]                                   │
│                                 ││sudoku_sat.py:124 · exatamente_um()                                      │
│                                 ││124 def exatamente_um(lits):                                             │
│                                 ││125     yield list(lits)                                                 │
│                                 ││126     for a, b in combinations(lits, 2):                               │
│                                 ││127         yield [-a, -b]                                               │
│                                 ││                                                                         │
│                                 ││                                                                         │
╰───────────────────┤ 30 pistas ├─╯╰─────────────────────────────────────────────────────────────────────────╯
 passo 3/8: Regra: linha · 5.994 cláusulas até aqui
 Voltar (b)   Avançar (p)   Pausar (esp)   Repetir (r)   Veloc. 1× (v)   Fechar (Esc)   Sair (q)
```

Solver rodando na grade difícil, num quadro de conflito (a decisão em aberto aparece, o painel de código mostra o
trecho do conflito):

```
◆ SUDOKU·SAT  lógica proposicional · python-sat
╭─ Grade ─────────────────────────╮╭─ Passo a passo ─────────────────────────────────────────────────────────╮
│   8  ·  · │ ·  ·  · │ ·  ·  ·   ││Passo 7/8 · Solver SAT                                                   │
│   ·  ·  3 │ 6  ·  · │ ·  ·  1   ││passos 0 1 2 3 4 5 6 7 8                                                 │
│   ·  7  · │ ·  9  · │ 2  ·  ·   ││O solver procura uma atribuição que satisfaça Φ.                         │
│  ─────────┼─────────┼─────────  ││Prova lógica: Resolução unitária e análise de casos                      │
│   ·  5  · │ ·  ·  7 │ ·  ·  ·   ││Propagar é resolução unitária: sobrou um literal, ele é forçado. Decidir │
│   ·  ·  · │ ·  4  5 │ 7  ·  ·   ││abre um caso (DPLL). Conflito deriva a cláusula vazia, refuta o caso e   │
│   ·  ·  · │ 1  ·  · │ ·  3  ·   ││volta.                                                                   │
│  ─────────┼─────────┼─────────  ││conflito: cláusula vazia, este caso está refutado                        │
│   ·  ·  1 │ ·  ·  · │ 5  6  8   ││deduzidas    5                                                           │
│   ·  ·  8 │ 5  ·  · │ 3  1  ·   ││decisões     6                                                           │
│   ·  9  · │ ·  ·  · │ 4  2  ·   ││conflitos    3 · retrocessos 2                                           │
│       1 2 3 4 5 6 7 8 9 0       ││                                                                         │
│ rodando · 16/873 · 1×           ││                                                                         │
│ 21 pistas · passo 7/8           ││                                                                         │
│ 0 ou botão direito apagam       ││                                                                         │
│                                 │╰─────────────────────────────────────────────────────────┤ 16/873 · 1× ├─╯
│                                 │╭─ Código usado ──────────────────────────────────────────────────────────╮
│                                 ││sudoku_sat.py:256 · rodar_solver()                                       │
│                                 ││256 else:  # [conflito] cláusula vazia                                   │
│                                 ││257     st["conflitos"] += 1                                             │
│                                 ││258     ult = decode(pilha[-1][0]) if pilha else None                    │
│                                 ││259     yield evento("conflito", ult[0] * 9 + ult[1] if ult else None, N…│
│                                 ││260                  "conflito: cláusula vazia, este caso está refutado")│
│                                 ││                                                                         │
│                                 ││                                                                         │
│                                 ││                                                                         │
│                                 ││                                                                         │
╰───────────────────┤ 21 pistas ├─╯╰────────────────────────────────────────────────────┤ evento: conflito ├─╯
 passo 7/8: Solver SAT · 12.009 cláusulas até aqui
 Voltar (b)   Avançar (p)   Pausar (esp)   Repetir (r)   Veloc. 1× (v)   Fechar (Esc)   Sair (q)
```

## Modelo lógico

Variável `x(r,c,d)`: a célula (r,c) contém o dígito d. São 9 × 9 × 9 = **729 variáveis**.

Toda regra tem a mesma forma, "exatamente um" sobre 9 variáveis: uma cláusula "ao menos um" (`x₁ ∨ … ∨ x₉`) mais
36 cláusulas "no máximo um" (`¬xᵢ ∨ ¬xⱼ`), 37 no total.

| Regra | Grupos | Cláusulas |
|---|---|---|
| Cada célula tem um dígito | 81 | 2.997 |
| Cada dígito uma vez por linha | 81 | 2.997 |
| Cada dígito uma vez por coluna | 81 | 2.997 |
| Cada dígito uma vez por bloco 3×3 | 81 | 2.997 |
| Pistas da grade do enunciado | 30 | 30 |
| **Total** | | **12.018** |

**Unicidade:** depois da primeira solução, uma cláusula nova a proíbe e o solver roda de novo.

## Pontes com o curso

* **Teoria da Computação:** SAT é NP-completo (Cook–Levin). Conferir uma grade é polinomial; achá-la, em geral, não.
  O sudoku generalizado n²×n² é NP-completo.
* **Algoritmos:** o app mostra decisões, propagações e conflitos do SAT ao lado dos nós de um backtracking simples.
  O Glucose usa CDCL, que acrescenta aprendizado de cláusulas ao esquema DPLL (propagação, decisão, retrocesso).
* **Engenharia de Software:** resolução de dependências e verificação de configurações também são codificadas como SAT.

## Estrutura

```
sudoku_sat.py     # núcleo: modelo, solver, solver por eventos, unicidade, backtracking, passo a passo em texto
app.py            # interface de terminal (teclado, mouse, animação, painel de código)
terminal.py       # entrada e saída do terminal, cores 24 bits e mouse
tests/            # python -m unittest discover -s tests -v
executar.sh       # inicializador Linux/macOS
executar.bat      # inicializador Windows
ROTEIRO.md        # roteiro do vídeo de apresentação
```

## Testes

```bash
python -m unittest discover -s tests -v
```

Cobrem o modelo (contagens e grupos), a resolução do enunciado e de uma grade difícil, unicidade, conflitos,
backtracking (4.208 nós no enunciado), o solver por eventos (sem decisões no enunciado; com decisões, conflitos e
retrocessos na grade difícil; refutação na unicidade), o código e a prova de cada passo, a animação (pausa,
velocidade, avançar, voltar, repetir), a resolução que **não aparece de uma vez**, o leitor de teclado e mouse e a
largura exata de cada linha da interface em vários tamanhos de janela, passos e quadros.

## Compatibilidade

* Linux e macOS: testado em Linux, incluindo teclas, cliques do mouse e a animação ao vivo.
* Windows: o mouse depende do Windows Terminal (ou de um console com entrada VT). Em consoles antigos o app abre só
  com teclado. Esse caminho não foi executado em Windows durante o desenvolvimento; se o mouse não responder, use
  `executar.bat --sem-mouse`.
* Com o mouse ligado o terminal não seleciona texto; segure `Shift` ao arrastar ou use `--sem-mouse`.
* O painel de código ao lado do passo precisa de uns 25 linhas de altura; em janelas mais baixas use `c` para
  alternar. Abaixo de 76×17 só a grade e a barra de botões aparecem; abaixo de 29×13 o app pede para aumentar.

## Referências

* S. Cook, *The complexity of theorem-proving procedures*, 1971.
* I. Lynce, J. Ouaknine, *Sudoku as a Satisfiability Problem*, 2006.
* Documentação do PySAT: https://pysathq.github.io

## Autoria

Implementação própria, escrita a partir do modelo descrito acima; as referências são conceituais.
