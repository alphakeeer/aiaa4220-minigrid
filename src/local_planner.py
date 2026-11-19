"""Shortest routes through the part of DoorKey visible in one observation."""

from collections import deque

import numpy as np
from minigrid.core.actions import Actions
from minigrid.core.constants import OBJECT_TO_IDX, STATE_TO_IDX

from src.behavior import local_action_mask

DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))


def visible_route(observation):
    tiles = observation[..., 0]
    goal = OBJECT_TO_IDX["goal"]
    if not np.any(tiles == goal):
        return ()
    known = np.isin(tiles, [OBJECT_TO_IDX["empty"], OBJECT_TO_IDX["floor"], goal])
    known |= (tiles == OBJECT_TO_IDX["door"]) & (observation[..., 2] == STATE_TO_IDX["open"])
    width, height = tiles.shape
    start = (width // 2, height - 1, 0)
    known[start[:2]] = True
    frontier = deque([(start, ())])
    seen = {start}
    while frontier:
        (x, y, heading), route = frontier.popleft()
        if tiles[x, y] == goal:
            return route
        dx, dy = DIRECTIONS[heading]
        nx, ny = x + dx, y + dy
        neighbors = [((x, y, (heading - 1) % 4), Actions.left),
                     ((x, y, (heading + 1) % 4), Actions.right)]
        if 0 <= nx < width and 0 <= ny < height and known[nx, ny]:
            neighbors.insert(0, ((nx, ny, heading), Actions.forward))
        for state, action in neighbors:
            if state not in seen:
                seen.add(state)
                frontier.append((state, (*route, action)))
    return ()


class VisibleGoalPlanner:
    def __init__(self):
        self.route = deque()
        self.planned_steps = 0

    def __call__(self, observation, proposed, episode_start):
        if episode_start:
            self.route.clear()
            self.planned_steps = 0
        if self.route and not local_action_mask(observation)[self.route[0]]:
            self.route.clear()
        if not self.route:
            self.route.extend(visible_route(observation))
        if self.route:
            self.planned_steps += 1
            return int(self.route.popleft())
        return proposed
