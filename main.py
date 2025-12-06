"""
Real-time Collaborative Document Service
Architecture: FastAPI + WebSocket + Yjs CRDT (client-side) + Redis Pub/Sub
Note: Yjs CRDT runs on browser. Server relays updates via Redis for multi-instance sync.
"""
import asyncio
import os
import json
import logging
import time
import uuid
from typing import Dict, Set, Optional
from dataclasses import dataclass, asdict
from collections import defaultdict
import base64

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from pydantic import BaseModel

# Prefer redis-py's asyncio interface when available (redis-py >= 4.2).
# Fall back to the standalone 'aioredis' package if necessary, or set to None
# so the rest of the code can handle running in single-instance mode.
try:
    import redis.asyncio as aioredis  # type: ignore
except Exception:
    try:
        import aioredis as aioredis  # type: ignore
    except Exception:
        aioredis = None

# Configure logging with timestamps and structured format
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# ==================== Data Models ====================

@dataclass
class ClientInfo:
    """Represents a connected client"""
    client_id: str
    user_name: str
    room_id: str
    cursor_position: Dict = None
    color: str = None
    
    def __post_init__(self):
        if self.cursor_position is None:
            self.cursor_position = {"line": 0, "ch": 0}
        if self.color is None:
            # Assign color based on order
            self.color = "#FF6B6B"  # Red for first user

@dataclass
class RoomMetrics:
    """Metrics for a room"""
    room_id: str
    client_count: int
    updates_per_second: float
    total_updates: int
    created_at: float

class UpdateMessage(BaseModel):
    """Message format for document updates"""
    type: str  # "update", "cursor", "join", "leave"
    client_id: str
    user_name: str
    room_id: str
    content: Dict = None
    update_data: Optional[str] = None  # Base64 encoded Yjs update
    cursor_position: Optional[Dict] = None
    timestamp: float = None

# ==================== Room Management ====================

class Room:
    """Manages a collaborative room"""
    
    def __init__(self, room_id: str, max_clients: int = 2):
        self.room_id = room_id
        self.max_clients = max_clients
        self.clients: Dict[str, ClientInfo] = {}
        self.websockets: Dict[str, WebSocket] = {}
        
        # Simple document state (Yjs CRDT runs on client)
        self.document_state = {
            "title": "Untitled Document",
            "content": "",
            "participants": {}
        }
        
        # Metrics
        self.updates_count = 0
        self.last_update_time = time.time()
        self.created_at = time.time()
        self.update_times = []
    
    def can_add_client(self) -> bool:
        """Check if room can accept more clients"""
        return len(self.clients) < self.max_clients
    
    def add_client(self, client_info: ClientInfo, websocket: WebSocket) -> bool:
        """Add a client to the room"""
        if not self.can_add_client():
            return False
        
        # Assign color based on position
        if len(self.clients) == 0:
            client_info.color = "#FF6B6B"  # Red
        else:
            client_info.color = "#4ECDC4"  # Teal
        
        self.clients[client_info.client_id] = client_info
        self.websockets[client_info.client_id] = websocket
        
        # Update participants
        self.document_state["participants"][client_info.client_id] = {
            "name": client_info.user_name,
            "color": client_info.color,
            "cursor": {"line": 0, "ch": 0}
        }
        
        logger.info(f"Client {client_info.client_id} added to room {self.room_id}")
        return True
    
    def remove_client(self, client_id: str) -> bool:
        """Remove a client from the room"""
        if client_id in self.clients:
            del self.clients[client_id]
            if client_id in self.websockets:
                del self.websockets[client_id]
            
            # Remove from participants
            if client_id in self.document_state["participants"]:
                del self.document_state["participants"][client_id]
            
            logger.info(f"Client {client_id} removed from room {self.room_id}")
            return True
        return False
    
    def apply_update(self, update_data: Dict) -> bool:
        """Apply a client update (just track it, Yjs runs on client)"""
        try:
            self.updates_count += 1
            self.update_times.append(time.time())
            
            # Update content if provided (for simple text sync)
            if "content" in update_data:
                self.document_state["content"] = update_data["content"]
            if "title" in update_data:
                self.document_state["title"] = update_data["title"]
            
            return True
        except Exception as e:
            logger.error(f"Failed to apply update: {e}")
            return False
    
    def get_metrics(self) -> RoomMetrics:
        """Get room metrics"""
        now = time.time()
        # Calculate updates per second (last 60 seconds)
        recent_updates = [t for t in self.update_times if now - t < 60]
        ups = len(recent_updates) / 60 if recent_updates else 0
        
        return RoomMetrics(
            room_id=self.room_id,
            client_count=len(self.clients),
            updates_per_second=ups,
            total_updates=self.updates_count,
            created_at=self.created_at
        )
    
    def get_document_state(self) -> Dict:
        """Get current document state as dict"""
        return self.document_state
    
    async def broadcast(self, message: UpdateMessage, exclude_client: str = None):
        """Broadcast message to all clients in room"""
        for client_id, ws in self.websockets.items():
            if exclude_client and client_id == exclude_client:
                continue
            try:
                await ws.send_json(message.dict())
            except Exception as e:
                logger.error(f"Failed to broadcast to {client_id}: {e}")
    
    def is_empty(self) -> bool:
        """Check if room has no clients"""
        return len(self.clients) == 0


# ==================== Service Manager ====================

class CollaborationService:
    """Manages all rooms and clients"""
    
    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self.rooms: Dict[str, Room] = {}
        self.redis_url = redis_url
        self.redis_client: Optional[object] = None
        self.redis_pubsub: Optional[object] = None
        self.instance_id = str(uuid.uuid4())[:8]
    
    async def init_redis(self):
        """Initialize Redis connection"""
        try:
            self.redis_client = await aioredis.from_url(self.redis_url)
            logger.info(f"✓ Connected to Redis successfully. Instance: {self.instance_id} | URL: {self.redis_url}")
        except Exception as e:
            error_msg = str(e)
            if "Connection refused" in error_msg or "Error 22" in error_msg:
                logger.warning(
                    f"✗ Redis connection failed (Error 22 = Connection Refused). "
                    f"Make sure Redis is running on localhost:6379. "
                    f"Running in single-instance mode (local updates only, no cross-instance sync). "
                    f"Error: {e}"
                )
            else:
                logger.warning(f"✗ Redis connection failed: {e}. Running in single-instance mode.")
    
    async def subscribe_to_updates(self):
        """Subscribe to room updates from other instances"""
        # Keep attempting to maintain a pub/sub listen loop with reconnect/backoff
        backoff = 1
        retry_count = 0
        while True:
            if not self.redis_client:
                # Redis not initialized yet; wait and retry
                await asyncio.sleep(1)
                continue

            try:
                self.redis_pubsub = self.redis_client.pubsub()
                await self.redis_pubsub.subscribe("room_updates")
                logger.info(f"[Retry #{retry_count}] Successfully subscribed to Redis room_updates channel")
                retry_count = 0  # Reset on successful connection
                backoff = 1

                # Listen for messages until the connection is closed
                async for message in self.redis_pubsub.listen():
                    try:
                        if message is None:
                            continue
                        # message is a dict-like with a 'type' field
                        if message.get("type") == "message":
                            await self._handle_remote_update(message["data"])
                    except Exception as inner_exc:
                        logger.error(f"Error handling pubsub message: {inner_exc}")

                # If we exit the async for loop, the connection was likely closed
                logger.warning("Pub/Sub listen loop exited unexpectedly; will attempt to reconnect")
            except Exception as e:
                retry_count += 1
                error_msg = str(e)
                if "Connection refused" in error_msg or "Error 22" in error_msg:
                    logger.warning(
                        f"[Retry #{retry_count}] Redis connection failed (Error 22 = Connection Refused). "
                        f"Is Redis running on localhost:6379? Retrying in {backoff}s... "
                        f"(Will continue in single-instance mode). Error: {e}"
                    )
                else:
                    logger.warning(f"[Retry #{retry_count}] Redis pubsub error: {e}. Retrying in {backoff}s...")

            # Clean up pubsub if possible
            try:
                if self.redis_pubsub:
                    await self.redis_pubsub.aclose()  # Use modern aclose() instead of close()
            except Exception:
                pass
            self.redis_pubsub = None

            # Exponential backoff before reconnecting (cap at 60s to avoid excessive waits)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)
    
    async def _handle_remote_update(self, data: bytes):
        """Handle updates from other instances"""
        try:
            message_dict = json.loads(data)
            room_id = message_dict.get("room_id")
            
            if room_id in self.rooms:
                room = self.rooms[room_id]
                if message_dict.get("type") == "update":
                    # Just track the update, Yjs handles CRDT on client
                    room.apply_update(message_dict.get("update_data", {}))
        except Exception as e:
            logger.error(f"Failed to handle remote update: {e}")
    
    async def publish_update(self, message: UpdateMessage):
        """Publish update to other instances"""
        if not self.redis_client:
            logger.debug(f"Redis unavailable; skipping publish for room {message.room_id}")
            return
        
        try:
            data = json.dumps(message.dict(), default=str)
            # Log a short preview to help debugging without flooding logs
            preview = data if len(data) < 300 else (data[:300] + '...')
            logger.debug(f"Publishing to Redis channel 'room_updates': {preview}")
            await self.redis_client.publish("room_updates", data)
        except Exception as e:
            # Only log if Redis is actually expected to be running
            logger.debug(
                f"Redis pub/sub not available (Error 22 = Connection Refused). "
                f"Running in single-instance mode — local updates still work perfectly!"
            )
    
    async def persist_room_state(self, room_id: str):
        """Persist room state to Redis"""
        if not self.redis_client or room_id not in self.rooms:
            return
        
        try:
            room = self.rooms[room_id]
            state_str = json.dumps(room.get_document_state())
            await self.redis_client.setex(
                f"room_state:{room_id}",
                3600,  # 1 hour TTL
                state_str
            )
        except Exception as e:
            logger.error(f"Failed to persist room state: {e}")
    
    def create_room(self, room_id: str) -> Room:
        """Create or get existing room"""
        if room_id not in self.rooms:
            self.rooms[room_id] = Room(room_id)
            logger.info(f"Created room: {room_id}")
        return self.rooms[room_id]
    
    def get_room(self, room_id: str) -> Optional[Room]:
        """Get existing room"""
        return self.rooms.get(room_id)
    
    async def cleanup_empty_room(self, room_id: str):
        """Remove empty room"""
        if room_id in self.rooms and self.rooms[room_id].is_empty():
            del self.rooms[room_id]
            logger.info(f"Cleaned up empty room: {room_id}")
    
    def get_global_metrics(self) -> Dict:
        """Get global service metrics"""
        total_clients = sum(len(room.clients) for room in self.rooms.values())
        total_updates = sum(room.updates_count for room in self.rooms.values())
        
        return {
            "instance_id": self.instance_id,
            "active_rooms": len(self.rooms),
            "connected_clients": total_clients,
            "total_updates": total_updates,
            "timestamp": time.time()
        }


# ==================== FastAPI Application ====================

from contextlib import asynccontextmanager

# Allow overriding Redis URL via env for containerized setups
redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
service = CollaborationService(redis_url=redis_url)

# Store connected clients for cleanup
connected_clients: Dict[str, str] = {}  # client_id -> room_id

# Modern lifespan context manager (replaces deprecated @app.on_event)
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events"""
    # Startup
    logger.info("="*70)
    logger.info("🚀 Starting Collaborative Document Service")
    logger.info(f"   Instance ID: {service.instance_id}")
    logger.info(f"   Redis URL: {redis_url}")
    logger.info("="*70)
    
    # Initialize Redis connection
    await service.init_redis()
    
    # Start the subscribe loop as a background task
    redis_task = asyncio.create_task(service.subscribe_to_updates())
    logger.info("✓ Service initialization complete. Ready for connections.")
    logger.info("="*70)
    
    yield  # Server runs here
    
    # Shutdown
    logger.info("="*70)
    logger.info("🛑 Shutting down Collaborative Document Service")
    redis_task.cancel()
    try:
        await redis_task
    except asyncio.CancelledError:
        pass
    if service.redis_client:
        await service.redis_client.close()
    logger.info("✓ Service shutdown complete.")
    logger.info("="*70)

app = FastAPI(
    title="Collaborative Document Service",
    lifespan=lifespan
)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    redis_status = "connected" if service.redis_client else "disconnected (single-instance mode)"
    return {
        "status": "healthy",
        "instance_id": service.instance_id,
        "redis_status": redis_status,
        "timestamp": time.time()
    }

@app.get("/metrics")
async def metrics():
    """Metrics endpoint"""
    metrics_data = service.get_global_metrics()
    
    # Add per-room metrics
    rooms_metrics = []
    for room_id, room in service.rooms.items():
        rooms_metrics.append(asdict(room.get_metrics()))
    
    metrics_data["rooms"] = rooms_metrics
    return metrics_data


@app.get("/debug")
async def debug_status():
    """Debug endpoint to inspect Redis/pubsub status."""
    redis_connected = bool(service.redis_client is not None)
    pubsub_active = bool(service.redis_pubsub is not None)
    # Count rooms and clients
    rooms = len(service.rooms)
    clients = sum(len(r.clients) for r in service.rooms.values())
    return {
        "instance_id": service.instance_id,
        "redis_url": service.redis_url,
        "redis_connected": redis_connected,
        "pubsub_active": pubsub_active,
        "active_rooms": rooms,
        "connected_clients": clients,
        "timestamp": time.time()
    }

@app.websocket("/ws/{room_id}/{user_name}")
async def websocket_endpoint(websocket: WebSocket, room_id: str, user_name: str):
    """
    WebSocket endpoint for collaborative editing
    Path: /ws/{room_id}/{user_name}
    """
    await websocket.accept()
    
    client_id = str(uuid.uuid4())
    
    try:
        # Create or get room
        room = service.create_room(room_id)
        
        # Check if room is full
        if not room.can_add_client():
            await websocket.send_json({
                "type": "error",
                "message": "Room is full (max 2 participants)"
            })
            await websocket.close()
            return
        
        # Create client info
        client_info = ClientInfo(
            client_id=client_id,
            user_name=user_name,
            room_id=room_id
        )
        
        # Add client to room
        if not room.add_client(client_info, websocket):
            await websocket.send_json({
                "type": "error",
                "message": "Failed to add client to room"
            })
            await websocket.close()
            return
        
        connected_clients[client_id] = room_id
        
        # Send initial state to new client
        await websocket.send_json({
            "type": "init",
            "client_id": client_id,
            "room_id": room_id,
            "color": client_info.color,
            "document": room.get_document_state(),
            "participants": {
                cid: asdict(c) for cid, c in room.clients.items()
            }
        })
        
        # Notify others
        join_msg = UpdateMessage(
            type="join",
            client_id=client_id,
            user_name=user_name,
            room_id=room_id,
            timestamp=time.time()
        )
        await room.broadcast(join_msg, exclude_client=client_id)
        await service.publish_update(join_msg)
        
        logger.info(
            f"👤 JOIN | Room: {room_id} | User: {user_name} (ID: {client_id[:8]}...) | "
            f"Total Clients in Room: {len(room.clients)}"
        )
        
        # Handle incoming messages
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            
            if msg_type == "update":
                # Apply update from client (Yjs CRDT runs on browser)
                update_data = data.get("update_data", {})
                
                if room.apply_update(update_data):
                    # Extract content preview for logging
                    content_preview = ""
                    if isinstance(update_data, dict):
                        if "content" in update_data:
                            content_preview = str(update_data.get("content", ""))[:100]
                        else:
                            content_preview = str(update_data)[:100]
                    elif isinstance(update_data, str):
                        content_preview = update_data[:100]
                    
                    # Log the update with timestamp
                    logger.info(
                        f"📝 UPDATE | Room: {room_id} | User: {user_name} | "
                        f"Total Updates: {room.updates_count} | Content: {content_preview}"
                    )
                    
                    # Broadcast update to other clients
                    update_msg = UpdateMessage(
                        type="update",
                        client_id=client_id,
                        user_name=user_name,
                        room_id=room_id,
                        content=update_data,
                        timestamp=time.time()
                    )
                    await room.broadcast(update_msg, exclude_client=client_id)
                    await service.publish_update(update_msg)
                    
                    # Persist state periodically
                    if room.updates_count % 10 == 0:
                        await service.persist_room_state(room_id)
                        logger.info(f"💾 PERSIST | Room {room_id} state saved to Redis (Update #{room.updates_count})")
            
            elif msg_type == "cursor":
                # Update cursor position
                cursor_pos = data.get("cursor_position", {})
                if client_id in room.clients:
                    room.clients[client_id].cursor_position = cursor_pos
                    
                    # Log cursor movement (less verbose, only show occasionally)
                    if room.updates_count % 5 == 0:  # Log every 5th cursor movement
                        logger.debug(
                            f"🖱️  CURSOR | Room: {room_id} | User: {user_name} | "
                            f"Position: {cursor_pos}"
                        )
                    
                    # Broadcast cursor update
                    cursor_msg = UpdateMessage(
                        type="cursor",
                        client_id=client_id,
                        user_name=user_name,
                        room_id=room_id,
                        cursor_position=cursor_pos,
                        timestamp=time.time()
                    )
                    await room.broadcast(cursor_msg, exclude_client=client_id)
    
    except WebSocketDisconnect:
        logger.info(f"❌ DISCONNECT | Room: {connected_clients.get(client_id, 'unknown')} | User: {user_name} (ID: {client_id[:8]}...)")
    except Exception as e:
        logger.error(f"⚠️  WEBSOCKET ERROR | Room: {connected_clients.get(client_id, 'unknown')} | Error: {e}", exc_info=True)
    
    finally:
        # Cleanup
        if client_id in connected_clients:
            room_id = connected_clients[client_id]
            room = service.get_room(room_id)
            
            if room:
                room.remove_client(client_id)
                
                # Notify others
                leave_msg = UpdateMessage(
                    type="leave",
                    client_id=client_id,
                    user_name=user_name or "Unknown",
                    room_id=room_id,
                    timestamp=time.time()
                )
                
                if not room.is_empty():
                    await room.broadcast(leave_msg)
                    await service.publish_update(leave_msg)
                    logger.info(
                        f"👋 LEAVE | Room: {room_id} | User: {user_name} (ID: {client_id[:8]}...) | "
                        f"Remaining Clients: {len(room.clients)}"
                    )
                else:
                    logger.info(f"🗑️  ROOM EMPTY | Room: {room_id} cleaned up (last user left)")
                
                await service.cleanup_empty_room(room_id)
            
            del connected_clients[client_id]

@app.get("/")
async def root():
    """Serve demo client"""
    # Get the directory of this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    client_file = os.path.join(script_dir, "client.html")
    
    try:
        with open(client_file, "r") as f:
            logger.info(f"✓ Serving client.html from: {client_file}")
            return HTMLResponse(f.read())
    except FileNotFoundError as e:
        logger.error(f"✗ client.html not found at: {client_file}. Error: {e}")
        return {
            "error": "Client UI not found",
            "expected_location": client_file,
            "available_endpoints": ["/health", "/metrics", "/debug"]
        }

if __name__ == "__main__":
    import os
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
