import time, search
from solutionA3 import CRSproblem


exemplos = {"big8.dat": 122, "big10.dat": 152} #
for nome_h in ["h_dani", "h_mati", "h"]:
    print()
    for ficheiro, otimo in exemplos.items():
        prob = CRSproblem()
        with open(ficheiro) as fh:
            prob.load(fh)

        ip = search.InstrumentedProblem(prob)
        t0 = time.time()
        node = search.astar_search(ip, h=getattr(prob, nome_h))
        dt = time.time() - t0

        custo = prob.cost(list(node.state))
        print(f"{ficheiro} {nome_h:7} estados={ip.states:7} t={dt:.2f}s "
              f"custo={custo} ótimo? {custo == otimo}")