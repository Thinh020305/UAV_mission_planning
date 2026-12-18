import csv
import math
import random

from shapely.geometry import box

from genetic_algorithm import (
    evaluate_order_length,
    genetic_algorithm,
    order_crossover,
    swap_mutation,
    tournament_selection,
)


class VerticalSplitter:
    def split(self, polygon, target):
        xmin, ymin, xmax, ymax = polygon.bounds
        x = xmin + (xmax - xmin) * target / polygon.area
        first = box(xmin, ymin, x, ymax)
        second = box(x, ymin, xmax, ymax)
        return first, second, {}


def centroid_distance(polygon, multiplier=1.0):
    return {'distance_m': polygon.centroid.x * multiplier}


def test_order_crossover_and_swap_mutation_preserve_permutations():
    parent_a = ['a', 'b', 'c', 'd', 'e']
    parent_b = ['e', 'd', 'c', 'b', 'a']
    child = order_crossover(parent_a, parent_b, random.Random(12))
    mutated = swap_mutation(child, 1.0, random.Random(7))

    assert sorted(child) == sorted(parent_a)
    assert sorted(mutated) == sorted(parent_a)
    assert mutated != child
    assert parent_a == ['a', 'b', 'c', 'd', 'e']


def test_tournament_selection_returns_lowest_fitness_contestant():
    population = [['a'], ['b'], ['c']]
    selected = tournament_selection(population, [4.0, 1.0, 3.0], 3, random.Random(2))

    assert selected == ['b']
    assert selected is not population[1]


def test_fitness_uses_path_planning_distance_and_skips_unassigned():
    polygon = box(0, 0, 10, 10)
    requirements = [('a', 50), ('b', 30), ('NOT_ASSIGNED', 20)]
    options = {'a': {'multiplier': 2.0}, 'b': {'multiplier': 1.0}}
    result = evaluate_order_length(
        polygon,
        requirements,
        ['a', 'b', 'NOT_ASSIGNED'],
        VerticalSplitter(),
        options,
        path_planner=centroid_distance,
    )

    assert math.isclose(result, 11.5)


def test_genetic_algorithm_writes_two_column_per_generation_csv(tmp_path):
    polygon = box(0, 0, 10, 10)
    requirements = [('a', 50), ('b', 50)]
    output_csv = tmp_path / 'history.csv'

    result = genetic_algorithm(
        polygon,
        requirements,
        VerticalSplitter(),
        {'a': {'multiplier': 2.0}, 'b': {'multiplier': 1.0}},
        output_csv,
        population_size=4,
        generations=3,
        random_seed=42,
        path_planner=centroid_distance,
    )

    with output_csv.open(newline='', encoding='utf-8') as file:
        rows = list(csv.reader(file))
    assert rows[0] == ['iteration', 'length']
    assert [row[0] for row in rows[1:]] == ['0', '1', '2']
    assert result['order'] in (['a', 'b'], ['b', 'a'])
    assert result['length'] == result['history'][-1]['length']
