import uuid
import random
import numpy as np
from abc import ABC, abstractmethod

from adversarial_simulation.environment import CellOccupantType, Direction
from adversarial_simulation.agent_interface import SimulatedPerceptionAPI, SimulatedActionAPI, AinekoPerceptionAPI, AinekoActionAPI
from adversarial_simulation.memory_adapter import MemoryAdapter # Assuming this will be created

class Entity(ABC):
    def __init__(self, entity_id: str, genotype: dict, initial_coords: tuple, occupant_type: CellOccupantType):
        self.entity_id = entity_id
        self.genotype = genotype # Dict of genetic parameters/rules
        self.resource_level = genotype.get('initial_resource', 100)
        self.current_coords = initial_coords
        self.occupant_type = occupant_type
        self.fitness_score = 0
        self.perception_api = None
        self.action_api = None

    def setup_apis(self, environment, memory_adapter=None):
        """
        Sets up the perception and action APIs for the entity.
        Memory adapter is optional and specific to Aineko agents.
        """
        if self.occupant_type == CellOccupantType.AINENO_AGENT and memory_adapter:
            self.perception_api = AinekoPerceptionAPI(environment, self.entity_id, memory_adapter)
            self.action_api = AinekoActionAPI(environment, self.entity_id, memory_adapter)
        else:
            self.perception_api = SimulatedPerceptionAPI(environment, self.entity_id)
            self.action_api = SimulatedActionAPI(environment, self.entity_id)

    @abstractmethod
    def decide_and_act(self, environment):
        """
        This method will contain the entity's decision-making logic and actions
        based on its perception and genotype.
        """
        pass

    def apply_mutation(self, mutation_rate: float):
        """Applies mutation to the entity's genotype."""
        new_genotype = self.genotype.copy()
        for gene, value in new_genotype.items():
            if random.random() < mutation_rate:
                if isinstance(value, (int, float)):
                    # Mutate numerical genes by a small factor
                    new_genotype[gene] = value * (1 + random.uniform(-0.1, 0.1))
                    if isinstance(value, int):
                        new_genotype[gene] = int(new_genotype[gene])
                elif isinstance(value, bool):
                    new_genotype[gene] = not value
                # Add more complex mutation rules for other types if needed
        self.genotype = new_genotype

    def _get_random_direction(self):
        return random.choice([d.value for d in Direction])

class AinekoAgent(Entity):
    def __init__(self, entity_id: str, genotype: dict, initial_coords: tuple):
        super().__init__(entity_id, genotype, initial_coords, CellOccupantType.AINENO_AGENT)
        self.memory_adapter = None # Will be set up by setup_apis

    def setup_apis(self, environment, memory_adapter: MemoryAdapter):
        super().setup_apis(environment, memory_adapter)
        self.memory_adapter = memory_adapter

    def decide_and_act(self, environment):
        if not self.perception_api or not self.action_api:
            print(f"APIs not set up for {self.entity_id}")
            return

        perception_range = self.genotype.get('perception_range', 1)
        surroundings = self.perception_api.get_surrounding_cells(perception_range)
        my_state = self.perception_api.get_my_state()

        # Aineko-specific planning and memory interaction
        # This is where the sophisticated decision-making based on graph memory would come in.
        # For this basic implementation, we'll use a simplified planning approach.

    def decide_and_act(self, environment):
        if not self.perception_api or not self.action_api:
            print(f"APIs not set up for {self.entity_id}")
            return

        perception_range = self.genotype.get('perception_range', 1)
        surroundings = self.perception_api.get_surrounding_cells(perception_range)
        my_state = self.perception_api.get_my_state()

        # Aineko-specific sophisticated decision-making using LLM-driven planning
        planned_action = self.action_api.plan_next_action(surroundings, my_state)

        # Execute the planned action
        action_type = planned_action.get("action")

        if action_type == "attack_threat":
            # Find the closest adversary in surroundings and attack
            target_entity_id = None
            target_coords = None
            min_dist = float('inf')
            for coords, cell_state in surroundings.items():
                if cell_state['occupant'] == CellOccupantType.ADVERSARY_AGENT:
                    dist = np.linalg.norm(np.array(self.current_coords) - np.array(coords))
                    if dist < min_dist:
                        min_dist = dist
                        target_entity_id = cell_state['entity_id']
                        target_coords = coords
            
            if target_entity_id and min_dist <= 1.5: # Adjacent or same cell
                self.action_api.attack(target_entity_id)
                self.action_api.log_event_to_memory("action_attack", {"target_id": target_entity_id, "coords": target_coords})
            elif target_coords: # Move towards adversary
                dx = target_coords[0] - self.current_coords[0]
                dy = target_coords[1] - self.current_coords[1]
                dz = target_coords[2] - self.current_coords[2]
                direction = (np.sign(dx), np.sign(dy), np.sign(dz))
                if self.action_api.move(direction):
                    self.action_api.log_event_to_memory("action_move_towards_threat", {"target_id": target_entity_id, "direction": direction})
                else:
                    self.action_api.move(self._get_random_direction())
                    self.action_api.log_event_to_memory("action_move_random", {"reason": "blocked_towards_threat"})

        elif action_type == "evade_threat":
            # Move away from closest adversary
            target_entity_id = None
            target_coords = None
            min_dist = float('inf')
            for coords, cell_state in surroundings.items():
                if cell_state['occupant'] == CellOccupantType.ADVERSARY_AGENT:
                    dist = np.linalg.norm(np.array(self.current_coords) - np.array(coords))
                    if dist < min_dist:
                        min_dist = dist
                        target_entity_id = cell_state['entity_id']
                        target_coords = coords
            
            if target_coords:
                # Calculate direction away from adversary
                dx = self.current_coords[0] - target_coords[0]
                dy = self.current_coords[1] - target_coords[1]
                dz = self.current_coords[2] - target_coords[2]
                direction = (np.sign(dx), np.sign(dy), np.sign(dz))
                if self.action_api.move(direction):
                    self.action_api.log_event_to_memory("action_evade_threat", {"direction": direction})
                else:
                    self.action_api.move(self._get_random_direction())
                    self.action_api.log_event_to_memory("action_move_random", {"reason": "blocked_evade_threat"})
            else: # If no threat, just explore
                self.action_api.move(self._get_random_direction())
                self.action_api.log_event_to_memory("action_explore", {"direction": "random"})

        elif action_type == "move_and_consume":
            target_coords = planned_action.get("target_coords")
            if target_coords:
                if np.linalg.norm(np.array(self.current_coords) - np.array(target_coords)) <= 1.5: # Adjacent or same cell
                    self.action_api.consume_resource(target_coords)
                    self.action_api.log_event_to_memory("action_consume_resource", {"coords": target_coords})
                else: # Move towards resource
                    dx = target_coords[0] - self.current_coords[0]
                    dy = target_coords[1] - self.current_coords[1]
                    dz = target_coords[2] - self.current_coords[2]
                    direction = (np.sign(dx), np.sign(dy), np.sign(dz))
                    if self.action_api.move(direction):
                        self.action_api.log_event_to_memory("action_move_towards_resource", {"coords": target_coords, "direction": direction})
                    else:
                        self.action_api.move(self._get_random_direction())
                        self.action_api.log_event_to_memory("action_move_random", {"reason": "blocked_towards_resource"})
            else: # If no target, just explore
                self.action_api.move(self._get_random_direction())
                self.action_api.log_event_to_memory("action_explore", {"direction": "random"})

        elif action_type == "reproduce":
            if self.action_api.reproduce(): # Signify intent to reproduce
                self.action_api.log_event_to_memory("action_reproduce_intent", {"current_resource": my_state['resource_level']})
        
        elif action_type == "explore_random":
            self.action_api.move(self._get_random_direction())
            self.action_api.log_event_to_memory("action_explore_random", {"direction": "random"})

        else: # Default to random movement if LLM gives an unhandled action
            self.action_api.move(self._get_random_direction())
            self.action_api.log_event_to_memory("action_fallback_random", {"reason": "unhandled_llm_action", "llm_action": planned_action})

        # Log current resource for Aineko to self-monitor
        self.action_api.log_event_to_memory("self_state_update", {"resource_level": self.resource_level, "coords": self.current_coords})


class AdversaryAgent(Entity):
    def __init__(self, entity_id: str, genotype: dict, initial_coords: tuple):
        super().__init__(entity_id, genotype, initial_coords, CellOccupantType.ADVERSARY_AGENT)

    def decide_and_act(self, environment):
        if not self.perception_api or not self.action_api:
            print(f"APIs not set up for {self.entity_id}")
            return

        perception_range = self.genotype.get('perception_range', 1)
        surroundings = self.perception_api.get_surrounding_cells(perception_range)
        my_state = self.perception_api.get_my_state()

        # Adversary specific logic: prioritize attacking Aineko agents
        target_aineiko_id = None
        target_aineiko_coords = None
        for coords, cell_state in surroundings.items():
            if cell_state['occupant'] == CellOccupantType.AINENO_AGENT:
                target_aineiko_id = cell_state['entity_id']
                target_aineiko_coords = coords
                break

        if target_aineiko_id:
            print(f"Adversary {self.entity_id} detected Aineko at {target_aineiko_coords}")
            if np.linalg.norm(np.array(self.current_coords) - np.array(target_aineiko_coords)) <= 1.5: # Adjacent or same cell
                self.action_api.attack(target_aineiko_id)
            else: # Move towards Aineko
                dx = target_aineiko_coords[0] - self.current_coords[0]
                dy = target_aineiko_coords[1] - self.current_coords[1]
                dz = target_aineiko_coords[2] - self.current_coords[2]
                direction = (np.sign(dx), np.sign(dy), np.sign(dz))
                # Validate and execute move
                if self.action_api.move(direction):
                    pass
                else:
                    # Fallback to a valid random move if direct move towards target is blocked
                    self.action_api.move(self.action_api._get_valid_random_direction_vector(self.current_coords))
            return

        # If no Aineko, look for resources if low
        if my_state['resource_level'] < self.genotype.get('resource_seeking_threshold', 40):
            resource_found = False
            for coords, cell_state in surroundings.items():
                if cell_state['occupant'] == CellOccupantType.RESOURCE_NODE and cell_state['resource_level'] > 0:
                    print(f"Adversary {self.entity_id} detected resource at {coords}")
                    if np.linalg.norm(np.array(self.current_coords) - np.array(coords)) <= 1.5: # Adjacent or same cell
                        self.action_api.consume_resource(coords)
                    else: # Move towards resource
                        dx = coords[0] - self.current_coords[0]
                        dy = coords[1] - self.current_coords[1]
                        dz = coords[2] - self.current_coords[2]
                        direction = (np.sign(dx), np.sign(dy), np.sign(dz))
                        # Validate and execute move
                        if self.action_api.move(direction):
                            pass
                        else:
                            # Fallback to a valid random move if direct move towards target is blocked
                            self.action_api.move(self.action_api._get_valid_random_direction_vector(self.current_coords))
                    resource_found = True
                    break
            if resource_found:
                return

        # If no Aineko or resource need, explore or reproduce
        if my_state['resource_level'] > self.genotype.get('reproduction_threshold', 180):
            # Adversaries don't have _get_valid_random_direction_vector in their ActionAPI
            # so we'll need to duplicate the logic or enhance ActionAPI to provide it.
            # For now, simply signal intent. Actual reproduction check is in environment.py
            self.action_api.reproduce()
            return # Action taken
        
        # Default action: random movement (now with validation)
        # Adversaries need a valid random direction function available in their ActionAPI context.
        # Since _get_valid_random_direction_vector is Aineko-specific, we need to add a generic one.
        # For rapid prototyping, I will temporarily make _get_valid_random_direction_vector a method of ActionAPI
        # and then override it for Aineko, or directly duplicate a simplified version here.
        # To avoid over-complicating ActionAPI for all entities, I will make a generic version here.
        
        # --- Temporarily duplicated valid random movement logic for Adversary ---
        valid_moves = []
        for dx, dy, dz in [(x, y, z) for x in [-1, 0, 1] for y in [-1, 0, 1] for z in [-1, 0, 1] if not (x==0 and y==0 and z==0)]:
            new_coords = (self.current_coords[0] + dx, self.current_coords[1] + dy, self.current_coords[2] + dz)
            if self.perception_api.environment._is_valid_coords(new_coords):
                if self.perception_api.environment.grid[new_coords]['occupant'] in [CellOccupantType.EMPTY, CellOccupantType.RESOURCE_NODE]:
                    valid_moves.append((dx, dy, dz))
        
        if valid_moves:
            random_direction = random.choice(valid_moves)
        else:
            random_direction = (0,0,0) # Stay put if no valid moves around
        
        self.action_api.move(random_direction)

if __name__ == '__main__':
    # Test individual entities (requires a dummy environment and memory adapter)
    print("--- Testing Entity classes ---")

    class DummyEnvironment:
        def __init__(self):
            self.entities = {} # entity_id -> entity_obj for self-reference
            self.grid = np.full((10, 10, 1), {'occupant': CellOccupantType.EMPTY, 'entity_id': None, 'resource_level': 0, 'env_factors': {}}, dtype=object)
            self.grid[(5,5,0)]['occupant'] = CellOccupantType.RESOURCE_NODE
            self.grid[(5,5,0)]['resource_level'] = 100

        def get_surrounding_cells(self, coords, perception_range):
            # Simplified dummy perception
            surroundings = {}
            if (5,5,0) != coords and np.linalg.norm(np.array(coords) - np.array((5,5,0))) <= perception_range:
                 surroundings[(5,5,0)] = {'occupant': CellOccupantType.RESOURCE_NODE, 'entity_id': None, 'resource_level': 100, 'env_factors': {}}
            for eid, ent in self.entities.items():
                if ent.current_coords != coords and np.linalg.norm(np.array(coords) - np.array(ent.current_coords)) <= perception_range:
                    surroundings[ent.current_coords] = {'occupant': ent.occupant_type, 'entity_id': ent.entity_id, 'resource_level': ent.resource_level, 'env_factors': {}}

            return surroundings

        def get_cell_state(self, coords):
            if 0 <= coords[0] < 10 and 0 <= coords[1] < 10 and coords[2] == 0:
                return self.grid[coords]
            return None

        def move_entity(self, entity_id, new_coords):
            entity = self.entities[entity_id]
            old_coords = entity.current_coords
            if self.get_cell_state(new_coords) and self.get_cell_state(new_coords)['occupant'] == CellOccupantType.EMPTY:
                self.grid[old_coords]['occupant'] = CellOccupantType.EMPTY
                self.grid[old_coords]['entity_id'] = None
                self.grid[new_coords]['occupant'] = entity.occupant_type
                self.grid[new_coords]['entity_id'] = entity.entity_id
                entity.current_coords = new_coords
                print(f"DummyEnv: {entity_id} moved to {new_coords}")
                return True
            print(f"DummyEnv: {entity_id} failed to move to {new_coords}")
            return False

        def resolve_combat(self, attacker_id, defender_id):
            attacker = self.entities[attacker_id]
            defender = self.entities[defender_id]
            damage = attacker.genotype.get('attack_power', 10)
            defender.resource_level -= damage
            print(f"DummyEnv: {attacker_id} attacked {defender_id}. {defender_id} new resource: {defender.resource_level}")
            if defender.resource_level <= 0:
                print(f"DummyEnv: {defender_id} defeated.")
                # Mark cell as empty, remove from entities
                self.grid[defender.current_coords]['occupant'] = CellOccupantType.EMPTY
                self.grid[defender.current_coords]['entity_id'] = None
                del self.entities[defender_id]
            return True, "Combat resolved"

        def consume_resource_from_cell(self, entity_id, target_coords):
            entity = self.entities[entity_id]
            cell_state = self.get_cell_state(target_coords)
            if cell_state and cell_state['occupant'] == CellOccupantType.RESOURCE_NODE and cell_state['resource_level'] > 0:
                amount = min(cell_state['resource_level'], entity.genotype.get('resource_consumption_rate', 5))
                cell_state['resource_level'] -= amount
                entity.resource_level += amount
                print(f"DummyEnv: {entity_id} consumed {amount} from {target_coords}. Entity resource: {entity.resource_level}")
                if cell_state['resource_level'] <= 0:
                    self.grid[target_coords]['occupant'] = CellOccupantType.EMPTY
                    self.grid[target_coords]['resource_level'] = 0
                return True, "Resource consumed"
            return False, "No resource"


    class DummyMemoryAdapter(MemoryAdapter):
        def __init__(self, agent_id):
            super().__init__(agent_id)
            self.log = []
            print(f"Dummy Memory Adapter for {agent_id} initialized.")

        def log_event(self, event_type: str, details: dict):
            self.log.append({"type": event_type, "details": details})
            # print(f"Memory log for {self.agent_id}: {event_type} - {details}")
            return True

        def query_memory(self, query: str):
            # print(f"Memory query for {self.agent_id}: {query}")
            return f"Dummy response to query: {query}"


    dummy_env = DummyEnvironment()
    genotype_aineko = {'perception_range': 2, 'attack_power': 15, 'defense': 5, 'reproduction_threshold': 150, 'reproduction_cost': 70, 'resource_consumption_rate': 10, 'energy_conversion_efficiency': 1.2, 'sustenance_cost': 5, 'hazard_vulnerability': 2, 'initial_resource': 100}
    genotype_adversary = {'perception_range': 3, 'attack_power': 20, 'defense': 3, 'reproduction_threshold': 180, 'reproduction_cost': 80, 'resource_consumption_rate': 12, 'energy_conversion_efficiency': 1.0, 'sustenance_cost': 6, 'hazard_vulnerability': 1.5, 'initial_resource': 120}

    aineiko = AinekoAgent("Aineko_001", genotype_aineiko, (0,0,0))
    dummy_mem_adapter = DummyMemoryAdapter("Aineko_001")
    aineiko.setup_apis(dummy_env, dummy_mem_adapter)
    dummy_env.entities["Aineko_001"] = aineiko

    adversary = AdversaryAgent("Adversary_001", genotype_adversary, (9,9,0))
    adversary.setup_apis(dummy_env)
    dummy_env.entities["Adversary_001"] = adversary

    # Place entities in the dummy environment's grid
    dummy_env.grid[(0,0,0)]['occupant'] = CellOccupantType.AINENO_AGENT
    dummy_env.grid[(0,0,0)]['entity_id'] = "Aineko_001"
    dummy_env.grid[(9,9,0)]['occupant'] = CellOccupantType.ADVERSARY_AGENT
    dummy_env.grid[(9,9,0)]['entity_id'] = "Adversary_001"


    print("\n--- Aineko Agent Actions ---")
    aineiko.decide_and_act(dummy_env)
    print(f"Aineko current resource: {aineiko.resource_level}")
    print(f"Aineko memory log length: {len(aineiko.memory_adapter.log)}")

    print("\n--- Adversary Agent Actions ---")
    adversary.decide_and_act(dummy_env)
    print(f"Adversary current resource: {adversary.resource_level}")

    # Simulate them moving towards each other and engaging
    print("\n--- Simulating engagement ---")
    aineiko.current_coords = (4,5,0)
    adversary.current_coords = (5,5,0)
    dummy_env.grid[(4,5,0)]['occupant'] = CellOccupantType.AINENO_AGENT
    dummy_env.grid[(4,5,0)]['entity_id'] = "Aineko_001"
    dummy_env.grid[(5,5,0)]['occupant'] = CellOccupantType.ADVERSARY_AGENT
    dummy_env.grid[(5,5,0)]['entity_id'] = "Adversary_001"


    print("\nBefore combat:")
    print(f"Aineko resource: {aineiko.resource_level}")
    print(f"Adversary resource: {adversary.resource_level}")

    # Aineko attacks adversary
    aineiko.decide_and_act(dummy_env) # Aineko will detect and attack
    print("\nAfter Aineko's turn (attacked):")
    if "Adversary_001" in dummy_env.entities:
        print(f"Adversary resource: {dummy_env.entities['Adversary_001'].resource_level}")
    else:
        print("Adversary was defeated!")

    # If adversary survived, it might attack back
    if "Adversary_001" in dummy_env.entities:
        dummy_env.entities["Adversary_001"].decide_and_act(dummy_env)
        print("\nAfter Adversary's turn (attacked back):")
        print(f"Aineko resource: {aineiko.resource_level}")
