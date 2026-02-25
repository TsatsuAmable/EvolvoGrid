from abc import ABC, abstractmethod
from enum import Enum

class CellOccupantType(Enum):
    EMPTY = 0
    AINENO_AGENT = 1
    ADVERSARY_AGENT = 2
    NEUTRAL_ORGANISM = 3
    RESOURCE_NODE = 4
    HAZARD = 5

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
    def get_surrounding_cells(self, perception_range: int):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return {}
        return self.environment.get_surrounding_cells(entity.current_coords, perception_range)

    def get_my_state(self):
        entity = self.environment.entities.get(self.entity_id)
        if not entity:
            return {}
        # Return a copy to prevent external modification of entity's internal state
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
        return self.environment.move_entity(self.entity_id, new_coords)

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

    def log_event_to_memory(self, event_type: str, details: dict):
        """
        Aineko-specific: Logs an event to its graph ontological memory.
        :param event_type: The type of event (e.g., "resource_consumed", "moved", "attacked").
        :param details: A dictionary of details about the event.
        :return: True if logging was successful, False otherwise.
        """
        return self.memory_adapter.log_event(event_type, details)

    def plan_next_action(self, current_perception: dict):
        """
        Aineko-specific: Uses its memory and current perception to plan its next complex action.
        This would typically involve LLM interaction and graph reasoning.
        :param current_perception: The current perceived state from get_surrounding_cells and get_my_state.
        :return: A planned action (e.g., {"action": "move", "direction": (1,0,0)}).
        """
        # Placeholder for complex planning using memory
        print(f"Aineko agent {self.entity_id} is planning its next action using its memory.")
        # Example: if resources are low, plan to find resources
        my_state = self.get_my_state()
        if my_state.get('resource_level', 0) < 50:
            return {"action": "find_resource"}
        # For now, just return a default movement if no specific plan
        return {"action": "move", "direction": (random.choice([-1, 0, 1]), random.choice([-1, 0, 1]), random.choice([-1, 0, 1]))}
