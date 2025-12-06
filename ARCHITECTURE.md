# Architecture Deep Dive

## System Design

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Multi-User Clients                            │
│  Browser 1 (Alice)        Browser 2 (Bob)        Browser 3 (Charlie) │
└──────────┬────────────────────┬────────────────────────┬─────────┘
           │                    │                        │
      WebSocket              WebSocket              WebSocket
           │                    │                        │
    ┌──────▼─────────────────────▼────────────────────────▼──────┐
    │          Nginx Load Balancer (Sticky Sessions)             │
    │  - Round-robin with least_conn algorithm                   │
    │  - WebSocket upgrade headers                               │
    │  - Connection persistence                                  │
    └────────────┬───────────────────────────────────────────────┘
                 │
         ┌───────┴────────┐
         │                │
    ┌────▼────┐      ┌────▼────┐
    │Backend-1│      │Backend-2│
    │Port 8000│      │Port 8001│
    └────┬────┘      └────┬────┘
         │                │
    ┌────▼────────────────▼────┐
    │  In-Memory Structures:    │
    │                           │
    │  rooms = {                │
    │    "room-1": Room obj,    │
    │    "room-2": Room obj,    │
    │    ...                    │
    │  }                        │
    │                           │
    │  clients = {              │
    │    "uuid-1": "room-1",    │
    │    "uuid-2": "room-1",    │
    │    ...                    │
    │  }                        │
    └────┬─────────────────┬────┘
         │                 │
         │            ┌────▼──────────────┐
         │            │  CRDT Engine      │
         │            │  (Yjs Per Room)   │
         │            │                   │
         │            │  Room-1 Doc:      │
         │            │  ├─ title         │
         │            │  ├─ content       │
         │            │  └─ participants  │
         │            │                   │
         │            │  Room-2 Doc:      │
         │            │  ├─ title         │
         │            │  ├─ content       │
         │            │  └─ participants  │
         │            └────────────────────┘
         │
    ┌────▼──────────────────────────────────────────┐
    │          Redis (Central State Store)          │
    │                                               │
    │  Pub/Sub Channels:                           │
    │  ├─ room_updates (broadcasts)                │
    │                                               │
    │  Data:                                        │
    │  ├─ room_state:room-1 (Yjs update bytes)    │
    │  ├─ room_state:room-2 (Yjs update bytes)    │
    │  └─ metrics (optional)                       │
    └────────────────────────────────────────────┘
```

---

## Component Breakdown

### 1. FastAPI Backend (`main.py`)

#### Responsibilities
- Accept WebSocket connections
- Manage room lifecycle
- Broadcast updates to connected clients
- Track metrics
- Coordinate with Redis

#### Key Endpoints

```
GET /health
  ├─ Check service health
  └─ Returns: {"status": "healthy", "instance_id": "..."}

GET /metrics
  ├─ Collect and expose metrics
  └─ Returns: {
       "active_rooms": 2,
       "connected_clients": 3,
       "total_updates": 1000,
       "rooms": [...]
     }

WebSocket /ws/{room_id}/{user_name}
  ├─ Accept client connection
  ├─ Initialize room if needed
  ├─ Broadcast updates to room
  ├─ Handle disconnection
  └─ Clean up empty rooms
```

#### Message Processing Flow

```
Client sends: {"type": "update", "update_data": "..."}
                          ↓
                  Backend receives
                          ↓
                Decode base64 update
                          ↓
            Apply to room's Yjs document
                          ↓
        Broadcast to other clients in room ◄─────┐
                          ↓                       │
        Publish to Redis pub/sub ─────────→ Other instances
                          ↓
      Persist to Redis (every 10 updates)
```

### 2. Yjs CRDT Engine

#### What is CRDT?

**CRDT = Conflict-Free Replicated Data Type**

A data structure that automatically resolves conflicts during concurrent edits without coordination.

#### How Yjs Implements CRDT

```python
# Example: Two clients editing simultaneously

Client A (Instance 1):
  timestamp: 10:00:00.100
  change: Insert "Alice" at position 0
  unique_id: A1 (client_id + seq_number)

Client B (Instance 2):
  timestamp: 10:00:00.101
  change: Insert "Bob" at position 0
  unique_id: B1

# Without CRDT (risky):
Instance 1 result: "Bob"        # Last write wins
Instance 2 result: "Alice"      # Different! ✗

# With Yjs CRDT (safe):
Instance 1 result: "AliceBob"   # Deterministic merge
Instance 2 result: "AliceBob"   # Same result! ✓
```

#### Yjs Data Structure

```
YDoc (Document Root)
├─ YMap (Shared Map)
│  ├─ "title" → YText → "My Document"
│  ├─ "content" → YText → "Lorem ipsum..."
│  └─ "participants" → YMap
│     ├─ "client-1" → {"name": "Alice", "color": "#FF6B6B"}
│     └─ "client-2" → {"name": "Bob", "color": "#4ECDC4"}
│
└─ State (Internal)
   ├─ Vector clocks
   ├─ Unique identifiers
   ├─ Deletion vectors
   └─ Integration state
```

#### Vector Clock Example

```
Operation A:
  Vector Clock: {client_A: 1, client_B: 0}
  Content: "Insert 'A' at pos 0"

Operation B:
  Vector Clock: {client_A: 0, client_B: 1}
  Content: "Insert 'B' at pos 0"

Causal History:
  Neither A causally depends on B, nor vice versa → Concurrent
  Use deterministic tiebreaker: client_A < client_B lexicographically
  Result: A comes before B in final order
```

### 3. Room Management

#### Room Lifecycle

```
┌─────────────────────────────────┐
│  Room Not Created               │
└──────────────┬──────────────────┘
               │ First client connects
               ▼
┌─────────────────────────────────┐
│  Room Created                   │
│  - Yjs Doc initialized          │
│  - Empty clients dict           │
└──────────────┬──────────────────┘
               │ Clients join
               ├──────────┐
               ▼          ▼
    ┌──────────────────────────────┐
    │  Room Active                 │
    │  - Clients in room: 1-2      │
    │  - Updates flowing           │
    │  - Metrics collected         │
    └──────────────┬───────────────┘
                   │ Clients leave
                   ├─────────────────┐
                   ▼                 ▼
         ┌──────────────────┐  ┌──────────┐
         │  Room Cleanup    │  │  Stay    │
         │  (if all leave)  │  │  Active  │
         └──────────────────┘  └──────────┘
                   │
                   ▼
         ┌──────────────────┐
         │  Room Destroyed  │
         │  - Memory freed  │
         │  - State in Redis│
         └──────────────────┘
```

#### Room Capacity Enforcement

```python
room = Room(max_clients=2)

# Client 1 joins
can_join = room.can_add_client()  # True
room.add_client(alice, ws1)       # Success

# Client 2 joins
can_join = room.can_add_client()  # True
room.add_client(bob, ws2)         # Success

# Client 3 attempts to join
can_join = room.can_add_client()  # False ✗
result = room.add_client(charlie, ws3)  # Rejected
# Send error: "Room is full (max 2 participants)"
```

### 4. Redis Pub/Sub Architecture

#### Cross-Instance Communication

```
Instance 1: Backend-1              Instance 2: Backend-2
┌─────────────────────┐            ┌─────────────────────┐
│  Room Data:         │            │  Room Data:         │
│  alice → Bob        │            │  charlie → David    │
│  room-1 (2 users)   │            │  room-1 (0 users)   │
│                     │            │  room-2 (2 users)   │
│  Alice edits        │            │                     │
│  - Apply local      │            │                     │
│  - Broadcast to Bob │            │                     │
│  - Publish update   │────────────│  Subscribe & Apply  │
│                     │   Redis    │  Now room-1: Alice+│
│                     │  Pub/Sub   │  Charlie+David see  │
│                     │            │  the change!        │
└─────────────────────┘            └─────────────────────┘
```

#### Message Format in Redis

```json
{
  "type": "update",
  "client_id": "uuid-1",
  "user_name": "Alice",
  "room_id": "room-1",
  "update_data": "W0EsMSxB...",  // Base64 Yjs update
  "timestamp": 1699300000.123
}
```

#### Channel Design

```
Channels:
- room_updates (global) → broadcasts all updates
- room:{room_id}:messages (future) → room-specific

Patterns:
- Subscribe: room_updates.*
- Publish: room_updates
```

### 5. Load Balancing (Nginx)

#### Least Connections Algorithm

```
Backend-1: 5 connections    Backend-2: 3 connections
New Client → Routes to Backend-2 (fewer connections)

After connection:
Backend-1: 5 connections    Backend-2: 4 connections
Next Client → Routes to Backend-1
```

#### WebSocket Upgrade Headers

```nginx
# Critical for WebSocket support
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;

# Without these, WebSocket connection fails
# Nginx would treat it as HTTP and close it
```

#### Connection Persistence

```
Client A connects to Backend-1
├─ Subsequent requests go to Backend-1 (least_conn tracks)
├─ If Backend-1 goes down, nginx failsover to Backend-2
└─ Client re-establishes connection

Issue: Sticky sessions needed for state
Solution: least_conn naturally creates "stickiness"
```

---

## Data Flow Examples

### Scenario 1: Single-Instance, Two-User Collaboration

```
Timeline:

T0: Alice connects
    GET /ws/room-1/Alice
    Backend-1:
      - Create room-1
      - Add Alice (color: #FF6B6B)
      - Send init message
    
T1: Bob connects
    GET /ws/room-1/Bob
    Backend-1:
      - Get room-1
      - Check capacity: 2 > 1 ✓
      - Add Bob (color: #4ECDC4)
      - Send init message
      - Broadcast join to Alice

T2: Alice types "Hello"
    Client sends: {type: "update", update_data: "..."}
    Backend-1:
      - Decode update
      - Apply to room-1.ydoc
      - Broadcast to Bob
      - Publish to Redis

T3: Bob receives update
    Update applied to Bob's local Yjs
    Display shows "Hello" (both users see same state)

T4: Bob moves cursor
    Client sends: {type: "cursor", cursor_position: {line: 0, ch: 5}}
    Backend-1:
      - Update Bob's cursor position in room-1
      - Broadcast to Alice

T5: Alice sees Bob's cursor
    Cursor UI updates to show blue cursor at position
```

### Scenario 2: Multi-Instance Synchronization

```
Timeline:

T0: Alice connects via Nginx → Backend-1
T1: Bob connects via Nginx → Backend-2 (least_conn)
    
    Backend-1 room-1: [Alice]
    Backend-2 room-1: [Bob]

T2: Alice types "Great!"
    Alice's client (Backend-1) receives update
    Backend-1:
      - Apply to ydoc
      - Publish to Redis: room_updates
      - Broadcast to local clients (none others)
    
T3: Redis delivers to Backend-2
    Backend-2:
      - Subscribe callback receives message
      - Apply update to room-1.ydoc
      - Broadcast to Bob via WebSocket
    
T4: Bob sees "Great!"
    Even though on different instance!
    
T5: Bob types "Amazing!"
    Same process in reverse
    Backend-2 → Redis → Backend-1 → Alice
```

### Scenario 3: Conflict Resolution in Action

```
Timeline (all times in milliseconds after sync point):

T0 (sync point):
    Both instances have: ydoc.content = "Day"
    Alice's Vector Clock: {A: 0}
    Bob's Vector Clock: {B: 0}

T1: Alice inserts "Happy " at position 0
    Insert Op A1:
      - Vector clock: {A: 1}
      - Content: "Happy Day"
      - Unique ID: A1

T2: Bob inserts "Sad " at position 0
    Insert Op B1:
      - Vector clock: {B: 1}
      - Content: "Sad Day"
      - Unique ID: B1

    Note: Neither A1 nor B1 depends on the other
          They are concurrent operations

T3: Alice receives B1
    Conflict detected: both inserted at position 0
    
    Yjs resolution:
      1. Compare unique IDs: A1 vs B1
      2. Lexicographic order: "A1" < "B1"
      3. Apply A1 first, then B1
      4. Result: "Sad Happy Day"
    
    Alice's final state: "Sad Happy Day"

T4: Bob receives A1
    Conflict detected: both inserted at position 0
    
    Yjs resolution (same algorithm):
      1. Compare unique IDs: A1 vs B1
      2. Lexicographic order: "A1" < "B1"
      3. Apply A1 first, then B1
      4. Result: "Sad Happy Day"
    
    Bob's final state: "Sad Happy Day"

✓ Convergence achieved!
Both users see identical state despite concurrent edits
```

---

## Performance Optimizations

### Update Batching

```python
# Current: Every update sent immediately
await room.broadcast(update_msg)

# Optimized: Batch updates
BATCH_SIZE = 50
BATCH_TIMEOUT = 100  # ms

updates_buffer = []

async def add_update(update):
    updates_buffer.append(update)
    if len(updates_buffer) >= BATCH_SIZE:
        await flush_updates()

async def flush_updates():
    if updates_buffer:
        combined = combine_updates(updates_buffer)
        await room.broadcast(combined)
        updates_buffer.clear()
```

### State Compression

```
Raw update size: ~1KB
Compressed (gzip): ~100 bytes

Implementation:
import gzip
compressed = gzip.compress(update_bytes)
# Transmit compressed
# Decompress on receive
```

### Memory Management

```python
# Limit room history
MAX_ROOM_HISTORY = 1000
if room.updates_count > MAX_ROOM_HISTORY:
    # Export to persistent storage
    # Reset in-memory state
    # Keep only recent edits in memory
```

---

## Failure Scenarios

### Scenario A: Redis Down

```
Impact: Multi-instance sync fails (but single instance works)

Behavior:
- Backend-1 publishes to Redis ✗ (fails silently)
- Backend-2 doesn't receive updates
- Clients on Backend-1 see updates ✓
- Clients on Backend-2 see stale data ✗

Recovery:
1. Reconnect to Redis
2. Re-subscribe to pub/sub channel
3. Sync state with other instances
```

### Scenario B: Client Disconnect

```
Timeline:

T0: Alice and Bob editing in room-1
T1: Alice's connection drops
T2: Backend detects disconnect (WebSocket close)
T3: Remove Alice from room-1
T4: Broadcast "leave" message to Bob
T5: Clean up empty room if needed

Result: Bob continues editing alone
        Room available for new users
```

### Scenario C: Backend Instance Crash

```
Clients connected to crashed backend:
- Experience immediate disconnect
- Browser reconnects (WebSocket auto-retry)
- Nginx routes to healthy instance
- Client re-joins room
- Receives current room state
- Resumes collaboration

Note: Assumes state persisted in Redis
```

---

## Scalability Considerations

### Current Limits

```
Per Instance:
- Max concurrent connections: ~1000 (OS file descriptors)
- Max rooms: Limited by memory (~1GB = 500 rooms)
- Memory per room: 5-10MB with heavy editing

Scaling Strategy:
- Horizontal: Add more instances behind Nginx
- Vertical: Increase instance resources
- Sharding: Partition rooms by hash(room_id)
```

### Sharding Design (Future)

```
room_id = "room-123"
shard_id = hash(room_id) % NUM_SHARDS

room_id % 3 = 0 → Shard 1 (Instance A, B)
room_id % 3 = 1 → Shard 2 (Instance C, D)
room_id % 3 = 2 → Shard 3 (Instance E, F)

Benefits:
- Independent failure domains
- Distributed load
- Better resource isolation
```

---

## Monitoring and Debugging

### Key Metrics to Track

```
Real-time:
- Connected clients per room
- Updates per second
- Message latency (p50, p95, p99)
- Redis pub/sub backlog

Historical:
- Peak concurrent users
- Average room lifetime
- Update frequency distribution
- Error rates
```

### Debug Logging

```python
# Add structured logging
import logging
logger = logging.getLogger(__name__)

logger.info("event", extra={
    "client_id": client_id,
    "room_id": room_id,
    "event": "update_received",
    "size_bytes": len(update_data),
    "timestamp": time.time()
})
```

---

**End of Architecture Document**
