from abc import ABC, abstractmethod

class MemoryAdapter(ABC):
    """
    Abstract Base Class for Aineko's Memory Adapter.
    This adapter provides an interface for Aineko agents to interact with
    their graph ontological memory system, abstracting away the underlying
    database (e.g., Neo4j) implementation.
    """
    def __init__(self, agent_id: str):
        self.agent_id = agent_id

    @abstractmethod
    def log_event(self, event_type: str, details: dict):
        """
        Logs an event into Aineko's memory. This could involve creating new nodes,
        relationships, or updating properties in the graph.
        :param event_type: A string representing the type of event (e.g., "moved", "resource_consumed", "threat_detected").
        :param details: A dictionary containing the details of the event.
        :return: True if the event was logged successfully, False otherwise.
        """
        pass

    @abstractmethod
    def query_memory(self, query: str):
        """
        Queries Aineko's memory system to retrieve information.
        This could be a Cypher query, a natural language query interpreted by an LLM,
        or a structured query based on the ontology.
        :param query: The query string or object.
        :return: The results of the query.
        """
        pass

    @abstractmethod
    def update_strategy(self, new_strategy_data: dict):
        """
        Allows Aineko to update its internal strategies or learned behaviors based on
        simulation outcomes, storing them in its memory.
        :param new_strategy_data: Data representing an updated strategy.
        :return: True if the strategy was updated successfully, False otherwise.
        """
        pass

class SimpleMemoryAdapter(MemoryAdapter):
    """
    A simple, in-memory implementation of the MemoryAdapter for simulation purposes.
    In a full implementation, this would connect to a Neo4j database.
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
        # print(f"[{self.agent_id}] Logged event: {event_type} - {details}")
        return True

    def query_memory(self, query: str):
        """
        Queries Aineko's memory system to retrieve information.
        For the simple adapter, this will act as a context summarizer or retriever
        based on the query, providing information from the event log and strategies.
        """
        # For LLM integration, this would format relevant memory content into a prompt.
        # For now, it's a more sophisticated retrieval from the in-memory log.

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
        # print(f"[{self.agent_id}] LLM Reasoning Prompt: {prompt[:100]}...") # Log first 100 chars
        prompt_lower = prompt.lower()
        
        # Simple rule-based "LLM" for planning
        if "resource low" in prompt_lower and "resource_found" in prompt_lower:
            # Extract coordinates from the "resource_found" events in the prompt
            import re
            match = re.search(r"'coords': \((\d+), (\d+), (\d+)\)", prompt_lower)
            if match:
                coords = tuple(map(int, match.groups()))
                if coords:
                    return {"action": "move_and_consume", "target_coords": coords}
            return {"action": "explore_random"}
        elif "threat_detected" in prompt_lower and "resource_level" in prompt_lower and "high" in prompt_lower:
            return {"action": "attack_threat"}
        elif "threat_detected" in prompt_lower and "resource_level" in prompt_lower and "low" in prompt_lower:
            return {"action": "evade_threat"}
        elif "resource_level" in prompt_lower and "reproduce" in prompt_lower:
            return {"action": "reproduce"}
        
        return {"action": "explore_random"}

    def update_strategy(self, new_strategy_data: dict):
        """
        Stores the new strategy data.
        """
        strategy_name = new_strategy_data.get("name", f"strategy_{len(self.strategies)}")
        self.strategies[strategy_name] = new_strategy_data
        # print(f"[{self.agent_id}] Updated strategy: {strategy_name} - {new_strategy_data}")
        return True

# Example of a more concrete Neo4j implementation (conceptual)
# from neo4j import GraphDatabase

# class Neo4jMemoryAdapter(MemoryAdapter):
#     def __init__(self, agent_id: str, uri: str, user: str, password: str):
#         super().__init__(agent_id)
#         self._driver = GraphDatabase.driver(uri, auth=(user, password))
#         self._create_initial_nodes()

#     def close(self):
#         self._driver.close()

#     def _create_initial_nodes(self):
#         # Example: Ensure the agent node exists
#         with self._driver.session() as session:
#             session.run(f"MERGE (a:Agent {{name: '{self.agent_id}'}})")

#     def log_event(self, event_type: str, details: dict):
#         with self._driver.session() as session:
#             # Example: Create an Event node and link it to the Agent
#             event_uuid = str(uuid.uuid4())
#             query = f"""
#             MATCH (a:Agent {{name: '{self.agent_id}'}})
#             CREATE (e:Event {{uuid: '{event_uuid}', type: '{event_type}', timestamp: datetime(), details: apoc.convert.toJson($details)}})
#             CREATE (a)-[:PERFORMED]->(e)
#             """
#             session.run(query, details=details)
#         return True

#     def query_memory(self, query: str):
#         with self._driver.session() as session:
#             result = session.run(query)
#             return [record for record in result]

#     def update_strategy(self, new_strategy_data: dict):
#         with self._driver.session() as session:
#             strategy_name = new_strategy_data.get("name", "unnamed_strategy")
#             # Example: Create or update a Strategy node linked to the Agent
#             query = f"""
#             MATCH (a:Agent {{name: '{self.agent_id}'}})
#             MERGE (s:Strategy {{name: '{strategy_name}'}})
#             ON CREATE SET s.data = apoc.convert.toJson($new_strategy_data)
#             ON MATCH SET s.data = apoc.convert.toJson($new_strategy_data)
#             MERGE (a)-[:HAS_STRATEGY]->(s)
#             """
#             session.run(query, new_strategy_data=new_strategy_data)
#         return True

if __name__ == "__main__":
    print("--- Testing SimpleMemoryAdapter ---")
    agent_id_test = "TestAineko_007"
    adapter = SimpleMemoryAdapter(agent_id_test)

    # Log some events
    adapter.log_event("moved", {"from": (0,0,0), "to": (1,0,0)})
    adapter.log_event("resource_consumed", {"amount": 50, "location": (1,0,0)})
    adapter.log_event("threat_detected", {"type": "Adversary", "location": (5,5,0)})

    # Query memory
    threats = adapter.query_memory("recent threats")
    print(f"\nQueried threats: {threats}")

    resources = adapter.query_memory("resource locations")
    print(f"Queried resource locations: {resources}")

    general_query = adapter.query_memory("some general info")
    print(f"General query result: {general_query}")

    # Update strategy
    adapter.update_strategy({"name": "evade_and_consume", "rules": ["avoid combat", "prioritize resource gathering"]})
    print(f"\nStrategies after update: {adapter.strategies}")

    # Test another agent's memory
    agent_id_test2 = "TestAineko_008"
    adapter2 = SimpleMemoryAdapter(agent_id_test2)
    adapter2.log_event("moved", {"from": (0,0,0), "to": (0,1,0)})
    print(f"\nAgent 008's memory log length: {len(adapter2.event_log)}")
    print(f"Agent 007's memory log length (should be unchanged): {len(adapter.event_log)}")
