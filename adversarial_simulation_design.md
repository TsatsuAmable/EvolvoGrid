# Adversarial Evolutionary Simulation Design for GSV Aineko (Synthesized)

**Note:** The original `adversarial_simulation_design.md` was not found. This document has been synthesized by combining concepts from `evolvo_design.md` (Cellular Automata Life Simulation) and `design_document.md` (GSV Aineko Graph Ontological Memory System), with an added adversarial layer, to fulfill the task requirements.

## 1. Introduction

This design outlines an adversarial evolutionary simulation environment for GSV Aineko. The primary goal is to create a dynamic, challenging ecosystem where Aineko instances (agents) can evolve and adapt against evolving adversaries or environmental pressures. This simulation will leverage principles from cellular automata for environmental dynamics and integrate Aineko's graph ontological memory system for sophisticated agent behavior and learning.

## 2. Core Simulation Environment: Adversarial EvolvoGrid

The simulation will be based on an extended version of the EvolvoGrid concept, incorporating adversarial elements.

### 2.1. CA Cube: State Representation

*   **Cube:** A 3D array of cells (e.g., `100x100x100` for initial scope, scalable). Each cell represents a discrete unit of space.
*   **Cell State:** Each cell will store:
    *   `Occupied/Empty`: Boolean.
    *   `Entity ID`: Unique identifier if occupied by an Aineko instance, an Adversary instance, or a neutral organism.
    *   `Resource Level`: Integer (e.g., 0-100, representing local energy/nutrients).
    *   `Environmental Factors`: (e.g., temperature, light intensity, radiation, hazard level) influencing survival and behavior.
    *   `Occupant Type`: `AINENO_AGENT`, `ADVERSARY_AGENT`, `NEUTRAL_ORGANISM`, `RESOURCE_NODE`, etc.

### 2.2. Entity Representation: Aineko Instances and Adversaries

Both Aineko instances and Adversary instances will be entities within the simulation, sharing some core characteristics but differing in goals and behaviors.

*   **Genetic Material (DNA/Ruleset):** Each entity will possess a genotype/ruleset dictating its phenotype.
    *   **Phenotype (Ruleset):** Dictates:
        *   `Movement`: Navigation within the grid.
        *   `Interaction with Neighbors`: Resource consumption, defense, attack, cooperation.
        *   `Reproduction Threshold`: Minimum resource for reproduction/replication.
        *   `Mutation Rate`: Genetic change likelihood.
        *   `Resource Consumption Rate`: Energy usage.
        *   `Energy Conversion Efficiency`: Resource to energy conversion.
        *   `Attack/Defense Capabilities`: Parameters for combat.
        *   `Perception Range`: How far it can sense other entities or resources.
        *   `Goal/Directive`: High-level objective (e.g., Aineko: `SURVIVE`, `OPTIMIZE_RESOURCE_GATHERING`, `DEFEAT_ADVERSARY`; Adversary: `DESTROY_AINENO`, `SPREAD`).

*   **Aineko Integration:** Each `AINENO_AGENT` in the simulation will be linked to a simplified instance of Aineko's Graph Ontological Memory System. This memory will inform its decision-making beyond simple genetic rules.
    *   Aineko's internal state (e.g., current task, perceived threats, learned strategies) will be represented as nodes/relationships in its local graph memory.
    *   The memory will be updated based on sensory input from the simulation environment.
    *   Decision-making will involve querying its graph memory to plan actions.

### 2.3. Evolutionary Cycle (Adversarial)

*   **Synchronous Update:** The grid updates in discrete time steps (generations).
*   **Reproduction/Replication:**
    *   When an entity's resource level exceeds a `Reproduction Threshold`, it creates a new instance in an adjacent `Empty` cell.
    *   New instance inherits parent's `Genotype`.
    *   `Mutation Rate` applies.
    *   For Aineko instances, this could represent replication or spawning sub-agents.
*   **Selection (Death/Destruction):**
    *   If an entity's `Resource Level` falls to zero for a sustained period, or it is defeated in combat, it dies, and its cell becomes `Empty`.
    *   `Environmental Factors` (e.g., extreme radiation, resource scarcity) can increase mortality.
    *   Combat: `AINENO_AGENT` vs `ADVERSARY_AGENT` (or `NEUTRAL_ORGANISM`). Outcome based on `Attack/Defense Capabilities` and environmental factors.
*   **Fitness Function (Multi-faceted):**
    *   For Aineko: `Fitness = Survival_Duration + Resource_Accumulation + Adversary_Defeated_Count - Damage_Sustained`.
    *   For Adversary: `Fitness = Survival_Duration + Aineko_Destroyed_Count + Spread_Factor`.
    *   This dual fitness function drives the adversarial nature.

## 3. Resource & Environmental Management

*   **Global Resource Pool:** Resources distributed across the grid, potentially with dynamic regeneration or depletion based on environmental rules.
*   **Dynamic Environmental Factors:**
    *   **Resource Distribution:** Can shift over time (e.g., resource veins appear/disappear).
    *   **Hazards:** Zones of high radiation, extreme temperatures, or other damaging effects.
    *   **Dynamic Spawning:** New resource nodes, neutral organisms, or adversary instances can appear.

## 4. Adversarial Dynamics

The core of this simulation is the adversarial relationship.

*   **Competing Goals:** Aineko aims to survive, optimize, and potentially overcome adversaries. Adversaries aim to disrupt, destroy, or out-compete Aineko.
*   **Co-evolution:** Both Aineko and Adversary instances evolve in response to each other. Successful strategies by one lead to evolutionary pressure on the other.
*   **Emergent Strategies:** The simple rules, combined with genetic evolution and Aineko's learning capabilities, should lead to complex emergent behaviors and strategies.

## 5. Agent-Environment Interaction APIs

These APIs define how Aineko instances (and potentially adversaries) perceive and act within the simulation.

### 5.1. Perception API

*   `get_surrounding_cells(range)`: Returns state of cells within a given range (e.g., occupant type, resource level, environmental factors).
*   `get_my_state()`: Returns current entity's state (resource level, health, genetic code, current location).
*   `get_entity_type(cell_coordinates)`: Identifies the type of entity at specific coordinates.

### 5.2. Action API

*   `move(direction)`: Attempts to move to an adjacent cell. Returns success/failure.
*   `consume_resource(target_cell)`: Attempts to consume resources from an adjacent (or current) cell.
*   `reproduce()`: Attempts to replicate/reproduce into an adjacent empty cell.
*   `attack(target_entity_id)`: Initiates combat with a perceived adversary.
*   `defend()`: Activates defensive posture (if applicable to phenotype).
*   `log_event_to_memory(event_type, details)`: Aineko-specific API to update its graph memory with simulation events.
*   `query_memory(query_string)`: Aineko-specific API to retrieve information from its graph memory to inform decisions.

## 6. Sandboxed Instance Preparation

Each Aineko instance, and potentially each adversary, will run in a sandboxed environment to isolate its execution and manage resources.

### 6.1. Instance Lifecycle Management

*   `spawn_instance(entity_type, initial_genotype, initial_location)`: Creates and initializes a new entity process.
*   `terminate_instance(entity_id)`: Stops and cleans up an entity process.
*   `pause_instance(entity_id)` / `resume_instance(entity_id)`: Control execution.

### 6.2. Resource Isolation

*   Each instance gets dedicated (or capped) CPU and memory resources.
*   Network access might be restricted or simulated.
*   File system access confined to instance-specific directories.

### 6.3. Communication Interface

*   A defined communication channel between the main simulation orchestrator and each sandboxed instance for API calls (perception, action) and state reporting. This could be message queues, shared memory, or RPC.

## 7. Implementation Plan (Modules)

*   `adversarial_simulation/environment.py`: Implements the `AdversarialEvolvoGrid` (CA Cube, cell states, environmental factors, global resource management, simulation loop, combat resolution).
*   `adversarial_simulation/agent_interface.py`: Defines the `PerceptionAPI` and `ActionAPI` for entities to interact with the environment.
*   `adversarial_simulation/entity.py`: Base class for `AinekoAgent` and `AdversaryAgent`, handling genetics, resource levels, and basic behaviors informed by phenotype. Integrates with `agent_interface.py`.
*   `adversarial_simulation/sandbox_manager.py`: Manages the lifecycle and resource isolation for individual `AinekoAgent` and `AdversaryAgent` instances.
*   `adversarial_simulation/memory_adapter.py`: (Aineko-specific) Adapts Aineko's Graph Ontological Memory System (`design_document.md`) for use within the simulation, potentially as a lightweight in-memory graph or through an API call to a persistent service.

## 8. Conclusion

This synthesized design provides a framework for an adversarial evolutionary simulation where Aineko instances can evolve and learn against dynamic threats. By integrating cellular automata principles with Aineko's sophisticated memory system, the simulation offers a rich environment for developing and testing advanced AI behaviors and hardening strategies.
