# Collaborative Document Service - AI Coding Agent Instructions

## Project Overview

Real-time collaborative document editing backend combining FastAPI + Yjs CRDT (browser-side) + Redis Pub/Sub for multi-instance synchronization. Enforces 2-user-per-room limit with conflict-free concurrent editing.

**Key Architecture Decision**: CRDT runs on client (Yjs library), server relays updates—not responsible for conflict resolution.

---

## Critical Architecture Components

### 1. FastAPI WebSocket Server (`main.py`)

- **Pattern**: Single instance handles multiple rooms; Redis pub/sub synchronizes across instances
- **Room Lifecycle**: Created on first client join, destroyed when empty
- **Message Types**: `update` (document), `cursor` (position), `join`/`leave` (lifecycle)
- **Key Classes**:
  - `Room`: In-memory room state (clients, document snapshot, metrics)
  - `ClientInfo`: Per-client metadata (ID, name, color, cursor position)
  - `CollaborationService`: Global service managing rooms + Redis connection

### 2. Yjs CRDT (Browser-Side)

- **Not in this repo**: Yjs runs entirely on client via CDN (included in `client.html`)
- **Server Role**: Receives base64-encoded Yjs updates, relays them; does NOT decode/process
- **Why**: Client-side CRDT enables offline support and local editing responsiveness
- **Example**: Two concurrent inserts at position 0 → Yjs on both clients deterministically resolves order via unique IDs

### 3. Redis Pub/Sub (Multi-Instance Sync)

- **Channel**: `room_updates` broadcasts all changes across instances
- **Flow**: Backend-1 publishes update → Redis → Backend-2 receives and applies to local Yjs replica
- **Fallback**: Single instance works without Redis; multi-instance REQUIRES Redis
- **Key Call**: `service.publish_update(message)` in WebSocket message handler

### 4. Nginx Load Balancer

- **Strategy**: `least_conn` (routes new connections to backend with fewer clients)
- **WebSocket Headers**: Critical—must include `Upgrade` and `Connection` headers or WS fails
- **Session Persistence**: `least_conn` naturally creates stickiness; not needed explicitly

---

## Developer Workflows

### Running Locally

```bash
# Option 1: Full stack (multi-instance + Redis + Nginx)
docker-compose up --build

# Option 2: Single instance with Redis
docker run -d -p 6379:6379 redis:7-alpine
python main.py  # Runs on :8000
```

### Testing Collaboration

1. Open `http://localhost:8000` (or `:80` for Nginx LB)
2. Join same room from 2+ browser tabs
3. Type in one editor → appears in others in real-time
4. Check `/metrics` endpoint for active rooms + client count

### Debugging Multi-Instance Issues

- **Redis not connecting**: Check logs `docker-compose logs -f backend-1`, verify Redis health
- **Updates not syncing cross-instance**: Inspect `/debug` endpoint for `pubsub_active` status
- **WebSocket failures**: Check nginx.conf for `proxy_set_header Upgrade` directive

---

## Code Patterns & Conventions

### Message Protocol

All WebSocket messages use this dict structure:

```python
{
    "type": "update|cursor|join|leave|init|error",
    "client_id": "uuid",
    "user_name": "Alice",
    "room_id": "room-1",
    "update_data": "base64-yjs-bytes" # for updates only
}
```

**Convention**: `update_data` is opaque base64—never decode it server-side.

### Room State Updates

- **Document**: Stored in `room.document_state` dict (simple title/content snapshot)
- **Participants**: Tracked in `room.document_state["participants"][client_id]`
- **Cursor Positions**: In `room.clients[client_id].cursor_position`
- **Metrics**: `room.updates_count` incremented per message; used for updates/sec calculation

### Redis Connection Resilience

```python
# Pattern: Attempt publish, silently fail if Redis unavailable
async def publish_update(self, message):
    if not self.redis_client:
        return  # Gracefully degrade to single-instance mode
    try:
        await self.redis_client.publish("room_updates", data)
    except Exception as e:
        logger.warning(f"Publish failed: {e}")
        # Continue—local clients still see updates
```

**Key**: Service remains operational even if Redis disconnects (single-instance fallback).

### Client Color Assignment

```python
# Two-user-only pattern:
if len(self.clients) == 0:
    color = "#FF6B6B"  # Red (user 1)
else:
    color = "#4ECDC4"  # Teal (user 2)
```

To extend for 3+ users, make this a list instead.

---

## Integration Points

### WebSocket Connection Flow

1. Client connects to `/ws/{room_id}/{user_name}`
2. Server creates room if needed, checks capacity (max 2)
3. Send `init` message with current document state + participant list
4. Listen for incoming messages in loop; broadcast on updates
5. On disconnect, clean up client; remove room if empty

### Redis Pub/Sub Lifecycle

- **Startup**: `service.init_redis()` at app startup
- **Subscribe**: Background task `service.subscribe_to_updates()` runs continuously
- **Receive**: Message handler `_handle_remote_update()` applies updates to local room
- **Publish**: Every WebSocket update calls `service.publish_update()` after broadcasting locally

### Metrics Endpoints

- `/health` → quick liveness check
- `/metrics` → global metrics + per-room breakdown (active_rooms, connected_clients, updates_per_second)
- `/debug` → Redis connection status + pub/sub activity

---

## Common Modifications

### Increasing User Limit

Change `Room(max_clients=2)` to `Room(max_clients=N)` in `create_room()`. **Caution**: Yjs performance degrades with many concurrent editors; test performance.

### Persisting Room State

Uncomment/modify `service.persist_room_state()` to save to database instead of Redis:

```python
if room.updates_count % 100 == 0:  # Less frequent for performance
    await db.save_room_state(room_id, room.get_document_state())
```

### Adding Authentication

Wrap WebSocket endpoint with JWT validation before accepting connection. Example in README.md "Security" section.

### Monitoring Cursor Tracking

Currently minimal—extend `client_info.cursor_position` tracking and broadcast cursor messages to visualize remote cursors in UI.

---

## Testing & Validation

### Unit Tests (Minimal)

```bash
pytest tests/  # Not comprehensive; focus on integration tests
```

### Manual Integration Test

```bash
# Terminal 1: Start service
docker-compose up

# Terminal 2: Monitor metrics
watch -n 1 'curl -s http://localhost/metrics | jq .'

# Terminal 3: Join room 1 (Alice)
curl -N ws://localhost/ws/room-1/Alice

# Terminal 4: Join room 1 (Bob)
curl -N ws://localhost/ws/room-1/Bob

# Type updates in terminal 3, verify they appear in terminal 4
```

### Key Assertions

- ✓ Room capacity enforced (3rd user rejected)
- ✓ Participants list updates on join/leave
- ✓ Cross-instance updates flow via Redis
- ✓ `/metrics` reflects active rooms + client count
- ✓ Empty rooms cleaned up after all users leave

---

## Performance & Scalability Notes

- **Single Instance Limit**: ~1000 concurrent connections (OS file descriptors)
- **Update Throughput**: ~1000 updates/sec local, ~500 via Redis (network overhead)
- **Memory per Room**: ~5MB with 1000 edits (Yjs state grows)
- **Latency**: <10ms local, 50-200ms cross-instance via Redis

**Future Scaling**: Shard rooms by hash(room_id) % NUM_SHARDS to distribute load.

---

## Troubleshooting Reference

| Issue                        | Cause                    | Fix                                             |
| ---------------------------- | ------------------------ | ----------------------------------------------- |
| "Room is full" on 3rd user   | By design (max 2)        | Change `max_clients` or create new room         |
| WebSocket connection fails   | Nginx missing WS headers | Verify `proxy_set_header Upgrade` in nginx.conf |
| Cross-instance updates stuck | Redis disconnected       | Check `redis-cli ping`; restart service         |
| High latency >500ms          | Redis network slow       | Monitor `redis-cli --latency`; scale Redis      |
| Memory leak                  | Rooms not cleaned up     | Check `is_empty()` logic in cleanup handler     |

---

## File Map

| File                              | Purpose                                                           |
| --------------------------------- | ----------------------------------------------------------------- |
| `main.py`                         | FastAPI server, room/client management, WebSocket handler         |
| `client.html`                     | Browser UI (Yjs CRDT, real-time editor)                           |
| `docker-compose.yml`              | Multi-instance orchestration (backend-1, backend-2, Redis, Nginx) |
| `nginx.conf`                      | Load balancer config (least_conn, WebSocket proxy)                |
| `requirements.txt`                | Python dependencies (FastAPI, Redis, Yjs bindings)                |
| `.github/copilot-instructions.md` | This file—AI agent knowledge base                                 |

---

## Success Criteria for Changes

✅ **Before committing, verify**:

- [ ] Service starts: `docker-compose up --build` completes
- [ ] Health check passes: `curl http://localhost/health`
- [ ] Two users can join same room and see real-time updates
- [ ] `/metrics` shows active rooms and client count
- [ ] Disconnecting a user removes them from participants list
- [ ] No orphaned WebSocket connections (check logs)
