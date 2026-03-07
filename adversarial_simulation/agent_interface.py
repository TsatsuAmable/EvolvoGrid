from abc import ABC, abstractmethod
import random # Import random for _get_random_direction
import numpy as np # Import numpy for norm calculation

# Import CellOccupantType from environment.py to ensure shared definition
from adversarial_simulation.environment import CellOccupantType, Direction

class PerceptionAPI(ABC):
    """
    Abstract Base Class for an entity's perception capabilities within the simulation.
    Defines how an entity can gather information about its surroundings.
    """
    def __init__(self, environment, entity_id):
        self.environment = environment
        self.entity_id = entity_id

    @abstractmethod
    def get_surrounding_cells(self, perception_range: int):
        """
        Returns the state of cells within a given perception range around the entity.
        :param perception_range: The range (in grid units) to perceive.
        :return: A dictionary mapping (x, y, z) coordinates to cell state dictionaries.
        """
        pass

    @abstractmethod
    def get_my_state(self):
        """
        Returns the current state of the entity itself.
        :return: A dictionary containing the entity's current properties (e.g., resource_level, health, current_coords).
        """
        pass

    @abstractmethod
    def get_entity_type(self, cell_coordinates):
        """
        Identifies the type of entity at specific coordinates.
        :param cell_coordinates: A tuple (x, y, z) representing the coordinates.
        :return: CellOccupantType enum or None if no entity.
        """
        pass

class ActionAPI(ABC):
    """
    Abstract Base Class for an entity's action capabilities within the simulation.
    Defines how an entity can perform actions in the environment.
    """
    def __init__(self, environment, entity_id):
        self.environment = environment
        self.entity_id = entity_id

    @abstractmethod
    def move(self, direction_vector: tuple):
        """
        Attempts to move the entity to an adjacent cell in the given direction.
        :param direction_vector: A tuple (dx, dy, dz) representing the direction.
        :return: True if movement was successful, False otherwise.
        """
        pass

    @abstractmethod
    def consume_resource(self, target_cell_coords: tuple):
        """
        Attempts to consume resources from an adjacent (or current) cell.
        :param target_cell_coords: A tuple (x, y, z) representing the coordinates of the cell to consume from.
        :return: True if resources were consumed, False otherwise.
        """
        pass

    @abstractmethod
    def reproduce(self):
        """
        Attempts to reproduce/replicate into an adjacent empty cell.
        Note: The actual spawning of a new entity is handled by the environment/sandbox manager
              based on the entity's intent to reproduce and resources.
        :return: True if reproduction attempt was successful, False otherwise.
        """
        pass

    @abstractmethod
    def attack(self, target_entity_id: str):
        """
        Initiates combat with a perceived adversary.
        :param target_entity_id: The unique ID of the entity to attack.
        :return: True if attack was initiated, False otherwise.
        """
        pass

    @abstractmethod
    def defend(self):
        """
        Activates a defensive posture or ability (if applicable to the entity's phenotype).
        :return: True if defensive action was taken, False otherwise.
        """
        pass

class SimulatedPerceptionAPI(PerceptionAPI):
    # Base class for agents that *do* need to make IPC calls for perception if not Aineko.
    # We will let Aineko override these to use local cache.
    def get_surrounding_cells(self, perception_range: int):
        # This will still trigger IPC in the AgentLocalEnvironmentProxy
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return {}
        return self.environment.get_surrounding_cells(entity.current_coords, perception_range)

    def get_my_state(self):
        # This will still trigger local cache lookup in the AgentLocalEnvironmentProxy
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return {}
        return {
            'entity_id': entity.entity_id,
            'occupant_type': entity.occupant_type,
            'resource_level': entity.resource_level,
            'current_coords': entity.current_coords,
            'genotype': entity.genotype.copy(),
            'fitness_score': entity.fitness_score
        }

    def get_entity_type(self, cell_coordinates):
        cell_state = self.environment.get_cell_state(cell_coordinates)
        if cell_state and cell_state['entity_id']:
            entity = self.environment.entities.get(cell_state['entity_id'])
            if entity:
                return entity.occupant_type
        elif cell_state:
            return cell_state['occupant'] # For RESOURCE_NODE, HAZARD etc.
        return CellOccupantType.EMPTY

class SimulatedActionAPI(ActionAPI):
    def move(self, direction_vector: tuple):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return False
        current_coords = entity.current_coords
        new_coords = (
            current_coords[0] + direction_vector[0],
            current_coords[1] + direction_vector[1],
            current_coords[2] + direction_vector[2]
        )
        success = self.environment.move_entity(self.entity_id, new_coords)
        if success:
            entity.current_coords = new_coords
        return success

    def consume_resource(self, target_cell_coords: tuple):
        success, _ = self.environment.consume_resource_from_cell(self.entity_id, target_cell_coords)
        return success

    def reproduce(self):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return False
        # This only signals intent; actual spawning depends on environment resources and sandbox manager
        # The environment's run_simulation_tick checks for reproduction threshold and handles it.
        # For a sandboxed instance, this might send a message to the sandbox manager.
        return entity.resource_level >= entity.genotype.get('reproduction_threshold', 200)

    def attack(self, target_entity_id: str):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return False
        success, _ = self.environment.resolve_combat(self.entity_id, target_entity_id)
        return success

    def defend(self):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return False
        # Placeholder for defensive action
        print(f"Entity {self.entity_id} is defending.")
        return True

# Aineko-specific APIs
class AinekoPerceptionAPI(SimulatedPerceptionAPI):
    def __init__(self, environment, entity_id, memory_adapter):
        super().__init__(environment, entity_id)
        self.memory_adapter = memory_adapter

    def get_surrounding_cells(self, perception_range: int): # The actual range might not be used, but needed for compatibility
        # Directly return the locally cached surroundings data from the proxy
        return self.environment.get_surrounding_cells(None, None) # Pass None to signify parameters are ignored by proxy

    def get_my_state(self):
        # Retrieve agent's own state from the local_entity_cache in the AgentLocalEnvironmentProxy
        # which is held by self.environment
        entity_obj_in_proxy = self.environment.entities.get(self.entity_id)
        if entity_obj_in_proxy:
            # We need to return a dictionary copy of the entity's relevant state
            return {
                'entity_id': entity_obj_in_proxy.entity_id,
                'occupant_type': entity_obj_in_proxy.occupant_type,
                'resource_level': entity_obj_in_proxy.resource_level,
                'current_coords': entity_obj_in_proxy.current_coords,
                'genotype': entity_obj_in_proxy.genotype.copy(),
                'fitness_score': entity_obj_in_proxy.fitness_score
            }
        return {}

    def get_my_memory(self, query: str):
        """
        Aineko-specific: Queries its own graph ontological memory.
        :param query: A query string for the memory system (e.g., Cypher query fragment or natural language for LLM-backed memory).
        :return: Results from the memory query.
        """
        return self.memory_adapter.query_memory(query)

class AinekoActionAPI(SimulatedActionAPI):
    def __init__(self, environment, entity_id, memory_adapter):
        super().__init__(environment, entity_id)
        self.memory_adapter = memory_adapter
    
    def _get_valid_random_direction_vector(self, current_coords):
        valid_moves = []
        # Access self.environment._is_valid_coords directly
        for dx, dy, dz in [(x, y, z) for x in [-1, 0, 1] for y in [-1, 0, 1] for z in [-1, 0, 1] if not (x==0 and y==0 and z==0)]:
            new_coords = (current_coords[0] + dx, current_coords[1] + dy, current_coords[2] + dz)
            # Use self.environment._is_valid_coords directly
            if self.environment._is_valid_coords(new_coords):
                # Allow movement onto empty cells, or cells with resources
                if self.environment.grid[new_coords]['occupant'] in [CellOccupantType.EMPTY, CellOccupantType.RESOURCE_NODE]:
                    valid_moves.append((dx, dy, dz))
        
        if valid_moves:
            return random.choice(valid_moves)
        return (0,0,0) # Stay put if no valid moves around

    def log_event_to_memory(self, event_type: str, details: dict):
        """
        Aineko-specific: Logs an event to its graph ontological memory.
        :param event_type: The type of event (e.g., "resource_consumed", "moved", "attacked").
        :param details: A dictionary of details about the event.
        :return: True if logging was successful, False otherwise.
        """
        return self.memory_adapter.log_event(event_type, details)

    def plan_next_action(self, current_perception: dict, my_state: dict):
        """
        Aineko-specific: Uses its memory and current perception to plan its next complex action.
        This involves formatting a prompt and using the MemoryAdapter to simulate LLM reasoning.
        :param current_perception: The current perceived state from get_surrounding_cells.
        :param my_state: The current state of the agent itself (from get_my_state).
        :return: A planned action (e.g., {"action": "move", "direction": (1,0,0)}).
        """
        print(f"Aineko agent {self.entity_id} is planning its next action using its memory.")

        # Construct a prompt for the simulated LLM
        prompt_parts = []
        prompt_parts.append(f"Agent {self.entity_id} current state: Resource Level: {my_state.get('resource_level', 0)}, Coords: {my_state.get('current_coords')}")
        prompt_parts.append(f"Perceived surroundings: {current_perception}")
        
        # Add context from memory
        recent_threats = self.memory_adapter.query_memory("recent threats")
        if recent_threats:
            prompt_parts.append(f"Recent memory of threats: {recent_threats}")
        
        recent_resources = self.memory_adapter.query_memory("recent resources")
        if recent_resources:
            prompt_parts.append(f"Recent memory of resources: {recent_resources}")
            
        current_strategies = self.memory_adapter.query_memory("current strategies")
        if current_strategies:
            prompt_parts.append(f"Current strategies: {current_strategies}")

        # Basic decision guidance for the simulated LLM
        if my_state.get('resource_level', 0) < my_state.get('genotype', {}).get('resource_seeking_threshold', 50):
            prompt_parts.append("Agent resource level is low. Prioritize finding resources.")
        elif any(cell['occupant'] == CellOccupantType.ADVERSARY_AGENT for cell in current_perception.values()):
            prompt_parts.append("Adversary detected. Prioritize response to threat.")
        elif my_state.get('resource_level', 0) >= my_state.get('genotype', {}).get('reproduction_threshold', 200):
            prompt_parts.append("Agent has sufficient resources for reproduction. Consider reproducing.")
        else:
            prompt_parts.append("No immediate threats or resource needs. Consider exploration.")

        full_prompt = "\n".join(prompt_parts)
        
        # Simulate LLM reasoning
        planned_action = self.memory_adapter.simulate_llm_reasoning(full_prompt)
        print(f"Agent {self.entity_id} planned action: {planned_action}")

        # Post-process planned movement action for validity
        action_type = planned_action.get("action")
        current_coords = my_state.get('current_coords')

        if action_type == "explore_random" or action_type == "move_to_target":
            # If LLM suggests random exploration or moving without a specific direction,
            # ensure the move is valid using _get_valid_random_direction_vector
            if "direction" not in planned_action or not self.environment._is_valid_coords(
                (current_coords[0] + planned_action["direction"][0],
                 current_coords[1] + planned_action["direction"][1],
                 current_coords[2] + planned_action["direction"][2])
            ):
                valid_direction = self._get_valid_random_direction_vector(current_coords)
                planned_action["direction"] = valid_direction
                print(f"Aineko {self.entity_id} adjusted planned random/invalid move to valid: {valid_direction}")
        
        elif (action_type == "move_and_consume" or action_type == "attack_threat") and "target_coords" in planned_action:
            target_coords = planned_action["target_coords"]
            # Check if target itself is out of bounds
            if not self.environment._is_valid_coords(target_coords):
                print(f"Warning: LLM planned action to out-of-bounds target {target_coords}. Falling back to random exploration.")
                valid_direction = self._get_valid_random_direction_vector(current_coords)
                return {"action": "explore_random", "direction": valid_direction}
            
            # Calculate direction towards target
            dx = target_coords[0] - current_coords[0]
            dy = target_coords[1] - current_coords[1]
            dz = target_coords[2] - current_coords[2]
            direction_vector = (np.sign(dx), np.sign(dy), np.sign(dz)) # Simple step towards target

            # Check if this single step is valid
            new_coords_attempt = (current_coords[0] + direction_vector[0],
                                  current_coords[1] + direction_vector[1],
                                  current_coords[2] + direction_vector[2])
            
            if not self.environment._is_valid_coords(new_coords_attempt):
                 print(f"Warning: LLM planned move step towards {target_coords} is out-of-bounds. Falling back to random exploration.")
                 valid_direction = self._get_valid_random_direction_vector(current_coords)
                 return {"action": "explore_random", "direction": valid_direction}
            
            planned_action["direction"] = direction_vector

        return planned_action
