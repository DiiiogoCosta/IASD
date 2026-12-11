from fractions import Fraction

import search

class CRSproblem(search.Problem):

    def __init__(self):
        self.initial = None
        self.S = None
        self.N = None
        self.tasks = []


    def result(self, state, action):
        """Returns the state that results from executing the given action
        in the given state"""
        i, u, v = action
        new_state_list = list(state)
        try:
            new_state_list[i] = (u, v)
        except IndexError as exc:
            raise IndexError("i da ação deve estar dentro do tamanho do state") from exc
        return tuple(new_state_list)

    def actionCabe(self, state, i, u, v):
        a, p, s, w = self.tasks[i]
        for j in range(self.N):
            if state[j] != (-1, -1):
                uj, vj = state[j]
                pj, sj = self.tasks[j][1], self.tasks[j][2]

                if u < uj + pj and uj < u + p and v < vj + sj and vj < v + s:
                    return False
        return True

    def actions(self, state):
        return self._acoes(state, extra=False)

    def _acoes(self, state, extra):
        actions = []
        agendadas = sorted(
            (v, v + s, u, u + p)
            for (u, v), (_, p, s, _) in zip(state, self.tasks)
            if u >= 0
        )
        fins = sorted({fim for _, _, _, fim in agendadas})
        tarefas_iguais = set()

        for i, tarefa in enumerate(self.tasks):
            if state[i] != (-1, -1) or tarefa in tarefas_iguais:
                continue
            tarefas_iguais.add(tarefa)
            a, p, s, _ = tarefa
            for u in [a] + [fim for fim in fins if fim > a]:
                v = 0
                fim_tarefa = u + p
                antes = len(actions)
                for esquerda, direita, inicio, fim in agendadas:
                    if u < fim and inicio < fim_tarefa:
                        if esquerda - v >= s:
                            actions.append((i, u, v))
                            if extra and esquerda - s != v:
                                actions.append((i, u, esquerda - s))
                        if direita > v:
                            v = direita
                if self.S - v >= s:
                    actions.append((i, u, v))
                    if extra and agendadas and self.S - s != v:
                        actions.append((i, u, self.S - s))
                if len(actions) > antes:
                    break

        teto = getattr(self, "_teto", None)
        if teto is None:
            return actions

        custo_estado = sum(
            w * (u + p - a)
            for (u, _), (a, p, _, w) in zip(state, self.tasks)
            if u >= 0
        )
        acoes_validas = []
        for acao in actions:
            filho = self.result(state, acao)
            if filho in self._gerados:
                continue
            self._gerados.add(filho)
            custo = self.path_cost(custo_estado, state, acao, filho)
            if custo < teto and custo + self._estimativa(filho) < teto:
                acoes_validas.append(acao)
        return acoes_validas

    def goal_test(self, state):
        """Returns True if the state is a goal"""
        for s in state:
            if s == (-1, -1):
                return False
        return True

    def path_cost(self, c, state1, action, state2):
        """Returns the cost of a path that arrives at state2 from state1
        via action, assuming cost c to get up to state1"""
        i, u, v = action
        a, p, _, w = self.tasks[i]
        return c + w * (u + p - a)

    def _plano_inicial(self):
        """Build feasible schedules using different task orders."""
        regras = (
            lambda a, p, s, w, u, v: (u, -w, -s, v),
            lambda a, p, s, w, u, v: (u + p, -w, -s, v),
            lambda a, p, s, w, u, v: (-w, u, -s, v),
            lambda a, p, s, w, u, v: (-Fraction(w, p), u, -s, v),
            lambda a, p, s, w, u, v: (-s, u, -w, v),
            lambda a, p, s, w, u, v: (w * (u + p - a), -s, v),
        )
        melhor = None
        teto = None
        for regra in regras:
            estado = self.initial
            while not self.goal_test(estado):
                acao = min(
                    self.actions(estado),
                    key=lambda x: regra(*self.tasks[x[0]], x[1], x[2]),
                )
                estado = self.result(estado, acao)
            custo = self.cost(estado)
            if teto is None or custo < teto:
                teto, melhor = custo, estado
        return melhor, teto

    def _melhorar_plano(self, plano, teto):
        """Try to improve the initial schedule using a limited frontier."""
        fronteira = [(self.initial, 0)]
        vistos = set()
        for profundidade in range(self.N):
            candidatos = []
            for estado, custo in fronteira:
                for i, u, v in self._acoes(estado, extra=True):
                    filho = self.result(estado, (i, u, v))
                    if filho in vistos:
                        continue
                    vistos.add(filho)
                    a, p, _, w = self.tasks[i]
                    g = custo + w * (u + p - a)
                    f = g + self._estimativa(filho)
                    if f >= teto:
                        continue
                    if profundidade + 1 == self.N:
                        plano, teto = filho, g
                    else:
                        candidatos.append((f, g, filho))
            if not candidatos:
                break
            candidatos.sort(key=lambda item: (item[0], item[1]))
            fronteira = [(estado, g) for _, g, estado in candidatos[:24]]
        return plano, teto

    def solve(self):
        """Call A* to find a schedule cheaper than the initial one."""
        self._hcache.clear()
        plano, teto = self._plano_inicial()
        if self._estimativa(self.initial) < teto:
            plano, teto = self._melhorar_plano(plano, teto)
        self._hcache.clear()
        self._teto = teto
        self._gerados = {self.initial}
        try:
            astar = getattr(search, "astar_tree_search", search.astar_search)
            node = astar(self)
        finally:
            self._teto = None
            self._gerados.clear()
        return self._trocar_tarefas(list(plano if node is None else node.state))

    def _trocar_tarefas(self, plano):
        """Reassign tasks of equal duration and size to compatible slots."""
        grupos = {}
        for i, (_, p, s, _) in enumerate(self.tasks):
            grupos.setdefault((p, s), []).append(i)

        novo = plano.copy()
        for grupo in grupos.values():
            if len(grupo) < 2:
                continue
            restantes = set(grupo)
            for u, v in sorted(plano[i] for i in grupo):
                i = max(
                    (j for j in restantes if self.tasks[j][0] <= u),
                    key=lambda j: (self.tasks[j][3], -j),
                )
                novo[i] = (u, v)
                restantes.remove(i)
        return novo if self.cost(novo) < self.cost(plano) else plano

    def load(self, fh):
        """Loads a problem from the opened file object fh."""
        lines = (
            line.strip()
            for line in fh
            if line.strip() and not line.startswith("#")
        )

        try:
            header = next(lines).split()
        except StopIteration as exc:
            raise ValueError("O ficheiro não contem o cabeçalho S N") from exc

        if len(header) != 2:
            raise ValueError("O cabeçalho deve conter exatamente S e N")

        try:
            cores, task_count = map(int, header)
        except ValueError as exc:
            raise ValueError("S e N devem ser inteiros") from exc

        if cores <= 0 or task_count < 0:
            raise ValueError("S deve ser positivo e N não pode ser negativo")

        tasks = []
        for index in range(task_count):
            try:
                values = next(lines).split()
            except StopIteration as exc:
                raise ValueError(f"Falta a tarefa {index}") from exc

            if len(values) != 4:
                raise ValueError(f"A tarefa {index} deve conter a, p, s e w")

            try:
                arrival, processing, size, weight = map(int, values)
            except ValueError as exc:
                raise ValueError(f"A tarefa {index} deve conter inteiros") from exc

            if arrival < 0 or processing <= 0 or size < 1 or size > cores or weight <= 0:
                raise ValueError(f"A tarefa {index} tem valores inválidos")

            tasks.append((arrival, processing, size, weight))

        if next(lines, None) is not None:
            raise ValueError("O ficheiro contem mais tarefas do que N")

        self.S = cores
        self.N = task_count
        self.initial = ((-1, -1),)*self.N
        self.tasks = tasks
        self._hcache = {}
        self._pares_incompativeis = [
            (i, j)
            for i, (_, _, si, _) in enumerate(tasks)
            for j in range(i)
            if si + tasks[j][2] > cores
        ]
        self._ordem_peso = [0] * task_count
        ordem = sorted(
            range(task_count),
            key=lambda i: Fraction(tasks[i][3], tasks[i][1]),
            reverse=True,
        )
        for posicao, i in enumerate(ordem):
            self._ordem_peso[i] = posicao
        self._ordem_fila = sorted(
            (i for i, (_, _, s, _) in enumerate(tasks) if 2 * s > cores),
            key=lambda i: Fraction(tasks[i][3], tasks[i][1]),
            reverse=True,
        )
        self._ordem_area = sorted(
            range(task_count),
            key=lambda i: Fraction(tasks[i][3], tasks[i][1] * tasks[i][2]),
            reverse=True,
        )

    def cost(self, sol):
        """Compute cost of solution sol."""
        total = 0
        for index, (arrival, processing, _size, weight) in enumerate(self.tasks):
            start_time, _start_core = sol[index]
            completion = start_time + processing
            total += weight * (completion - arrival)
        return total

    def h(self, node):
        """Estimate the remaining weighted flow time.

        Use the earliest feasible starts, serial queues of incompatible
        tasks, disjoint pairs, and the total core capacity. Keep the
        largest lower bound in the cache for each state.
        """
        return self._estimativa(node.state)

    def _estimativa(self, estado):
        valor = self._hcache.get(estado)
        if valor is not None:
            return valor

        ocupadas = sorted(
            (v, v + s, u, u + p)
            for (u, v), (_, p, s, _) in zip(estado, self.tasks)
            if u >= 0
        )
        fins = sorted({fim for _, _, _, fim in ocupadas})
        inicios_por_tipo = {}
        inicios = {}
        base = base_grandes = 0
        for i, (a, p, s, w) in enumerate(self.tasks):
            if estado[i][0] >= 0:
                continue
            tipo = (a, p, s)
            if tipo not in inicios_por_tipo:
                for t in [a] + [fim for fim in fins if fim > a]:
                    v = 0
                    fim_tarefa = t + p
                    for esquerda, direita, inicio, fim in ocupadas:
                        if t < fim and inicio < fim_tarefa:
                            if v + s <= esquerda:
                                break
                            if direita > v:
                                v = direita
                    if v + s <= self.S:
                        inicios_por_tipo[tipo] = t
                        break
            u = inicios[i] = inicios_por_tipo[tipo]
            custo = w * (u + p - a)
            base += custo
            if 2 * s > self.S:
                base_grandes += custo

        grandes = [i for i in self._ordem_fila if i in inicios]
        fila = base
        if grandes:
            t = min(inicios[i] for i in grandes)
            custo_fila = 0
            for i in grandes:
                a, p, _, w = self.tasks[i]
                t += p
                custo_fila += w * (t - a)
            fila += max(0, custo_fila - base_grandes)

        valor = fila
        if inicios:
            t = min(inicios.values())
            area = numerador = 0
            for i in self._ordem_area:
                if i in inicios:
                    a, p, s, w = self.tasks[i]
                    area += p * s
                    numerador += w * (self.S * (t - a) + area)
            valor = max(valor, -(-numerador // self.S))

        ganhos = []
        for i, j in self._pares_incompativeis:
            if i not in inicios or j not in inicios:
                continue
            ui, uj = inicios[i], inicios[j]
            _, pi, _, wi = self.tasks[i]
            _, pj, _, wj = self.tasks[j]
            if ui + pi > uj and uj + pj > ui:
                ganho = min(wj * (ui + pi - uj), wi * (uj + pj - ui))
                ganhos.append((ganho, i, j))
        usados = set()
        limite_pares = base
        for ganho, i, j in sorted(ganhos, reverse=True):
            if i not in usados and j not in usados:
                limite_pares += ganho
                usados.update((i, j))
        valor = max(valor, limite_pares)

        for i in inicios:
            a, p, s, w = self.tasks[i]
            if 2 * s > self.S:
                continue
            fila_mista = [
                j for j in grandes if s + self.tasks[j][2] > self.S
            ]
            if not fila_mista:
                continue
            fila_mista.append(i)
            fila_mista.sort(key=self._ordem_peso.__getitem__)
            t = min(inicios[j] for j in fila_mista)
            ganho_fila = 0
            for j in fila_mista:
                aj, pj, _, wj = self.tasks[j]
                t += pj
                ganho_fila += wj * (t - inicios[j] - pj)
            valor = max(valor, base + ganho_fila)

        self._hcache[estado] = valor
        return valor
