import numpy as np
import random
from enum import Enum
from collections import defaultdict

# Assume SandboxManager is imported here after creation
# from adversarial_simulation.sandbox_manager import SandboxManager # Will be imported later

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
    NORTH_EAST = (0, 1, 1)
    NORTH_WEST = (0, -1, 1)
    SOUTH_EAST = (0, 1, -1)
    SOUTH_WEST = (0, -1, -1)
    UP_NORTH = (1, 0, 1)
    UP_SOUTH = (1, 0, -1)
    UP_EAST = (1, 1, 0)
    UP_WEST = (1, -1, 0)
    DOWN_NORTH = (-1, 0, 1)
    DOWN_SOUTH = (-1, 0, -1)
    DOWN_EAST = (-1, 1, 0)
    DOWN_WEST = (-1, -1, 0)
    # Add diagonal directions if needed

class AdversarialEvolvoGrid:
    def __init__(self, size=(100, 100, 100), initial_resource_density=0.1, hazard_density=0.01):
        self.size = size
        # Correct initialization: ensure each cell has its own distinct dictionary
        self.grid = np.empty(size, dtype=object)
        for index in np.ndindex(size):
            self.grid[index] = {'occupant': CellOccupantType.EMPTY, 'entity_id': None, 'resource_level': 0, 'env_factors': {}}
        self.entities = {} # entity_id -> entity_object (these are the main orchestrator's view of entities)
        self.current_tick = 0
        self.sandbox_manager = None # Will be initialized externally or passed in
        self.pending_entity_removals = []

        self._initialize_resources(initial_resource_density)
        self._initialize_hazards(hazard_density)
        print(f"AdversarialEvolvoGrid initialized with size {size}")

    def set_sandbox_manager(self, sm):
        self.sandbox_manager = sm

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

    def get_random_empty_cell(self):
        empty_cells = []
        total_cells = np.prod(self.size)
        for x in range(self.size[0]):
            for y in range(self.size[1]):
                for z in range(self.size[2]):
                    coords = (x, y, z)
                    if self.grid[coords]['occupant'] == CellOccupantType.EMPTY:
                        empty_cells.append(coords)
        
        # print(f"[DEBUG get_random_empty_cell] Total cells: {total_cells}, Found empty cells: {len(empty_cells)}") # Debug print removed

        if empty_cells:
            return random.choice(empty_cells)
        return None # No empty cells available

    def add_entity(self, entity_id, entity_obj, initial_coords):
        if not self._is_valid_coords(initial_coords):
            print(f"Error: Initial coordinates {initial_coords} for entity {entity_id} are out of bounds.")
            return False
        
        target_coords = initial_coords
        if self.grid[target_coords]['occupant'] != CellOccupantType.EMPTY:
            # If initial_coords is occupied, find an arbitrary empty cell
            empty_alternative = self.get_random_empty_cell()
            if empty_alternative:
                target_coords = empty_alternative
                print(f"Warning: Requested initial coords {initial_coords} for {entity_id} was occupied. Placing at random empty cell {target_coords} instead.")
            else:
                print(f"Error: No empty cell available anywhere in the grid for entity {entity_id}.")
                return False

        self.entities[entity_id] = entity_obj
        # Crucially, update the entity_obj's current_coords with the actual placement
        entity_obj.current_coords = target_coords 
        self.set_cell_occupant(target_coords, entity_obj.occupant_type, entity_id)
        print(f"Added entity {entity_id} ({entity_obj.occupant_type.name}) at {target_coords} to environment (originally requested {initial_coords if target_coords != initial_coords else 'as requested'}).")
        return True

    def remove_entity(self, entity_id):
        if entity_id in self.entities:
            entity_obj = self.entities.pop(entity_id)
            if entity_obj.current_coords and self.grid[entity_obj.current_coords]['entity_id'] == entity_id:
                self.set_cell_occupant(entity_obj.current_coords, CellOccupantType.EMPTY, None)
            print(f"Removed entity {entity_id} from environment.")
            return True
        return False
    
    def enqueue_entity_for_removal(self, entity_id):
        self.pending_entity_removals.append(entity_id)

    def process_pending_entity_removals(self):
        for entity_id in list(self.pending_entity_removals): # Iterate over a copy
            if self.remove_entity(entity_id):
                self.pending_entity_removals.remove(entity_id)


    def move_entity(self, entity_id, new_coords):
        if entity_id not in self.entities:
            return False

        entity = self.entities[entity_id]
        old_coords = entity.current_coords

        if not self._is_valid_coords(new_coords):
            print(f"Move failed for {entity_id}: new coordinates {new_coords} are out of bounds.")
            return False
        
        # Check if target cell is occupied by another *active* entity
        target_cell_state = self.grid[new_coords]
        if target_cell_state['occupant'] != CellOccupantType.EMPTY and target_cell_state['entity_id'] is not None:
             # Allow moving onto resource nodes or hazards, but not other agents
             if target_cell_state['occupant'] not in [CellOccupantType.RESOURCE_NODE, CellOccupantType.HAZARD]:
                print(f"Move failed for {entity_id}: cell {new_coords} already occupied by {target_cell_state['entity_id']}.")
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
            self.enqueue_entity_for_removal(defender_id) # Mark for removal in next cleanup phase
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
            if entity.resource_level <= 0:
                print(f"Entity {entity.entity_id} died from hazard damage.")
                self.enqueue_entity_for_removal(entity.entity_id)


    def run_simulation_tick(self):
        self.current_tick += 1
        print(f"\n--- Simulation Tick {self.current_tick} (Orchestrator) ---")

        # 1. Update environmental factors
        self.update_environmental_factors()

        # 2. Process any pending messages from agents (perception/action requests)
        # This will also update the main environment's entity objects
        self.sandbox_manager.process_agent_messages()

        # 3. Apply environmental damage and check for starvation for all active entities
        # Iterate over a copy of entities to safely modify `self.entities` during iteration
        for entity_id in list(self.entities.keys()):
            entity = self.entities.get(entity_id)
            if not entity: # Entity might have been removed by combat in process_agent_messages
                continue
            
            self.apply_environmental_damage(entity)
            if entity.resource_level <= 0: # Check if died from hazard
                continue # Already enqueued for removal

            # Resource consumption for sustenance
            entity.resource_level -= entity.genotype.get('sustenance_cost', 1)

            # Check for death by starvation
            if entity.resource_level <= 0:
                print(f"Entity {entity.entity_id} starved to death.")
                self.enqueue_entity_for_removal(entity.entity_id)
        
        # 4. Remove any entities that died or were defeated in this tick
        self.process_pending_entity_removals()
        self.sandbox_manager.cleanup_sandboxes() # Also clean up sandboxes for removed entities

        # 5. Handle reproduction requests from agents
        self.sandbox_manager.handle_reproduction_requests()

        # 6. Distribute tick signal to all active agent sandboxes to prompt their decision-making
        self.sandbox_manager.distribute_tick_signal(self.current_tick)


        print(f"--- End of Tick {self.current_tick}. Active Entities: {len(self.entities)} ---")
        if len(self.entities) == 0:
            print("All entities are gone. Simulation ended.")
            return False # Signal simulation end
        return True

if __name__ == "__main__":
    from adversarial_simulation.entity import AinekoAgent, AdversaryAgent
    from adversarial_simulation.sandbox_manager import SandboxManager

    print("--- Testing AdversarialEvolvoGrid with SandboxManager ---")
    grid_size = (20, 20, 1) # Increased grid size for debugging placement issues
    env = AdversarialEvolvoGrid(size=grid_size, initial_resource_density=0.05, hazard_density=0.01) # Reduced density
    sandbox_manager = SandboxManager(env)
    env.set_sandbox_manager(sandbox_manager) # Link environment to its sandbox manager

    # Add a couple of dummy entities
    agent1_genotype = {
        'initial_resource': 250, 'perception_range': 2, 'attack_power': 15, 'defense': 5,
        'reproduction_threshold': 300, 'reproduction_cost': 70, 'resource_consumption_rate': 10,
        'energy_conversion_efficiency': 1.2, 'sustenance_cost': 2, 'hazard_vulnerability': 2, # Reduced sustenance_cost
        'resource_seeking_threshold': 50, 'mutation_rate': 0.1
    }
    adv1_genotype = {
        'initial_resource': 200, 'perception_range': 3, 'attack_power': 20, 'defense': 3,
        'reproduction_threshold': 250, 'reproduction_cost': 80, 'resource_consumption_rate': 12,
        'energy_conversion_efficiency': 1.0, 'sustenance_cost': 3, 'hazard_vulnerability': 1.5, # Reduced sustenance_cost
        'resource_seeking_threshold': 40, 'mutation_rate': 0.05
    }

    sandbox_manager.spawn_entity_in_sandbox(
        "Aineko_001", CellOccupantType.AINENO_AGENT, agent1_genotype, (2,2,0) # Changed spawn point
    )
    sandbox_manager.spawn_entity_in_sandbox(
        "Adversary_001", CellOccupantType.ADVERSARY_AGENT, adv1_genotype, (17,17,0) # Changed spawn point
    )
    sandbox_manager.spawn_entity_in_sandbox(
        "Adversary_002", CellOccupantType.ADVERSARY_AGENT, adv1_genotype, (10,10,0) # Changed spawn point
    )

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

    max_ticks = 20
    for i in range(max_ticks):
        if not env.run_simulation_tick():
            break
        # Adding a small delay for readability during testing
        # time.sleep(0.1)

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
        print(f"- {entity.entity_id} ({entity.occupant_type.name}) at {entity.current_coords}, Resources: {entity.resource_level:.2f}")

    sandbox_manager.shutdown_all()
    print("Simulation with SandboxManager finished.")