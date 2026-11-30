"""The portable baselines can also be benchmarked by a local relay worker."""
from integrations.kaggle.runner import a_star, breadth_first


class BreadthFirst:
    def infer(self, value, deadline):
        return breadth_first(value), None


class AStar:
    def infer(self, value, deadline):
        return a_star(value), None
