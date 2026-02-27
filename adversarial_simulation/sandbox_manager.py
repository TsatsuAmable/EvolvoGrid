import multiprocessing
import time
import os
import sys
import uuid
import random

# Assuming these modules will be in the same adversarial_simulation package
from adversarial_simulation.environment import AdversarialEvolvoGrid, CellOccupantType
from adversarial_simulation.entity import AinekoAgent, AdversaryAgent
from adversarial_simulation.memory_adapter import SimpleMemoryAdapter # Using SimpleMemoryAdapter for sandbox

# Define a message queue for communication between sandbox and main orchestrator
# This can be replaced by more robust IPC mechanisms like RPC, sockets, or shared memory
# for a production-level system.

class SandboxMessage:
    def __init__(self, sender_id, message_type, payload):
        self.sender_id = sender_id
        self.message_type = message_type
        self.payload = payload

def agent_sandbox_process(entity_id, entity_type_str, genotype, initial_coords,
                           main_env_queue, agent_local_queue):
    """
    This function represents the code that an individual agent (Aineko or Adversary)
    would run within its own "sandbox" process. It receives environment updates
    and sends actions back.
    """
    print(f"[Sandbox {entity_id}] Process started. Entity type string received: {entity_type_str}")

    # Reconstruct a local, simplified view of the environment and agent
    # In a true sandbox, the agent wouldn't have direct access to the full environment object.
    # Instead, it would receive serialized perception data and send serialized actions.
    # For this conceptual sandbox, we simulate this interaction.
    # We will pass a dummy environment that only implements the necessary methods
    # for the agent's PerceptionAPI and ActionAPI to function.

    # Dummy environment for the agent to call its APIs against
    # This acts as a proxy to the real environment via message queues
    class AgentLocalEnvironmentProxy:
        def __init__(self, main_env_queue, agent_id):
            self.main_env_queue = main_env_queue
            self.agent_id = agent_id
            self.local_entity_cache = {} # Cache for entity states that agent perceives

        def get_surrounding_cells(self, coords, perception_range):
            # Request from main environment
            self.main_env_queue.put(SandboxMessage(self.agent_id, "PERCEPTION_REQUEST",
                                                   {"method": "get_surrounding_cells",
                                                    "coords": coords, "range": perception_range}))
            # Agent will block here waiting for response from main_env_queue.
            # In a real async system, this would be non-blocking with callbacks.
            while True: # Polling loop
                try:
                    msg = agent_local_queue.get(timeout=0.1) # Check for messages from orchestrator
                    if msg.message_type == "PERCEPTION_RESPONSE" and msg.payload["method"] == "get_surrounding_cells":
                        return msg.payload["data"]
                except multiprocessing.queues.Empty:
                    pass # Keep waiting

        def get_cell_state(self, coords):
            # Request from main environment (simplified: agent only knows what it's told)
            # For simplicity, assume agent gets its own state directly or via perception request
            return self.get_surrounding_cells(coords, 0).get(coords, {'occupant': CellOccupantType.EMPTY})

        def move_entity(self, entity_id, new_coords):
            self.main_env_queue.put(SandboxMessage(self.agent_id, "ACTION_REQUEST",
                                                   {"method": "move_entity",
                                                    "entity_id": entity_id, "new_coords": new_coords}))
            # Wait for response (success/failure)
            while True:
                try:
                    msg = agent_local_queue.get(timeout=0.1)
                    if msg.message_type == "ACTION_RESPONSE" and msg.payload["method"] == "move_entity":
                        return msg.payload["success"]
                except multiprocessing.queues.Empty:
                    pass

        def resolve_combat(self, attacker_id, defender_id):
            self.main_env_queue.put(SandboxMessage(self.agent_id, "ACTION_REQUEST",
                                                   {"method": "resolve_combat",
                                                    "attacker_id": attacker_id, "defender_id": defender_id}))
            while True:
                try:
                    msg = agent_local_queue.get(timeout=0.1)
                    if msg.message_type == "ACTION_RESPONSE" and msg.payload["method"] == "resolve_combat":
                        return msg.payload["success"], msg.payload["message"]
                except multiprocessing.queues.Empty:
                    pass

        def consume_resource_from_cell(self, entity_id, target_coords):
            self.main_env_queue.put(SandboxMessage(self.agent_id, "ACTION_REQUEST",
                                                   {"method": "consume_resource_from_cell",
                                                    "entity_id": entity_id, "target_coords": target_coords}))
            while True:
                try:
                    msg = agent_local_queue.get(timeout=0.1)
                    if msg.message_type == "ACTION_RESPONSE" and msg.payload["method"] == "consume_resource_from_cell":
                        return msg.payload["success"], msg.payload["message"]
                except multiprocessing.queues.Empty:
                    pass

        @property
        def entities(self):
            # This is a hack for the entity's setup_apis.
            # In a true proxy, the entity's own state would be passed in a separate message.
            # Here, we assume the entity object itself is modified by the sandbox manager
            # before each tick, so the agent has its up-to-date state.
            return {self.agent_id: self.local_entity_cache.get(self.agent_id)}

    local_env_proxy = AgentLocalEnvironmentProxy(main_env_queue, entity_id)

    # Initialize entity in its sandbox
    if entity_type_str == "AINENO_AGENT":
        memory_adapter = SimpleMemoryAdapter(entity_id)
        entity = AinekoAgent(entity_id, genotype, initial_coords)
        entity.setup_apis(local_env_proxy, memory_adapter)
    elif entity_type_str == "ADVERSARY_AGENT":
        entity = AdversaryAgent(entity_id, genotype, initial_coords)
        entity.setup_apis(local_env_proxy)
    else:
        print(f"[Sandbox {entity_id}] Unknown entity type: {entity_type_str}. Exiting.")
        return

    # Set initial resource level from genotype as well
    entity.resource_level = genotype.get('initial_resource', 100)
    entity.current_coords = initial_coords # Ensure agent's own state reflects starting position
    local_env_proxy.local_entity_cache[entity_id] = entity # Store for proxy to return in .entities


    while True:
        # Wait for "TICK" message from the main orchestrator
        tick_message = None
        while tick_message is None:
            try:
                msg = agent_local_queue.get(timeout=0.1) # Non-blocking check
                if msg.message_type == "TICK":
                    tick_message = msg
                elif msg.message_type == "UPDATE_STATE":
                    # Orchestrator sends updated state of THIS entity
                    entity.resource_level = msg.payload.get("resource_level", entity.resource_level)
                    entity.current_coords = msg.payload.get("current_coords", entity.current_coords)
                    entity.fitness_score = msg.payload.get("fitness_score", entity.fitness_score)
                    local_env_proxy.local_entity_cache[entity_id] = entity # Update cache
                elif msg.message_type == "TERMINATE":
                    print(f"[Sandbox {entity_id}] Terminating.")
                    return # Exit process
                elif msg.message_type == "PERCEPTION_RESPONSE" or msg.message_type == "ACTION_RESPONSE":
                    # These are responses to requests the agent made; they will be handled by the proxy
                    # by the blocking `get` calls when the agent performed an action.
                    # If this happens here, it means the agent isn't currently waiting,
                    # so we should put it back for when it does.
                    agent_local_queue.put(msg)
                else:
                    print(f"[Sandbox {entity_id}] Received unexpected message: {msg.message_type}")

            except multiprocessing.queues.Empty:
                pass # Continue waiting


        # Once a TICK message is received, the agent performs its decision-making and actions
        print(f"[Sandbox {entity_id}] Performing actions for tick {tick_message.payload['current_tick']}")
        entity.decide_and_act(local_env_proxy) # Agent acts, sending requests through local_env_proxy

        # After acting, send its updated internal state back to the orchestrator
        # This includes its current resource_level, coords, fitness, and any reproduction requests.
        main_env_queue.put(SandboxMessage(entity_id, "AGENT_STATE_UPDATE", {
            "resource_level": entity.resource_level,
            "current_coords": entity.current_coords,
            "fitness_score": entity.fitness_score,
            "wants_to_reproduce": entity.resource_level >= entity.genotype.get('reproduction_threshold', 200) # Simplified check
        }))

class SandboxManager:
    def __init__(self, environment: AdversarialEvolvoGrid):
        self.environment = environment
        self.active_sandboxes = {} # entity_id -> {'process': Process, 'queue': Queue, 'entity_obj': Entity}
        self.main_env_queue = multiprocessing.Queue() # For agents to send messages to main env
        self.spawn_requests = [] # Store reproduction requests

    def spawn_entity_in_sandbox(self, entity_id: str, entity_type: CellOccupantType, genotype: dict, initial_coords: tuple):
        if entity_id in self.active_sandboxes:
            print(f"Error: Entity {entity_id} already exists.")
            return False

        agent_local_queue = multiprocessing.Queue() # For main env to send messages to this agent

        entity_type_str = entity_type.name # Pass string to sandbox process
        print(f"[SandboxManager] Spawning {entity_id} with entity_type_str: {entity_type_str}")

        process = multiprocessing.Process(
            target=agent_sandbox_process,
            args=(entity_id, entity_type_str, genotype, initial_coords,
                  self.main_env_queue, agent_local_queue)
        )
        process.start()

        # Add the entity object to the main environment's registry immediately
        # (its decision-making will be handled by the sandbox process)
        if entity_type.name == "AINENO_AGENT":
            entity_obj = AinekoAgent(entity_id, genotype, initial_coords)
        elif entity_type.name == "ADVERSARY_AGENT":
            entity_obj = AdversaryAgent(entity_id, genotype, initial_coords)
        else:
            print(f"Unknown entity type {entity_type.name} for spawning.")
            process.terminate()
            return False

        # Note: The entity_obj in the main environment doesn't have its APIs set up,
        # because its API calls are proxied through the sandbox process.
        # Its state (resource_level, coords etc.) will be updated via messages from the sandbox.
        self.environment.add_entity(entity_id, entity_obj, initial_coords)

        self.active_sandboxes[entity_id] = {
            'process': process,
            'queue': agent_local_queue,
            'entity_obj': entity_obj # Reference to the entity object in main env's registry
        }
        print(f"Sandbox for {entity_id} spawned.")
        return True

    def terminate_sandbox(self, entity_id: str):
        if entity_id in self.active_sandboxes:
            sandbox = self.active_sandboxes.pop(entity_id)
            sandbox['queue'].put(SandboxMessage(None, "TERMINATE", {})) # Signal termination
            sandbox['process'].join(timeout=1) # Give it a moment to terminate gracefully
            if sandbox['process'].is_alive():
                sandbox['process'].terminate()
                print(f"Sandbox for {entity_id} force-terminated.")
            else:
                print(f"Sandbox for {entity_id} terminated gracefully.")

            self.environment.remove_entity(entity_id) # Remove from environment as well
            return True
        return False

    def process_agent_messages(self):
        # Process all messages from agents before the main environment tick
        messages_to_process = []
        while not self.main_env_queue.empty():
            try:
                msg = self.main_env_queue.get_nowait()
                messages_to_process.append(msg)
            except multiprocessing.queues.Empty:
                break

        # print(f"Processing {len(messages_to_process)} agent messages.")
        for msg in messages_to_process:
            if msg.message_type == "PERCEPTION_REQUEST":
                # Handle perception requests from agents
                entity_obj = self.active_sandboxes.get(msg.sender_id, {}).get('entity_obj')
                if not entity_obj: continue

                method = msg.payload["method"]
                if method == "get_surrounding_cells":
                    coords = msg.payload["coords"]
                    perception_range = msg.payload["range"]
                    data = self.environment.get_surrounding_cells(coords, perception_range)
                    # Respond to the agent's local queue
                    self.active_sandboxes[msg.sender_id]['queue'].put(
                        SandboxMessage("Orchestrator", "PERCEPTION_RESPONSE",
                                       {"method": method, "data": data})
                    )
            elif msg.message_type == "ACTION_REQUEST":
                # Handle action requests from agents
                entity_obj = self.active_sandboxes.get(msg.sender_id, {}).get('entity_obj')
                if not entity_obj: continue

                method = msg.payload["method"]
                success = False
                message = ""
                if method == "move_entity":
                    success = self.environment.move_entity(msg.payload["entity_id"], msg.payload["new_coords"])
                    if success:
                        entity_obj.current_coords = msg.payload["new_coords"] # Update orchestrator's view immediately
                elif method == "resolve_combat":
                    success, message = self.environment.resolve_combat(msg.payload["attacker_id"], msg.payload["defender_id"])
                    # If defender was defeated, it's removed by environment, so we need to terminate its sandbox
                    if success and "defeated" in message:
                        self.terminate_sandbox(msg.payload["defender_id"])
                elif method == "consume_resource_from_cell":
                    success, message = self.environment.consume_resource_from_cell(msg.payload["entity_id"], msg.payload["target_coords"])
                
                self.active_sandboxes[msg.sender_id]['queue'].put(
                    SandboxMessage("Orchestrator", "ACTION_RESPONSE",
                                   {"method": method, "success": success, "message": message})
                )
            elif msg.message_type == "AGENT_STATE_UPDATE":
                # Update the main environment's entity object with latest state from sandbox
                entity_id = msg.sender_id
                if entity_id in self.active_sandboxes:
                    entity_obj = self.active_sandboxes[entity_id]['entity_obj']
                    entity_obj.resource_level = msg.payload["resource_level"]
                    entity_obj.current_coords = msg.payload["current_coords"]
                    entity_obj.fitness_score = msg.payload["fitness_score"]
                    # If agent wants to reproduce, add to spawn requests
                    if msg.payload["wants_to_reproduce"]:
                        self.spawn_requests.append({
                            "parent_id": entity_id,
                            "genotype": entity_obj.genotype.copy(), # Pass a copy
                            "entity_type": entity_obj.occupant_type
                        })
            else:
                print(f"SandboxManager received unhandled message type: {msg.message_type} from {msg.sender_id}")


    def distribute_tick_signal(self, current_tick):
        # Send tick signal to all active sandboxes
        for entity_id, sandbox in list(self.active_sandboxes.items()):
            # Also send the entity's current state from the orchestrator's perspective
            # so the sandbox process has an up-to-date internal representation of itself.
            entity_obj = sandbox['entity_obj']
            sandbox['queue'].put(SandboxMessage("Orchestrator", "UPDATE_STATE", {
                "resource_level": entity_obj.resource_level,
                "current_coords": entity_obj.current_coords,
                "fitness_score": entity_obj.fitness_score,
            }))
            sandbox['queue'].put(SandboxMessage("Orchestrator", "TICK", {"current_tick": current_tick}))

    def handle_reproduction_requests(self):
        new_spawn_requests = list(self.spawn_requests)
        self.spawn_requests = [] # Clear for next tick

        for req in new_spawn_requests:
            parent_id = req["parent_id"]
            parent_entity = self.environment.entities.get(parent_id)
            if not parent_entity or parent_entity.resource_level < parent_entity.genotype.get('reproduction_threshold', 200):
                # Parent died or no longer has resources, skip reproduction
                continue

            new_genotype = req["genotype"]
            # Apply mutation to the new genotype
            mutation_rate = new_genotype.get('mutation_rate', 0.05)
            # Create a dummy entity to use its mutation method
            dummy_entity = AinekoAgent(f"temp_mutator_{uuid.uuid4()}", new_genotype, (0,0,0))
            dummy_entity.apply_mutation(mutation_rate)
            mutated_genotype = dummy_entity.genotype

            new_entity_id = f"{req['entity_type'].name}_{uuid.uuid4().hex[:8]}"
            new_coords = self.environment.get_random_empty_adjacent_cell(parent_entity.current_coords)

            if new_coords:
                if self.spawn_entity_in_sandbox(new_entity_id, req['entity_type'], mutated_genotype, new_coords):
                    parent_entity.resource_level -= parent_entity.genotype.get('reproduction_cost', 100)
                    print(f"Entity {parent_id} successfully reproduced {new_entity_id} at {new_coords}")
            else:
                print(f"Entity {parent_id} wanted to reproduce but no empty cell found near {parent_entity.current_coords}.")


    def cleanup_sandboxes(self):
        for entity_id in list(self.active_sandboxes.keys()):
            if entity_id not in self.environment.entities: # If entity is removed from environment
                self.terminate_sandbox(entity_id)

    def shutdown_all(self):
        print("Shutting down all sandboxes...")
        for entity_id in list(self.active_sandboxes.keys()):
            self.terminate_sandbox(entity_id)
        print("All sandboxes shut down.")


if __name__ == "__main__":
    # Basic test of SandboxManager
    print("--- Testing SandboxManager ---")
    grid_size = (10, 10, 1)
    env = AdversarialEvolvoGrid(size=grid_size, initial_resource_density=0.15, hazard_density=0.02)
    sandbox_manager = SandboxManager(env)

    genotype_aineko = {
        'initial_resource': 150, 'perception_range': 2, 'attack_power': 15, 'defense': 5,
        'reproduction_threshold': 200, 'reproduction_cost': 70, 'resource_consumption_rate': 10,
        'energy_conversion_efficiency': 1.2, 'sustenance_cost': 5, 'hazard_vulnerability': 2,
        'resource_seeking_threshold': 50, 'mutation_rate': 0.1
    }
    genotype_adversary = {
        'initial_resource': 120, 'perception_range': 3, 'attack_power': 20, 'defense': 3,
        'reproduction_threshold': 180, 'reproduction_cost': 80, 'resource_consumption_rate': 12,
        'energy_conversion_efficiency': 1.0, 'sustenance_cost': 6, 'hazard_vulnerability': 1.5,
        'resource_seeking_threshold': 40, 'mutation_rate': 0.05
    }

    # Spawn initial agents
    sandbox_manager.spawn_entity_in_sandbox(
        "Aineko_001", CellOccupantType.AINENO_AGENT, genotype_aineko, (0,0,0)
    )
    sandbox_manager.spawn_entity_in_sandbox(
        "Adversary_001", CellOccupantType.ADVERSARY_AGENT, genotype_adversary, (9,9,0)
    )
    sandbox_manager.spawn_entity_in_sandbox(
        "Adversary_002", CellOccupantType.ADVERSARY_AGENT, genotype_adversary, (5,5,0)
    )

    max_ticks = 20
    for tick in range(max_ticks):
        print(f"\n--- Orchestrator Tick {tick+1} ---")

        # 1. Orchestrator processes messages from agents (perception/action requests, state updates)
        sandbox_manager.process_agent_messages()

        # 2. Handle any reproduction requests that came in during message processing
        sandbox_manager.handle_reproduction_requests()

        # 3. Main environment performs its own updates (resource regeneration, hazard changes, entity death checks)
        # Note: environment.run_simulation_tick() also reduces sustenance, removes dead entities etc.
        # It's crucial that entity state is synchronized between sandbox and main env.
        env.run_simulation_tick() # This will mainly handle environmental updates and entity resource drain

        # Check for dead entities and clean up their sandboxes
        sandbox_manager.cleanup_sandboxes()

        # 4. Orchestrator sends "TICK" signal to all active agents in their sandboxes
        sandbox_manager.distribute_tick_signal(tick + 1)

        # Optional: Display current state for debugging
        print("\n--- Current Grid State (Occupants) ---")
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

        print("\nActive Entities:")
        if not env.entities:
            print("No active entities remaining.")
            break
        for eid, entity in env.entities.items():
            print(f"- {entity.entity_id} ({entity.occupant_type.name}) at {entity.current_coords}, Resources: {entity.resource_level:.2f}")

        if not sandbox_manager.active_sandboxes:
            print("All sandboxes terminated. Simulation finished.")
            break

        time.sleep(0.1) # Slow down for readability

    sandbox_manager.shutdown_all()
    print("SandboxManager test finished.")
