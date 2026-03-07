from abc import ABC, abstractmethod
import random # Import random for choice
import re # Import re for regex

class MemoryAdapter(ABC):
    """
    Abstract Base Class for Aineko's Memory Adapter.
    """
    def __init__(self, agent_id: str):
        self.agent_id = agent_id

    @abstractmethod
    def log_event(self, event_type: str, details: dict):
        pass

    @abstractmethod
    def query_memory(self, query: str):
        pass

    @abstractmethod
    def update_strategy(self, new_strategy_data: dict):
        pass

class SimpleMemoryAdapter(MemoryAdapter):
    """
    A simple, in-memory implementation of the MemoryAdapter for simulation purposes.
    """
    def __init__(self, agent_id: str):
        super().__init__(agent_id)
        self.event_log = []
        self.strategies = {}
        print(f"SimpleMemoryAdapter for {agent_id} initialized (in-memory).")

    def log_event(self, event_type: str, details: dict):
        event = {
            "timestamp": "CURRENT_SIM_TIME", # In a real system, this would be a real timestamp
            "agent_id": self.agent_id,
            "event_type": event_type,
            "details": details
        }
        self.event_log.append(event)
        return True

    def query_memory(self, query: str):
        """
        Queries Aineko's memory system to retrieve information.
        For the simple adapter, this will act as a context summarizer or retriever
        based on the query, providing information from the event log and strategies.
        """
        results = []
        if "events" in query.lower():
            event_type_filter = None
            if "threat" in query.lower():
                event_type_filter = "threat_detected"
            elif "resource" in query.lower():
                event_type_filter = "resource_found"
            elif "movement" in query.lower():
                event_type_filter = "moved"

            if event_type_filter:
                results.extend([e for e in self.event_log if e["event_type"] == event_type_filter])
            else:
                results.extend(self.event_log)

        if "strategies" in query.lower():
            results.append({"strategies": self.strategies})

        if not results:
            return {"result": f"No specific data found for query: '{query}', available events count: {len(self.event_log)}"}
        return results

    def simulate_llm_reasoning(self, prompt: str):
        """
        Simulates an LLM call for reasoning based on a given prompt.
        In a real scenario, this would involve calling a language model API.
        For rapid prototyping, this provides a deterministic, rule-based response.
        """
        prompt_lower = prompt.lower()
        
        # --- Enhanced Resource Seeking ---
        if "resource low" in prompt_lower:
            resource_locations = []
            # Extract coordinates from perceived surroundings
            perceived_resources = re.findall(r"'occupant': <CellOccupantType.RESOURCE_NODE: 4>, 'entity_id': None, 'resource_level': \d+, 'env_factors': {}, 'coords': \((\d+), (\d+), (\d+)\)", prompt)
            for x, y, z in perceived_resources:
                resource_locations.append(tuple(map(int, (x, y, z))))
            
            # Extract coordinates from recent memory
            memory_resources = re.findall(r"'event_type': 'resource_found', 'details': \{'coords': \((\d+), (\d+), (\d+)\)", prompt)
            for x, y, z in memory_resources:
                resource_locations.append(tuple(map(int, (x, y, z))))

            if resource_locations:
                # Prioritize a random nearby resource
                # In a real LLM, this would be more intelligent (e.g., closest, richest)
                target_coords = random.choice(resource_locations)
                return {"action": "move_and_consume", "target_coords": target_coords}
            else:
                return {"action": "explore_random"} # No known resources, must explore
        
        # --- Threat Response ---
        if "adversary detected" in prompt_lower:
            # Extract current resource level from prompt
            current_resource_match = re.search(r"resource level: (\d+)", prompt_lower)
            current_resource = int(current_resource_match.group(1)) if current_resource_match else 100 # Default

            genotype_resource_high_threshold = 100 # Placeholder, should be from genotype
            genotype_resource_low_threshold = 50 # Placeholder, should be from genotype
            
            if current_resource >= genotype_resource_high_threshold: # If resources are high, attack
                threat_locations = []
                perceived_threats = re.findall(r"'occupant': <CellOccupantType.ADVERSARY_AGENT: 2>, 'entity_id': '([^']+)', 'resource_level': \d+, 'env_factors': {}, 'coords': \((\d+), (\d+), (\d+)\)", prompt)
                for threat_id, x, y, z in perceived_threats:
                    threat_locations.append({"threat_id": threat_id, "coords": tuple(map(int, (x,y,z)))})
                
                if threat_locations:
                    target_threat = random.choice(threat_locations) # Randomly choose one to attack
                    return {"action": "attack_threat", "target_entity_id": target_threat["threat_id"], "target_coords": target_threat["coords"]}
                else:
                    return {"action": "explore_random"} # Adversary detected, but no specific coords to attack?

            elif current_resource < genotype_resource_low_threshold: # If resources are low, evade
                return {"action": "evade_threat"}

        # --- Reproduction ---
        if "sufficient resources for reproduction" in prompt_lower:
            return {"action": "reproduce"}
        
        # --- Default Exploration ---
        return {"action": "explore_random"}

    def update_strategy(self, new_strategy_data: dict):
        """
        Stores the new strategy data.
        """
        strategy_name = new_strategy_data.get("name", f"strategy_{len(self.strategies)}")
        self.strategies[strategy_name] = new_strategy_data
        return True
