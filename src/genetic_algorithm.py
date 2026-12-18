"""Genetic search for a low-total-distance UAV allocation order."""
import csv
import math
import random
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence, Tuple

from shapely.geometry import Polygon

from balanced_strategy import check_requirements
from validation import validate_partition


Requirement = Tuple[str, float]
PathPlanner = Callable[..., Mapping[str, object]]


def order_crossover(parent_a, parent_b, rng=None):
    """Create one permutation child using order crossover (OX)."""
    if len(parent_a) != len(parent_b) or set(parent_a) != set(parent_b):
        raise ValueError('Cha mẹ phải chứa cùng một tập phần tử')
    if len(parent_a) < 2:
        return list(parent_a)

    rng = random if rng is None else rng
    left, right = sorted(rng.sample(range(len(parent_a)), 2))
    child = [None] * len(parent_a)
    child[left:right + 1] = parent_a[left:right + 1]
    inherited = set(child[left:right + 1])
    write_at = (right + 1) % len(parent_a)

    for offset in range(len(parent_b)):
        item = parent_b[(right + 1 + offset) % len(parent_b)]
        if item in inherited:
            continue
        while child[write_at] is not None:
            write_at = (write_at + 1) % len(child)
        child[write_at] = item
        write_at = (write_at + 1) % len(child)

    return child


def swap_mutation(order, mutation_rate=0.2, rng=None):
    """Return a copy, swapping two positions with the configured probability."""
    if not 0.0 <= mutation_rate <= 1.0:
        raise ValueError('mutation_rate phải nằm trong [0, 1]')
    rng = random if rng is None else rng
    mutated = list(order)
    if len(mutated) > 1 and rng.random() < mutation_rate:
        first, second = rng.sample(range(len(mutated)), 2)
        mutated[first], mutated[second] = mutated[second], mutated[first]
    return mutated


def tournament_selection(population, fitnesses, tournament_size=3, rng=None):
    """Select and return the lowest-fitness individual in a random tournament."""
    if len(population) != len(fitnesses) or not population:
        raise ValueError('Population và fitnesses phải có cùng số phần tử và không rỗng')
    if tournament_size < 1:
        raise ValueError('tournament_size phải ít nhất là 1')
    rng = random if rng is None else rng
    contestants = rng.sample(range(len(population)), min(tournament_size, len(population)))
    winner = min(contestants, key=lambda index: fitnesses[index])
    return list(population[winner])


def partition_in_order(polygon, requirements, order, splitter):
    """Split off each ordered requirement; give the remaining region to the last."""
    check_requirements(polygon, requirements)
    if not polygon.is_valid or polygon.is_empty or polygon.area <= 0:
        raise ValueError('Miền phân vùng không hợp lệ hoặc rỗng')

    requirement_by_id = dict(requirements)
    if len(order) != len(requirement_by_id) or set(order) != set(requirement_by_id):
        raise ValueError('order phải là hoán vị chính xác các ID requirement')

    regions = {
        key: Polygon()
        for key, area in requirements
        if area == 0
    }
    positive = [(key, requirement_by_id[key]) for key in order if requirement_by_id[key] > 0]
    remainder = polygon

    for key, area in positive[:-1]:
        part, other, _ = splitter.split(remainder, area)
        validate_partition(
            remainder,
            {'part': part, 'other': other},
            {'part': area, 'other': remainder.area - area},
        )
        regions[key] = part
        remainder = other

    if positive:
        regions[positive[-1][0]] = remainder
    return regions


def evaluate_order_length(
    polygon,
    requirements,
    order,
    splitter,
    path_planning_options,
    *,
    unplanned_ids=('NOT_ASSIGNED',),
    path_planner=None,
):
    """Return total planned distance for a given sequential allocation order.

    ``path_planning_options`` maps each planned requirement ID to keyword
    arguments accepted by ``path_planning.plan_coverage_path``.
    """
    regions = partition_in_order(polygon, requirements, order, splitter)
    if path_planner is None:
        from path_planning import plan_coverage_path

        path_planner = plan_coverage_path

    total_length = 0.0
    for key, area in requirements:
        if area == 0 or key in unplanned_ids:
            continue
        if key not in path_planning_options:
            raise ValueError(f'Thiếu path planning options cho UAV {key!r}')
        result = path_planner(regions[key], **path_planning_options[key])
        distance = result['distance_m']
        if not isinstance(distance, (int, float)) or not math.isfinite(distance) or distance < 0:
            raise ValueError(f'path planner trả distance_m không hợp lệ cho UAV {key!r}')
        total_length += distance
    return total_length


def genetic_algorithm(
    polygon,
    requirements: Sequence[Requirement],
    splitter,
    path_planning_options: Mapping[str, Mapping[str, object]],
    output_csv,
    *,
    population_size=50,
    generations=100,
    tournament_size=3,
    mutation_rate=0.2,
    random_seed=None,
    unplanned_ids=('NOT_ASSIGNED',),
    path_planner: Optional[PathPlanner] = None,
):
    """Find a low-distance sequential split order using a genetic algorithm.

    Each generation creates ``population_size`` offspring, doubles the candidate
    pool with the current population, then keeps the best 30% and samples the
    remaining 70% without replacement from candidates outside that elite group.
    The CSV contains the best total route length per generation.
    """
    check_requirements(polygon, requirements)
    if not polygon.is_valid or polygon.is_empty or polygon.area <= 0:
        raise ValueError('Miền phân vùng không hợp lệ hoặc rỗng')
    if population_size < 2:
        raise ValueError('population_size phải ít nhất là 2')
    if generations < 1:
        raise ValueError('generations phải ít nhất là 1')
    if tournament_size < 1:
        raise ValueError('tournament_size phải ít nhất là 1')
    if not 0.0 <= mutation_rate <= 1.0:
        raise ValueError('mutation_rate phải nằm trong [0, 1]')
    ids = [key for key, _ in requirements]
    if len(set(ids)) != len(ids):
        raise ValueError('Danh sách rỗng hoặc ID trùng')

    rng = random.Random(random_seed)
    population = [list(ids)]
    while len(population) < population_size:
        individual = list(ids)
        rng.shuffle(individual)
        population.append(individual)

    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    history = []
    best_order = None
    best_length = float('inf')
    elite_count = max(1, round(population_size * 0.3))
    elite_count = min(elite_count, population_size - 1)

    with output_csv.open('w', newline='', encoding='utf-8') as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(['iteration', 'length'])

        for iteration in range(generations):
            fitnesses = [
                evaluate_order_length(
                    polygon,
                    requirements,
                    individual,
                    splitter,
                    path_planning_options,
                    unplanned_ids=unplanned_ids,
                    path_planner=path_planner,
                )
                for individual in population
            ]
            generation_best_index = min(range(len(population)), key=lambda i: fitnesses[i])
            generation_best_length = fitnesses[generation_best_index]
            generation_best_order = list(population[generation_best_index])
            if generation_best_length < best_length:
                best_order = generation_best_order
                best_length = generation_best_length

            writer.writerow([iteration, generation_best_length])
            csv_file.flush()
            history.append({'iteration': iteration, 'length': generation_best_length})

            if iteration == generations - 1:
                break

            offspring = []
            while len(offspring) < population_size:
                parent_a = tournament_selection(population, fitnesses, tournament_size, rng)
                parent_b = tournament_selection(population, fitnesses, tournament_size, rng)
                child = order_crossover(parent_a, parent_b, rng)
                offspring.append(swap_mutation(child, mutation_rate, rng))

            candidates = population + offspring
            candidate_fitnesses = fitnesses + [
                evaluate_order_length(
                    polygon,
                    requirements,
                    individual,
                    splitter,
                    path_planning_options,
                    unplanned_ids=unplanned_ids,
                    path_planner=path_planner,
                )
                for individual in offspring
            ]
            ranked_indices = sorted(
                range(len(candidates)),
                key=lambda index: candidate_fitnesses[index],
            )
            elites = ranked_indices[:elite_count]
            remaining = ranked_indices[elite_count:]
            selected = elites + rng.sample(remaining, population_size - elite_count)
            population = [candidates[index] for index in selected]

    return {
        'order': best_order,
        'length': best_length,
        'history': history,
        'csv_path': output_csv,
    }