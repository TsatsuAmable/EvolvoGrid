import numpy as np
import random
from enum import Enum

class CellOccupantType(Enum):
    EMPTY = 0
    AINENO_AGENT = 1
    ADVERSARY_AGENT = 2
    NEUTRAL_ORGANISM = 3
    RESOURCE_NODE = 4
    HAZARD = 5

class Direction(Enum):
    NORTH = (0, 0, 1)
    SOUTH = (0, 0, -1)
    EAST = (0, 1, 0)
    WEST = (0, -1, 0)
    UP = (1, 0, 0)
    DOWN = (-1, 0, 0)
    # Add diagonal directions if needed

class AdversarialEvolvoGrid:
    def __init__(self, size=(100, 100, 100), initial_resource_density=0.1, hazard_density=0.01):
        self.size = size
        self.grid = np.full(size, {'occupant': CellOccupantType.EMPTY, 'entity_id': None, 'resource_level': 0, 'env_factors': {}}, dtype=object)
        self.entities = {} # entity_id -> entity_object
        self.current_tick = 0

        self._initialize_resources(initial_resource_density)
        self._initialize_hazards(hazard_density)
        print(f"AdversarialEvolvoGrid initialized with size {size}")

    def _initialize_resources(self, density):
        num_cells = np.prod(self.size)
        num_resource_nodes = int(num_cells * density)
        resource_locations = random.sample(range(num_cells), num_resource_nodes)

        for loc_idx in resource_locations:
            coords = np.unravel_index(loc_idx, self.size)
            self.grid[coords] = {
                'occupant': CellOccupantType.RESOURCE_NODE,
                'entity_id': None,
                'resource_level': random.randint(50, 100),
                'env_factors': {}
            }
        print(f"Initialized {num_resource_nodes} resource nodes.")

    def _initialize_hazards(self, density):
        num_cells = np.prod(self.size)
        num_hazards = int(num_cells * density)
        hazard_locations = random.sample(range(num_cells), num_hazards)

        for loc_idx in hazard_locations:
            coords = np.unravel_index(loc_idx, self.size)
            # Ensure hazards don't overwrite initial resource nodes
            if self.grid[coords]['occupant'] == CellOccupantType.EMPTY:
                self.grid[coords] = {
                    'occupant': CellOccupantType.HAZARD,
                    'entity_id': None,
                    'resource_level': 0,
                    'env_factors': {'hazard_type': random.choice(['radiation', 'extreme_temp']), 'severity': random.randint(1, 10)}
                }
        print(f"Initialized {num_hazards} hazard zones.")

    def get_cell_state(self, coords):
        if not self._is_valid_coords(coords):
            return None # Or raise an error
        return self.grid[coords].copy()

    def set_cell_occupant(self, coords, occupant_type, entity_id=None):
        if not self._is_valid_coords(coords):
            return False
        self.grid[coords]['occupant'] = occupant_type
        self.grid[coords]['entity_id'] = entity_id
        return True

    def get_surrounding_cells(self, coords, perception_range):
        surrounding_states = {}
        x, y, z = coords
        for dx in range(-perception_range, perception_range + 1):
            for dy in range(-perception_range, perception_range + 1):
                for dz in range(-perception_range, perception_range + 1):
                    if dx == 0 and dy == 0 and dz == 0:
                        continue # Skip the current cell

                    neighbor_coords = (x + dx, y + dy, z + dz)
                    if self._is_valid_coords(neighbor_coords):
                        surrounding_states[neighbor_coords] = self.grid[neighbor_coords].copy()
        return surrounding_states

    def _is_valid_coords(self, coords):
        x, y, z = coords
        return 0 <= x < self.size[0] and \
               0 <= y < self.size[1] and \
               0 <= z < self.size[2]

    def add_entity(self, entity_id, entity_obj, initial_coords):
        if not self._is_valid_coords(initial_coords):
            print(f"Error: Initial coordinates {initial_coords} for entity {entity_id} are out of bounds.")
            return False
        if self.grid[initial_coords]['occupant'] != CellOccupantType.EMPTY:
            print(f"Error: Cell {initial_coords} is already occupied when adding entity {entity_id}.")
            return False

        self.entities[entity_id] = entity_obj
        self.set_cell_occupant(initial_coords, entity_obj.occupant_type, entity_id)
        entity_obj.current_coords = initial_coords
        print(f"Added entity {entity_id} ({entity_obj.occupant_type.name}) at {initial_coords}")
        return True

    def remove_entity(self, entity_id):
        if entity_id in self.entities:
            entity_obj = self.entities.pop(entity_id)
            if entity_obj.current_coords:
                self.set_cell_occupant(entity_obj.current_coords, CellOccupantType.EMPTY, None)
            print(f"Removed entity {entity_id}")
            return True
        return False

    def move_entity(self, entity_id, new_coords):
        if entity_id not in self.entities:
            return False

        entity = self.entities[entity_id]
        old_coords = entity.current_coords

        if not self._is_valid_coords(new_coords) or \
           self.grid[new_coords]['occupant'] != CellOccupantType.EMPTY:
            print(f"Move failed for {entity_id}: new coordinates {new_coords} invalid or occupied.")
            return False

        # Clear old position
        self.set_cell_occupant(old_coords, CellOccupantType.EMPTY, None)
        # Set new position
        self.set_cell_occupant(new_coords, entity.occupant_type, entity_id)
        entity.current_coords = new_coords
        # print(f"Entity {entity_id} moved from {old_coords} to {new_coords}")
        return True

    def resolve_combat(self, attacker_id, defender_id):
        attacker = self.entities.get(attacker_id)
        defender = self.entities.get(defender_id)

        if not attacker or not defender:
            return False, "Attacker or defender not found."

        if attacker.current_coords != defender.current_coords and \
           np.linalg.norm(np.array(attacker.current_coords) - np.array(defender.current_coords)) > 1.5:
           # Assuming combat can only happen if they are adjacent or in the same cell
            return False, "Entities not in range for combat."

        # Simplified combat logic: attacker deals damage, defender takes damage.
        # This can be made much more complex with defense, special abilities, etc.
        damage_dealt = attacker.genotype.get('attack_power', 10)
        defender.resource_level -= damage_dealt
        print(f"Combat: {attacker_id} attacked {defender_id}. {defender_id} took {damage_dealt} damage. Remaining resource: {defender.resource_level}")

        if defender.resource_level <= 0:
            print(f"Entity {defender_id} defeated by {attacker_id}!")
            self.remove_entity(defender_id)
            attacker.fitness_score += attacker.genotype.get('defeat_bonus', 100) # Reward attacker
            return True, f"{defender_id} defeated."
        return False, f"{defender_id} survived with {defender.resource_level} resources."

    def consume_resource_from_cell(self, entity_id, target_coords):
        entity = self.entities.get(entity_id)
        if not entity:
            return False, "Entity not found."

        if not self._is_valid_coords(target_coords):
            return False, "Invalid target coordinates."

        cell_state = self.grid[target_coords]
        if cell_state['occupant'] == CellOccupantType.RESOURCE_NODE and cell_state['resource_level'] > 0:
            amount_to_consume = min(entity.genotype.get('resource_consumption_rate', 5), cell_state['resource_level'])
            cell_state['resource_level'] -= amount_to_consume
            entity.resource_level += amount_to_consume * entity.genotype.get('energy_conversion_efficiency', 1)
            print(f"Entity {entity_id} consumed {amount_to_consume} resources from {target_coords}. Entity resource: {entity.resource_level}")

            if cell_state['resource_level'] <= 0:
                self.grid[target_coords] = {
                    'occupant': CellOccupantType.EMPTY,
                    'entity_id': None,
                    'resource_level': 0,
                    'env_factors': {}
                }
                print(f"Resource node at {target_coords} depleted.")
            return True, f"Consumed {amount_to_consume} resources."
        return False, "No resources to consume at target cell."

    def get_random_empty_adjacent_cell(self, coords):
        x, y, z = coords
        possible_moves = []
        for dx, dy, dz in [d.value for d in Direction]:
            new_coords = (x + dx, y + dy, z + dz)
            if self._is_valid_coords(new_coords) and self.grid[new_coords]['occupant'] == CellOccupantType.EMPTY:
                possible_moves.append(new_coords)
        return random.choice(possible_moves) if possible_moves else None

    def update_environmental_factors(self):
        # Example: resources regenerate slowly, hazards fluctuate
        for x in range(self.size[0]):
            for y in range(self.size[1]):
                for z in range(self.size[2]):
                    coords = (x, y, z)
                    cell = self.grid[coords]
                    if cell['occupant'] == CellOccupantType.EMPTY and random.random() < 0.0001: # Small chance of new resource node
                        cell['occupant'] = CellOccupantType.RESOURCE_NODE
                        cell['resource_level'] = random.randint(10, 50)
                    elif cell['occupant'] == CellOccupantType.RESOURCE_NODE and cell['resource_level'] < 100 and random.random() < 0.01: # Small resource regeneration
                        cell['resource_level'] += 1
                    elif cell['occupant'] == CellOccupantType.HAZARD:
                        # Hazards might increase/decrease severity or move
                        if random.random() < 0.05:
                            cell['env_factors']['severity'] = max(1, cell['env_factors']['severity'] + random.choice([-1, 1]))

    def apply_environmental_damage(self, entity):
        if entity.current_coords and self.grid[entity.current_coords]['occupant'] == CellOccupantType.HAZARD:
            hazard_severity = self.grid[entity.current_coords]['env_factors'].get('severity', 0)
            damage = hazard_severity * entity.genotype.get('hazard_vulnerability', 1)
            entity.resource_level -= damage
            print(f"Entity {entity.entity_id} at {entity.current_coords} took {damage} damage from hazard. Remaining resource: {entity.resource_level}")

    def run_simulation_tick(self):
        self.current_tick += 1
        print(f"\n--- Simulation Tick {self.current_tick} ---")

        self.update_environmental_factors()

        # Shuffle entities to avoid update order bias
        entity_ids = list(self.entities.keys())
        random.shuffle(entity_ids)

        for entity_id in entity_ids:
            entity = self.entities.get(entity_id)
            if not entity or entity.resource_level <= 0:
                if entity: self.remove_entity(entity_id)
                continue

            # Apply environmental damage first
            self.apply_environmental_damage(entity)
            if entity.resource_level <= 0:
                self.remove_entity(entity_id)
                continue

            # Entity's decision-making and actions (to be implemented in entity.py)
            entity.decide_and_act(self)

            # Resource consumption for sustenance
            entity.resource_level -= entity.genotype.get('sustenance_cost', 1)

            # Check for death by starvation
            if entity.resource_level <= 0:
                print(f"Entity {entity.entity_id} starved to death.")
                self.remove_entity(entity_id)
                continue

            # Check for reproduction
            if entity.resource_level >= entity.genotype.get('reproduction_threshold', 200):
                new_entity_coords = self.get_random_empty_adjacent_cell(entity.current_coords)
                if new_entity_coords:
                    new_genotype = entity.genotype.copy() # Simplified for now, actual mutation later
                    # Apply mutation here
                    entity.resource_level -= entity.genotype.get('reproduction_cost', 100)
                    # This part will be handled by sandbox_manager for actual spawning
                    print(f"Entity {entity.entity_id} is ready to reproduce. New entity would spawn at {new_entity_coords}.")
                else:
                    # print(f"Entity {entity.entity_id} has enough resources but no empty adjacent cells to reproduce.")
                    pass

        print(f"--- End of Tick {self.current_tick}. Active Entities: {len(self.entities)} ---")
        if len(self.entities) == 0:
            print("All entities are gone. Simulation ended.")
            return False # Signal simulation end
        return True

if __name__ == "__main__":
    # This is a basic test for the environment, entity interactions will be in entity.py
    from adversarial_simulation.entity import AinekoAgent, AdversaryAgent # Assuming entity.py exists

    print("--- Testing AdversarialEvolvoGrid ---")
    grid_size = (10, 10, 1) # 2D slice for easier visualization
    env = AdversarialEvolvoGrid(size=grid_size, initial_resource_density=0.15, hazard_density=0.02)

    # Add a couple of dummy entities
    agent1_genotype = {'perception_range': 2, 'attack_power': 15, 'defense': 5, 'reproduction_threshold': 150, 'reproduction_cost': 70, 'resource_consumption_rate': 10, 'energy_conversion_efficiency': 1.2, 'sustenance_cost': 5, 'hazard_vulnerability': 2}
    adv1_genotype = {'perception_range': 3, 'attack_power': 20, 'defense': 3, 'reproduction_threshold': 180, 'reproduction_cost': 80, 'resource_consumption_rate': 12, 'energy_conversion_efficiency': 1.0, 'sustenance_cost': 6, 'hazard_vulnerability': 1.5}

    agent1 = AinekoAgent("Aineko_001", agent1_genotype, (0, 0, 0))
    env.add_entity(agent1.entity_id, agent1, (0, 0, 0))
    agent1.resource_level = 100

    adv1 = AdversaryAgent("Adversary_001", adv1_genotype, (9, 9, 0))
    env.add_entity(adv1.entity_id, adv1, (9, 9, 0))
    adv1.resource_level = 120

    adv2 = AdversaryAgent("Adversary_002", adv1_genotype, (5, 5, 0))
    env.add_entity(adv2.entity_id, adv2, (5, 5, 0))
    adv2.resource_level = 80

    print("\nInitial Grid State (Occupants):")
    # For a 2D slice, print a simplified view
    for x in range(grid_size[0]):
        row_occupants = []
        for y in range(grid_size[1]):
            cell = env.get_cell_state((x, y, 0))
            if cell['occupant'] == CellOccupantType.AINENO_AGENT:
                row_occupants.append('A')
            elif cell['occupant'] == CellOccupantType.ADVERSARY_AGENT:
                row_occupants.append('V')
            elif cell['occupant'] == CellOccupantType.RESOURCE_NODE:
                row_occupants.append('R')
            elif cell['occupant'] == CellOccupantType.HAZARD:
                row_occupants.append('H')
            else:
                row_occupants.append('.')
        print(" ".join(row_occupants))

    # Run a few simulation ticks
    # NOTE: Entity actions are not fully implemented here yet,
    # as they depend on agent_interface and entity modules.
    # This just tests the environment's update loop and basic entity management.
    for i in range(10):
        if not env.run_simulation_tick():
            break

    print("\nFinal Grid State (Occupants):")
    for x in range(grid_size[0]):
        row_occupants = []
        for y in range(grid_size[1]):
            cell = env.get_cell_state((x, y, 0))
            if cell['occupant'] == CellOccupantType.AINENO_AGENT:
                row_occupants.append('A')
            elif cell['occupant'] == CellOccupantType.ADVERSARY_AGENT:
                row_occupants.append('V')
            elif cell['occupant'] == CellOccupantType.RESOURCE_NODE:
                row_occupants.append('R')
            elif cell['occupant'] == CellOccupantType.HAZARD:
                row_occupants.append('H')
            else:
                row_occupants.append('.')
        print(" ".join(row_occupants))

    print("\nRemaining Entities:")
    for eid, entity in env.entities.items():
        print(f"- {entity.entity_id} ({entity.occupant_type.name}) at {entity.current_coords}, Resources: {entity.resource_level}")
